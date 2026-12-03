# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Trading-R1 is a terminal app for financial research: an LLM agent (ReAct loop) over web research, market/equity/macro data tools and compute tools (valuation, risk, portfolio, fixed income, derivatives), producing cited reports. It ships as one Python package (`trading_r1`, Python >=3.12, managed with `uv`) with a Bun/TypeScript terminal UI (`tui/`, OpenTUI + Solid) bundled into the wheel at `trading_r1/_tui/`. User docs are in `README.md` and `MANUAL.md`; contribution rules in `CONTRIBUTING.md`.

## Commands

```bash
uv sync --locked                 # install Python deps
make dev                         # backend with auto-reload (uv run trading-r1 serve --reload)
make lint                        # ruff check + ruff format --check + Biome format check on tui/
make smoke                       # CLI --help for every subcommand, boots `serve` and polls /livez, then `bun install --frozen-lockfile && bunx tsc --noEmit` in tui/
make clean                       # scripts/clean.sh: remove __pycache__, .pytest_cache, .ruff_cache, coverage and build output (-n previews, --deps also removes .venv and tui/node_modules)
uv run ruff format .             # fix Python formatting (line length 100)
cd tui && bun run dev            # run the TUI directly (expects a backend)
cd tui && bunx tsc --noEmit      # TUI typecheck
```

`make lint` and `make smoke` are the CI gate (Ubuntu and macOS, Python 3.12 and 3.14) and must pass for a PR. **The repository has no test suite**, so there is no single-test command; `smoke` is the only automated check. Some docstrings mention "a test" (e.g. taxonomy validation in `runtime/taxonomy.py`), but no tests are committed.

`TR1_HOME` relocates state (default `~/.trading-r1`), `TR1_PORT` sets the backend port; use a temp `TR1_HOME` when running the backend during development, as `make smoke` does.

## Architecture

**Layering (enforced by convention, not tooling): imports go downward.** `contract`, `state` and `providers` first, then `runtime`, then `tools` and `service`. `runtime` must not import `tools`; tools reach the runtime only through registries/specs. `contract` imports neither `runtime` nor `tools`.

**Process model.** The `trading-r1` CLI (`trading_r1/cli`) launches the Bun TUI (`cli/terminal.py` finds it at `trading_r1/_tui/` in a wheel, `tui/` in a checkout), which talks to a FastAPI backend (`trading_r1/service`) over HTTP + SSE, bearer-token authenticated on `127.0.0.1`. The backend can be started by the terminal, by `trading-r1 serve`, or run as a systemd/launchd user service (`trading_r1/host`, `trading_r1/cli/daemon.py`). The backend also owns the scheduler (`scheduler/`, cron-style jobs), the Telegram listener and the session sync; the plain `app` (no backend duties) is what dev/tests serve, `backend` is the owning process.

**One run.** `research.py` (`run_research`, `run_logged`) assembles a run; `assembly.py` is the *only* place tools and skills are wired together (`build_tool_registry` -> `build_run_registry` -> `run_binder` -> `Agent`), built fresh per call so no state is shared between runs. `runtime/loop.py` is the bounded ReAct loop over a shared `RunState`; model calls go through one recovery policy (`runtime/model_call.py`, `retry.py`, `recovery.py`). `providers/` abstracts OpenAI, Anthropic, Gemini and Tauric/vLLM behind profiles (`providers/builtins.py`, user overrides in `~/.trading-r1/providers.json`).

**Tools.** A tool is a `ToolSpec` (`contract/spec.py`): a pydantic request in, a typed `Output` out. The output is authoritative (typed with `contract/units.py`, unrounded, stored as evidence as-is) and rendered once into model text by `contract/render.py`. Layout under `tools/`:
- `web/` and `core/` are the always-loaded foundation (search/visit/cite, calc, plan, `load_tool`, `load_skill`, memory, ask_user).
- `data/` (equity, market, macro) and `compute/` (valuation, risk, derivatives, fixed_income, portfolio, technical, ...) are *deferred*: the model sees only catalog lines until it calls `load_tool`, which adds their schemas to the next request. Compute tools are pure math and chain from data tools via `prev:<id>.<path>` references.
- A tool's `display_name` follows `family.name` (foundation) or `family.domain.name` (packs); `runtime/taxonomy.py` derives family/domain/discipline from it, and modes (`runtime/modes.py`: `auto`, `research`, `analytical`) foreground/background packs by that classification. A new tool must resolve to a known family/domain.
- Every price tool goes through `tools/data/pricing.py` (shared OHLCV engine, per-asset-class annualization calendars).
- Tools report expected failures with `ToolError` and raise nothing else.

**Skills** are `SKILL.md` workflow recipes (`trading_r1/skills/*`, bundled; user drop-ins from `./skills/` or `TR1_SKILLS_DIR`, a same-named skill replaces the built-in), discovered by `runtime/skill_registry.py`.

**Events and sessions.** `contract/events.py` is the single definition of the SSE protocol; the service validates every frame against it. Sessions are append-only JSONL records (`runtime/session/`, format `tauric.agent-session/1`) from which views are rebuilt by replaying events through the client's own fold.

**Generated files, do not hand-edit:** `tui/src/lib/events.gen.ts` (generated from `contract/events.py`) and `assets/taxonomy.svg`. Change the source and leave regeneration to a maintainer, per `CONTRIBUTING.md`.

## Conventions (from CONTRIBUTING.md)

- Every source file opens with `# Copyright 2026 Tauric Research` and `# SPDX-License-Identifier: Apache-2.0` (`//` in TypeScript).
- Python formatted/linted by ruff (rules E, F, I, UP, B, SIM; line length 100); TypeScript formatted by Biome (pinned `@biomejs/biome@2.6.4` via `make lint`).
- Comments say what the code does or a constraint a reader must know, never its history.
- User-facing text is short and plain; no em dash, en dash or middle dot.
- No credentials or machine-specific paths/hosts in commits. One change per PR; open an issue first for large changes or new dependencies.
- Release/CI: `.github/workflows/ci.yml` (lint + smoke + `uv tool install .`), `release.yml`, and `pages.yml` which builds the localized project site from `README.md` via `.github/site/build.py`.
