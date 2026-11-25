# Skills (`skills/`)

`public/` holds committed skills and `custom/` holds local, gitignored skills.
A skill that ships scripts or support files belongs in `public/`, because only
the public projection is readable from the sandbox. DataAgent also loads its
skills from `public/` through DeerFlow's native skill loader. Tests for public
skill scripts are in `tests/skills/` at the repository root and run in Skill
Review CI, independent of package review.

- **QwenPaw-derived public skills keep their scripts.** The `bi-*` and
  `data-science-analysis` skills are adapted from `agentscope-ai/QwenPaw-Data`
  (Apache-2.0); attribution is in `public/QWENPAW-DATA-LICENSE.txt` and
  `public/QWENPAW-DATA-NOTICE.txt`. Keep script paths under
  `/mnt/skills/public/<name>/` and never strip `references/` or `resources/`
  from a public copy.

- **`public/skill-reviewer/` is the built-in read-only reviewer.** Its contracts
  are in `contracts/skill_review/`. Review data that the model sees is
  tag-neutralized, and raw payloads stay in tool artifacts.
- **CI waivers are in `.github/skill-review-waivers.v1.json`.** Only the
  manifest from the trusted base revision can suppress a run, and a blocker
  finding cannot be waived.
- **Read `SKILL.md` as `utf-8-sig` and write text resources as `utf-8`.** The
  platform locale is not reliable, and a leading BOM would become part of the
  content.
- **Skill script tests run offline.** Test a dependency fallback with the
  optional import unavailable, and mock the HTTP transport.
- **A skill CLI exits non-zero on failure**, with diagnostics on stderr and
  result URLs on stdout.
