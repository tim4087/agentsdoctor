<!-- managed by agentsdoctor: copy of AGENTS.md — edit AGENTS.md instead -->

# AGENTS.md — agentsdoctor

> Rules for AI coding agents (and humans) working in this repo. Read this first.

## Project

Single-file Python CLI (`agentsdoctor`, stdlib only, python ≥ 3.9).
Tests live in `tests/`. No dependencies, no network, no git operations —
keep it that way.

## Invariants

- One file: all logic lives in `agentsdoctor`; tests import it by path.
- Zero dependencies: stdlib only.
- Read-only by default: nothing is written unless the user passes `--yes`;
  hand-made files are never overwritten without `--force`.
- Every new behavior needs hermetic tests in `tests/test_agentsdoctor.py`.
- CLI surface stays consistent with the family (gitward, nicksonar):
  subcommands, `--json`, `--no-color`, exit codes 0/1/2.
- Bilingual docs: every README change goes into both README.md and
  README.ru.md.

## Testing

```sh
bash tests/run_tests.sh   # must be green before any commit
```

## Repo hygiene

This repo eats its own dog food: `CLAUDE.md` is a thin `@AGENTS.md` shim,
`.github/copilot-instructions.md` is a managed copy — both written by
`agentsdoctor sync`. Run `agentsdoctor drift` in CI to keep them honest.
