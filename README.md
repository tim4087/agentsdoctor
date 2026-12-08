# agentsdoctor

**The doctor for your AI agent instructions: audit, cure the duplicates, gate CI on drift.**

![python](https://img.shields.io/badge/python-3.9%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![deps](https://img.shields.io/badge/dependencies-zero-9cf)
![files](https://img.shields.io/badge/size-one%20file-orange)

[Русская версия](README.ru.md)

Every coding agent wants its own file: `CLAUDE.md`, `AGENTS.md`,
`.cursor/rules/*.mdc`, `.github/copilot-instructions.md`, `GEMINI.md`,
`.windsurf/`, `.clinerules/`… Teams keep duplicate copies of the same
instructions that silently drift apart — until Claude follows rules that
Cursor stopped seeing months ago.

**agentsdoctor** audits the whole situation, scores it 0-100, and offers the
canonical cure: **one source of truth** ([AGENTS.md][agentsmd], the open
standard) plus **thin import shims** where the tool supports imports
(Claude Code's `@AGENTS.md`) and **managed copies** where it doesn't
(Copilot). The wheel is not reinvented — the conventions are the ones the
tools themselves document.

```
$ agentsdoctor audit ~/CraftCode
  ✓ AGENTS.md (source of truth)  147 lines
  ✓ CLAUDE.md (Claude Code)      thin @AGENTS.md shim
  ✗ copilot-instructions.md      not found
  ✓ legacy .cursorrules          absent (good)

score: 70/100 (warning)
issues: copilot-missing, low-coverage
next: agentsdoctor sync --tools copilot
```

## The cure, in three commands

```sh
agentsdoctor                    # audit . — diagnose (read-only)
agentsdoctor sync --yes         # write the shims/copies (dry-run by default)
agentsdoctor drift --require claude,copilot   # CI gate: exit 1 on drift
```

What `sync` writes:

- **`CLAUDE.md`** — a thin shim: `@AGENTS.md` (the import Claude Code
  documents for exactly this case). Claude-specific notes still fit: a shim
  is anything ≤ 8 lines around the import.
- **`.github/copilot-instructions.md`** — a managed copy of AGENTS.md
  (Copilot has no import syntax), stamped with a `managed by agentsdoctor`
  marker so drift can be detected.
- Never touches your hand-made files without `--force`. Never writes
  anything without `--yes`.

And `drift` is the CI half: after a PR edits AGENTS.md and forgets the
Copilot copy, the gate fails.

## The score (0-100)

| check | points | meaning |
|---|---:|---|
| AGENTS.md at root | 40 | the source of truth exists (Codex, Cursor, OpenCode read it natively) |
| CLAUDE.md is a thin shim | 20 | imports instead of duplicating; fat duplicate = drift risk |
| Copilot copy in sync | 15 | managed copy matches AGENTS.md |
| no legacy `.cursorrules` | 10 | Cursor reads AGENTS.md now — the legacy file is pure drift bait |
| coverage bonus | 5 / tool, cap 15 | GEMINI.md, .cursor/rules, .windsurf, .clinerules, CONVENTIONS.md, .opencode |

80+ healthy · 50-79 warning · below 50 critical. `--json` for tooling,
`--fail-below N` as a CI gate (same semantics as [gitward][gitward]).

## Why not just generate everything? (vs agentsync/exuno)

Generation tools rebuild per-tool files from one source — valid, but every
generated file is a copy the tool must own forever. agentsdoctor prefers the
**thin-shim philosophy** where the ecosystem already supports imports:

- a shim is 3 lines you can read in one glance and hand-edit safely;
- if agentsdoctor disappears, a shim still works — it's just a file with an
  `@AGENTS.md` import, per the tools' own docs;
- copies are managed only where imports don't exist (Copilot), and marked.

Plus the family traits: **one file, zero dependencies** (stdlib only,
curl-installable), read-only by default, 53 hermetic tests, and an
audit-first scoring mindset instead of generate-and-pray.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/tim4087/agentsdoctor/main/install.sh | bash
```

Requires python3 ≥ 3.9. That's it.

## Audit details

- **fat duplicate** — CLAUDE.md with real content while AGENTS.md exists:
  the #1 drift source, flagged loudly.
- **stale / unmanaged / orphan copilot** — managed copy drifted, hand-made
  file, or copy without its source.
- **legacy `.cursorrules`** — migrate to AGENTS.md, Cursor reads it.
- **nested AGENTS.md** — reported (an intentional standard feature).
- **coverage** — which other agents are configured in this repo.

## The family

| tool | guards |
|---|---|
| [gitward][gitward] | your local projects (git/README/LICENSE/CI score, publish) |
| [nicksonar][nicksonar] | nicknames across 480+ sites (OSINT) |
| **agentsdoctor** | your AI agent instructions |

## Tests

53 hermetic tests — pure filesystem, no network, no git.

```sh
bash tests/run_tests.sh
```

## License

MIT — see [LICENSE](LICENSE). Conventions from the public
[AGENTS.md standard][agentsmd] and Claude Code's documented `@`-imports.

[agentsmd]: https://agents.md
[gitward]: https://github.com/tim4087/gitward
[nicksonar]: https://github.com/tim4087/nicksonar
