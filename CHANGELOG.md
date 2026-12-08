# Changelog

## 1.0.0 — 2026-12-08

First release.

- `audit` — scan one repo for every agent-instruction file (AGENTS.md,
  CLAUDE.md, .cursor/rules, .cursorrules, copilot-instructions, GEMINI.md,
  .windsurf, .clinerules, CONVENTIONS.md, .opencode, nested AGENTS.md),
  score 0-100, issues, `--json`, `--fail-below N` CI gate.
- `sync` — the cure: thin `@AGENTS.md` import shim for CLAUDE.md,
  managed stamped copy for copilot-instructions. Dry-run by default
  (`--yes` to write), hand-made files never touched without `--force`.
- `drift` — CI gate: exit 1 when managed files drift from the source
  (stale copilot copy, edited shim, missing required files).
- Honest classification: fat duplicate / stale / unmanaged / orphan /
  legacy .cursorrules — all named, all actionable.
- 53 hermetic tests: pure filesystem, no network, no git.
