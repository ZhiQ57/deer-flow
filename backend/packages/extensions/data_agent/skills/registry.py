"""Process-memory registry for operator-managed private service skills.

The registry is loaded on first use and kept for the life of the process. That
is the "hardcoded into memory at startup" contract: assembling an agent never
reads a private SKILL.md from disk again, and the model can only reach the
content through the injection tool.

Discovery is deliberately lenient. ``service_skill`` is an operator catalog,
so a disabled entry, an unknown ``skill_config.private`` name, or a missing
directory is logged and skipped instead of failing every DataAgent run. A
malformed entry name (path traversal, empty) still fails settings validation,
because that is a configuration bug rather than a staged rollout.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from data_agent.skills.models import ServiceSkillSpec
from deerflow.skills.frontmatter import split_skill_markdown

logger = logging.getLogger(__name__)

_SKILL_FILE = "SKILL.md"
_HINT_LIMIT = 180

__all__ = [
    "ServiceSkill",
    "ServiceSkillRegistry",
    "clear_service_skill_registry_cache",
    "load_service_skill_registry",
]


@dataclass(frozen=True, slots=True)
class ServiceSkill:
    """One private skill body held in memory."""

    name: str
    version: str | None
    hint: str
    body: str
    sha256: str

    @property
    def signature(self) -> tuple[str, str | None, str]:
        return (self.name, self.version, self.sha256)


@dataclass(frozen=True, slots=True)
class ServiceSkillRegistry:
    """Loaded skills and the reason each skipped name was skipped."""

    skills: Mapping[str, ServiceSkill]
    skipped: Mapping[str, str]

    def get(self, name: str) -> ServiceSkill | None:
        return self.skills.get(name)

    def capabilities(self) -> tuple[ServiceSkill, ...]:
        return tuple(self.skills.values())

    def select(self, names: Sequence[str] | None) -> tuple[ServiceSkill, ...]:
        """Resolve ``skill_config.private`` against the loaded catalog.

        ``None`` means "all enabled skills"; ``[]`` means none. Unknown names
        are logged and skipped, matching the operator-facing leniency rule.
        """
        if names is None:
            return self.capabilities()
        selected: list[ServiceSkill] = []
        seen: set[str] = set()
        for name in names:
            if name in seen:
                continue
            seen.add(name)
            skill = self.skills.get(name)
            if skill is None:
                logger.warning(
                    "DataAgent service skill %r is selected by skill_config.private but was not loaded (%s); skipping",
                    name,
                    self.skipped.get(name, "not declared in service_skill"),
                )
                continue
            selected.append(skill)
        return tuple(selected)

    def signature(self) -> tuple[tuple[str, str | None, str], ...]:
        return tuple(skill.signature for skill in self.skills.values())


_CACHE: dict[tuple[object, ...], ServiceSkillRegistry] = {}
_CACHE_LOCK = threading.Lock()


def _cache_key(skills_root: Path, specs: Iterable[ServiceSkillSpec]) -> tuple[object, ...]:
    return (
        str(skills_root),
        tuple((spec.name, spec.enable, spec.version, spec.hint) for spec in specs),
    )


def clear_service_skill_registry_cache() -> None:
    """Drop the process cache; tests and explicit reloads use this."""
    with _CACHE_LOCK:
        _CACHE.clear()


def load_service_skill_registry(skills_root: Path, specs: Iterable[ServiceSkillSpec]) -> ServiceSkillRegistry:
    """Return the cached registry, loading every enabled skill on first use.

    ``skills_root`` is the configured DeerFlow skills root (the parent of
    ``public/`` and ``private/``), so a deployment that overrides
    ``skills.path`` moves its private skills with it.
    """
    spec_list = tuple(specs)
    key = _cache_key(skills_root, spec_list)
    with _CACHE_LOCK:
        cached = _CACHE.get(key)
    if cached is not None:
        return cached

    registry = _load_registry(skills_root, spec_list)
    with _CACHE_LOCK:
        _CACHE[key] = registry
    return registry


def _load_registry(skills_root: Path, specs: Sequence[ServiceSkillSpec]) -> ServiceSkillRegistry:
    private_root = skills_root / "private"
    skills: dict[str, ServiceSkill] = {}
    skipped: dict[str, str] = {}

    if not private_root.is_dir():
        for spec in specs:
            skipped[spec.name] = f"private skills directory not found: {private_root}"
        logger.warning("DataAgent private skills directory is missing: %s", private_root)
        return ServiceSkillRegistry(skills=skills, skipped=skipped)

    for spec in specs:
        if not spec.enable:
            skipped[spec.name] = "service_skill entry is disabled"
            continue
        if spec.name in skills:
            skipped[spec.name] = "duplicate service_skill entry"
            logger.warning("Ignoring duplicate DataAgent service skill %r", spec.name)
            continue

        skill_file = _resolve_skill_file(private_root, spec)
        if skill_file is None:
            skipped[spec.name] = "SKILL.md not found"
            logger.warning("DataAgent service skill %r is enabled but SKILL.md was not found under %s", spec.name, private_root)
            continue

        try:
            content = skill_file.read_text(encoding="utf-8-sig")
        except OSError as exc:
            skipped[spec.name] = f"read failed: {exc}"
            logger.warning("Could not read DataAgent service skill %r from %s: %s", spec.name, skill_file, exc)
            continue

        body, metadata = _split_body(content)
        if not body:
            skipped[spec.name] = "SKILL.md body is empty"
            logger.warning("DataAgent service skill %r has an empty body: %s", spec.name, skill_file)
            continue

        version = spec.version or _metadata_text(metadata.get("version"))
        hint = spec.hint or _first_sentence(_metadata_text(metadata.get("description"))) or spec.name
        skills[spec.name] = ServiceSkill(
            name=spec.name,
            version=version or None,
            hint=_one_line(hint),
            body=body,
            sha256=hashlib.sha256(body.encode("utf-8")).hexdigest(),
        )

    logger.info(
        "Loaded %d DataAgent service skill(s) from %s; skipped %d",
        len(skills),
        private_root,
        len(skipped),
    )
    return ServiceSkillRegistry(skills=skills, skipped=skipped)


def _resolve_skill_file(private_root: Path, spec: ServiceSkillSpec) -> Path | None:
    candidates: list[Path] = []
    if spec.version:
        candidates.append(private_root / spec.name / spec.version / _SKILL_FILE)
    candidates.append(private_root / spec.name / _SKILL_FILE)
    return next((path for path in candidates if path.is_file()), None)


def _split_body(content: str) -> tuple[str, Mapping[str, object]]:
    parts, _error = split_skill_markdown(content)
    if parts is None:
        # Private instructions do not have to look like a public skill; a plain
        # Markdown fragment is a valid prompt layer.
        return content.strip(), {}
    return parts.body.strip(), parts.metadata


def _metadata_text(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _one_line(value: str) -> str:
    return " ".join(value.split())[:_HINT_LIMIT]


def _first_sentence(value: str) -> str:
    for separator in ("。", "！", "？", ". ", "\n"):
        index = value.find(separator)
        if index != -1:
            return value[: index + len(separator)].strip()
    return value.strip()
