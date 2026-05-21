# prod-factory

> **AI-driven software generation engine** — orchestrates specialized LLM agents via Together AI to produce production-ready codebases from a single project brief.

[![CI](https://github.com/prod-factory/prod-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/prod-factory/prod-factory/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/prod-factory)](https://pypi.org/project/prod-factory/)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

---

## What it does

`prod-factory` takes a plain-text project brief and drives a pipeline of specialized LLM agents to produce a complete, verified codebase:

```
Brief → Planner → Architecture Plan → [Approval] → Code Generation → Verification → Assembly
```

- **Multi-tier model fallback** — primary → secondary → tertiary model, 3 retries each (9 total)
- **Parallel task dispatch** — up to 16 concurrent tasks via asyncio semaphore
- **Verification loop** — ruff + py_compile on every Python artifact, up to 2 auto-revision cycles
- **Crash recovery** — IN_PROGRESS tasks reset to PENDING on restart
- **Zero infrastructure** — single SQLite database, no Docker, no Redis

---

## Installation

### From PyPI (once released)

```bash
pip install prod-factory
prod-factory --help
```

### From source (development)

```bash
# Prerequisites: Python 3.12+, Git
git clone https://github.com/prod-factory/prod-factory.git
cd prod-factory

# Install in editable mode with all dev and test dependencies
pip install -e ".[dev,test]"

# Apply database migrations
alembic upgrade head

# Verify the install
prod-factory --help
```

---

## Quick Start

```bash
# 1. Set your Together AI API key
prod-factory config set together_api_key sk-...

# 2. Create a new project with a brief
prod-factory new my-saas-app --brief "A SaaS task manager with user auth, REST API, and a React frontend"

# 3. Generate the architecture plan (uses GLM-5.1)
prod-factory plan my-saas-app

# 4. Review and approve the plan
prod-factory approve my-saas-app

# 5. Run the code generation pipeline
prod-factory generate my-saas-app

# 6. Monitor progress in another terminal
prod-factory status my-saas-app

# 7. Check the generated output
ls ~/.prod-factory/projects/my-saas-app/output/
```

---

## CLI Reference

| Command | Description |
|---------|-------------|
| `prod-factory new <name> --brief <text>` | Create a project from a brief |
| `prod-factory plan <name>` | Generate the architecture plan |
| `prod-factory approve <name>` | Approve plan and start generation |
| `prod-factory generate <name>` | Run the code generation pipeline |
| `prod-factory status <name>` | Show project and task status |
| `prod-factory list` | List all projects |
| `prod-factory logs <name>` | Tail the JSONL event log |
| `prod-factory pause <name>` | Pause a running generation |
| `prod-factory resume <name>` | Resume a paused generation |
| `prod-factory config set <key> <value>` | Set a configuration value |
| `prod-factory config get <key>` | Get a configuration value |
| `prod-factory config list` | List all set configuration values |

---

## Configuration

All settings can be set via environment variable, `.env` file, or `config set`:

| Key | Env Var | Default | Description |
|-----|---------|---------|-------------|
| `together_api_key` | `PROD_FACTORY_TOGETHER_API_KEY` | *(required)* | Together AI API key |
| `primary_model` | `PROD_FACTORY_PRIMARY_MODEL` | `Qwen/Qwen3-235B-A22B` | Tier-1 generation model |
| `secondary_model` | `PROD_FACTORY_SECONDARY_MODEL` | `deepseek-ai/DeepSeek-V3` | Tier-2 fallback model |
| `tertiary_model` | `PROD_FACTORY_TERTIARY_MODEL` | `meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8` | Tier-3 fallback model |
| `planner_model` | `PROD_FACTORY_PLANNER_MODEL` | `THUDM/GLM-5.1-32B-0414` | Planner agent model |
| `max_concurrent_tasks` | `PROD_FACTORY_MAX_CONCURRENT_TASKS` | `4` | Parallel task limit |
| `http_timeout_seconds` | `PROD_FACTORY_HTTP_TIMEOUT_SECONDS` | `120.0` | API call timeout |
| `sandbox_timeout_seconds` | `PROD_FACTORY_SANDBOX_TIMEOUT_SECONDS` | `120.0` | Verification subprocess timeout |
| `auto_approve_plan` | `PROD_FACTORY_AUTO_APPROVE_PLAN` | `false` | Skip plan approval (CI mode) |
| `log_level` | `PROD_FACTORY_LOG_LEVEL` | `INFO` | Log level: DEBUG/INFO/WARNING/ERROR |
| `data_dir` | `PROD_FACTORY_DATA_DIR` | `~/.prod-factory` | Root data directory |

---

## Project Structure

```
prod_factory/
├── cli/                    # Typer CLI commands and Rich output renderers
│   ├── app.py              # Root Typer application
│   ├── output.py           # Rich console helpers
│   └── commands/           # One module per CLI command (10 commands)
├── orchestrator/           # Pipeline engine
│   ├── engine.py           # OrchestratorEngine (top-level controller)
│   ├── dag.py              # DAGScheduler (async task dispatch)
│   ├── state_machine.py    # ProjectStateMachine (16 valid transitions)
│   ├── retry.py            # RetryController (exponential back-off + tier escalation)
│   └── assembler.py        # Assembler (workspace → output directory)
├── agents/                 # Agent harness
│   ├── harness.py          # AgentHarness (prompt → model → parse)
│   ├── context.py          # ContextAssembler (token budget management)
│   ├── parser.py           # OutputParser (schema validation)
│   └── prompts/            # Jinja2 prompt templates per agent role
├── gateway/                # Model gateway
│   ├── client.py           # ModelGateway (Together AI HTTP client)
│   ├── router.py           # TaskModelRouter (task type → model slug)
│   ├── rate_limiter.py     # RateLimiter (aiolimiter token bucket)
│   └── models.py           # ModelRegistry (seeds model_registry table)
├── verification/           # Code verification subsystem
│   ├── verifier.py         # Verifier (dispatch to language verifier)
│   ├── python_verifier.py  # PythonVerifier (ruff + py_compile)
│   └── sandbox.py          # SandboxExecutor (asyncio subprocess)
├── persistence/            # Data layer
│   ├── database.py         # Async engine factory, Base, WAL mode
│   ├── event_log.py        # EventLogger (append-only JSONL)
│   ├── models/             # SQLAlchemy ORM models
│   └── repositories/       # CRUD repositories
├── config/                 # Configuration
│   ├── settings.py         # AppSettings (pydantic-settings)
│   └── manager.py          # ConfigManager (TOML read/write)
├── domain/                 # Shared Pydantic domain models
│   ├── enums.py            # ProjectState, TaskState, TaskType, …
│   ├── project.py          # Project, ProjectSummary, …
│   ├── task.py             # Task, TaskResult, VerificationResult, …
│   ├── plan.py             # ArchitecturePlan, TaskSpec, …
│   ├── messages.py         # ModelRequest, ModelResponse, …
│   └── events.py           # EventRecord
└── exceptions.py           # Full exception hierarchy (15 classes)
```

---

## Development

### Running checks

```bash
make lint          # ruff check
make type-check    # mypy --strict
make test          # pytest
make test-cov      # pytest + HTML coverage report
make fmt           # ruff --fix + ruff format
```

### Database migrations

```bash
# Apply all pending migrations
alembic upgrade head

# Create a new migration
alembic revision --autogenerate -m "add_my_column"

# Rollback one step
alembic downgrade -1
```

### Pre-commit hooks

```bash
pre-commit install          # install hooks in .git/hooks/
pre-commit run --all-files  # run all hooks manually
```

### Running tests

```bash
# All tests
pytest

# Specific marker
pytest -m unit
pytest -m integration
pytest -m e2e

# With coverage
pytest --cov=prod_factory --cov-report=html
open htmlcov/index.html
```

---

## Architecture Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Runtime | Python 3.12 | `asyncio.TaskGroup`, improved error messages |
| CLI | Typer + Rich | Type-annotated commands, beautiful output |
| ORM | SQLAlchemy 2 async | Native async, type-safe `Mapped[]` columns |
| DB | SQLite + WAL | Zero infrastructure, concurrent reads |
| Validation | Pydantic v2 | Fast, strict, JSON-serialisable domain models |
| Config | pydantic-settings | Env vars → `.env` → TOML → defaults priority chain |
| Logging | structlog | Structured JSON logs, compatible with log aggregators |
| Rate limiting | aiolimiter | Token-bucket, asyncio-native |
| Build | hatchling + hatch-vcs | Git-tag-based versioning, no version files to update |
| Lint | ruff | Fast, replaces flake8 + isort + pyupgrade |
| Types | mypy --strict | Catches bugs before runtime |

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Make your changes and add tests
4. Run the full check suite: `make lint type-check test`
5. Submit a pull request

---

## License

MIT — see [LICENSE](LICENSE) for details.

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for version history.
