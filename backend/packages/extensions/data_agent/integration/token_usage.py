"""Shared pure reduction for the local cache-token aggregation extension.

SQL and memory stores keep ownership of authorized row selection and their
transactions. Feed their already-filtered run rows to aggregate_token_usage_rows
instead of copying a repository class. No run status, lease or pause write is
introduced: the baseline diff only added cache-token display accounting.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, TypedDict


class TokenUsageAggregation(TypedDict):
    total_tokens: int
    total_input_tokens: int
    total_output_tokens: int
    total_cache_read_tokens: int
    total_runs: int
    by_model: dict[str, dict[str, int]]
    by_caller: dict[str, int]


def _field(row: Any, name: str, default: Any = 0) -> Any:
    return row.get(name, default) if isinstance(row, Mapping) else getattr(row, name, default)


def cache_read_tokens(usage: dict[str, Any]) -> int:
    """Preserve the local coercion, None fallback and negative clamp.

    Invalid nonnumeric strings still raise as they did in both local stores;
    the migration does not silently reinterpret malformed numeric counters.
    """
    return max(int(usage.get("cache_read_tokens", 0) or 0), 0)


def select_token_usage_runs(
    rows: Iterable[Mapping[str, Any]],
    *,
    include_active: bool = False,
    user_id: str | None = None,
) -> list[Mapping[str, Any]]:
    """Apply the memory store's selection to rows from one authorized thread.

    The caller supplies only the intended thread. SQL callers should retain
    their native query and resolved user scope instead of filtering in Python.
    """
    statuses = ("success", "error", "running") if include_active else ("success", "error")
    return [row for row in rows if row.get("operation_kind", "run") == "run" and row.get("status") in statuses and (user_id is None or row.get("user_id") == user_id)]


def aggregate_token_usage_rows(rows: Iterable[Any]) -> TokenUsageAggregation:
    """Aggregate selected SQL projection rows or memory run dictionaries.

    Model counters skip non-dict usage entries. Rows with no per-model usage
    retain the native legacy model fallback. Cache reads are per-model only;
    they do not inflate total, input, output or caller token accounting.
    """
    result: TokenUsageAggregation = {
        "total_tokens": 0,
        "total_input_tokens": 0,
        "total_output_tokens": 0,
        "total_cache_read_tokens": 0,
        "total_runs": 0,
        "by_model": {},
        "by_caller": {"lead_agent": 0, "subagent": 0, "middleware": 0},
    }
    for row in rows:
        result["total_runs"] += 1
        for name in ("total_tokens", "total_input_tokens", "total_output_tokens"):
            result[name] += _field(row, name)
        for caller in ("lead_agent", "subagent", "middleware"):
            result["by_caller"][caller] += _field(row, f"{caller}_tokens")
        usage_by_model = _field(row, "token_usage_by_model", None) or {}
        if usage_by_model:
            for model, usage in usage_by_model.items():
                if not isinstance(usage, dict):
                    continue
                entry = result["by_model"].setdefault(model, {"tokens": 0, "runs": 0})
                entry["tokens"] += usage.get("total_tokens", 0)
                entry["runs"] += 1
                result["total_cache_read_tokens"] += cache_read_tokens(usage)
        else:
            model = _field(row, "model_name", None) or "unknown"
            entry = result["by_model"].setdefault(model, {"tokens": 0, "runs": 0})
            entry["tokens"] += _field(row, "total_tokens")
            entry["runs"] += 1
    return result
