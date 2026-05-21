# Prod-Factory CLI — Production Implementation Plan

> **Status:** Phase 1 ✅ | Phase 2 ✅ | Phase 3 ✅ | Phase 4 ✅ | Phase 5 ✅ | Phase 6 ✅ | COMPLETE  
> **Document Target:** Senior engineering team handoff. Every decision is final and justified. No placeholders. No hedging.

---

## Architecture Overview

### What This System Does

**Prod-Factory CLI** is an AI-driven software generation engine delivered as a command-line tool. It accepts a free-form project brief from a developer and orchestrates a coordinated pipeline of specialized AI agents — each powered by a distinct LLM selected for that task domain — to produce a complete, verified, production-ready codebase.

The system operates through five deterministic pipeline stages:

1. **Intake & Initialization** — Parse and persist the project brief; create a project namespace and workspace directory.
2. **Planning** — Invoke the Planner agent (GLM-5.1) to decompose the brief into a directed acyclic graph (DAG) of typed tasks; surface the plan for user approval before proceeding.
3. **Generation** — Execute approved tasks concurrently (up to a configurable worker ceiling) by dispatching each to its routed agent-model pair; persist all outputs atomically.
4. **Verification** — Automatically lint, syntax-check, and run scaffolded unit tests against every generated code artifact; trigger the Revision agent on failures; escalate to human after exhausting retries.
5. **Assembly** — Merge all verified task outputs into a coherent final project directory; generate a top-level `README.md`, resolve cross-module imports, and produce an audit-ready event manifest.

The user interacts exclusively through the `prod-factory` CLI. Human-in-the-loop approval gates sit at plan approval and at irrecoverable task failure. All other steps are autonomous.

---

### Functional Domains

| # | Domain | Responsibility |
|---|--------|---------------|
| 1 | **CLI Interface** | Command parsing, flag validation, interactive prompts, JSON output mode, exit codes |
| 2 | **Project Lifecycle Management** | Project CRUD, state machine enforcement, workspace isolation, multi-project concurrency |
| 3 | **Orchestration Engine** | DAG scheduling, dependency resolution, parallel task dispatch, retry logic, pause/resume |
| 4 | **Model Gateway** | Per-task model routing, Together AI API calls, rate limiting, fallback escalation, prompt construction |
| 5 | **Agent Harness** | Agent-role-to-prompt mapping, structured output parsing, context assembly (brief + plan + prior task outputs) |
| 6 | **Verification Subsystem** | Syntax checking (AST parse), linting (Ruff / ESLint), test scaffolding and execution in sandboxed subprocess |
| 7 | **Persistence Layer** | SQLite state store (projects, tasks), append-only JSONL event log, workspace file management |
| 8 | **Sandbox Executor** | Isolated subprocess execution of generated code/tests; restricted to project-scoped temp directories; no host-level side effects |
| 9 | **Configuration & Secrets** | Global `~/.prod-factory/config.toml`, env-var override (`TOGETHER_API_KEY`), per-project config overlay |
| 10 | **Logging & Observability** | Structured `structlog` output per project; per-task log files; prompt/response archiving for full audit; DEBUG mode |

---

### Architectural Decision

**Selected Architecture: Modular Monolith — Single-Process, Plugin-Structured**

The system is a **modular monolith**: all components run within a single Python process, but are organized into strictly decoupled internal modules with explicit interfaces. There is no microservices split, no separate worker fleet, and no message broker.

**Justification:**

- **Target deployment is a single developer's machine or a CI VM.** The operational overhead of containerized microservices (service discovery, network serialization, orchestration infra) is unjustifiable when the execution host is one machine and the user is a single operator.
- **All heavy lifting is remote (Together AI API calls).** The local process's computational role is orchestration logic and I/O, not compute-intensive work. A distributed compute model solves a problem that does not exist here.
- **Concurrency requirements are bounded and async-safe.** Parallel task execution (up to N CPU cores) maps cleanly to Python `asyncio` with a bounded `asyncio.Semaphore` — no separate worker processes, no distributed queue.
- **State integrity is simpler in-process.** SQLite with WAL mode provides ACID durability within a single process without distributed transaction complexity. A microservice split would require distributed saga patterns for state consistency — disproportionate complexity.
- **Plugin-structured monolith preserves extensibility.** Each functional domain (Model Gateway, Verification, Sandbox) is a well-defined internal module with a protocol interface, allowing future extraction to a separate service if scale demands it, without architectural refactoring.

**Rejected alternatives:**

- *Microservices:* Operational overhead (Docker Compose, service mesh, inter-service auth) is not justified for a single-user CLI with no network-facing surface. Adds ~3× infra complexity for zero UX benefit.
- *Serverless functions:* Stateless invocation model is fundamentally incompatible with the long-running, stateful, resumable pipeline. Cold start latency and 15-minute execution limits (AWS Lambda) would break multi-hour generation runs.
- *Worker queue (Celery + Redis):* Adds two infrastructure dependencies (Redis, Celery broker) that must be running before the CLI can work. For a dev-local tool, this is unacceptable. The async task scheduler built into the orchestration engine replaces this cleanly.

---

### Deployment Model

The tool is distributed as a **pip-installable Python package** (`pip install prod-factory`). It runs entirely on the user's host machine (Linux, macOS, Windows). No server, no daemon, no background service is required to be running between commands. State persists on disk between invocations via SQLite.

API calls exit to **Together AI** over HTTPS. No other inbound or outbound network surface exists. The tool is entirely pull-based; no webhook, no callback server.

**Scalability profile:** Vertical only. A single instance on a modern developer workstation (8 cores, 16 GB RAM) can sustain 8–16 concurrent AI API calls (bound by `asyncio` semaphore and Together AI rate limits), processing medium projects (20–50 modules) in 15–60 minutes. Horizontal scaling is not in scope for v1; the architecture does not preclude it.

---

### System Architecture Diagram

The diagram below shows the full component graph: user entry points, internal module boundaries, data flow through the pipeline, and external service integrations.

```mermaid
flowchart TD
    %% ── User Layer ──────────────────────────────────────────
    USER(["👤 Developer (Terminal)"])

    %% ── CLI Interface ───────────────────────────────────────
    subgraph CLI ["CLI Interface Layer (Typer + Click)"]
        CMD_INIT["init"]
        CMD_PLAN["plan"]
        CMD_GEN["generate"]
        CMD_ASSEMBLE["assemble"]
        CMD_MGMT["status / list / logs / retry\npause / resume / cancel"]
    end

    %% ── Core Application ────────────────────────────────────
    subgraph CORE ["Core Application Process (asyncio event loop)"]
        direction TB

        subgraph ORCH ["Orchestration Engine"]
            SM["Project State Machine"]
            DAG["DAG Scheduler"]
            RETRY["Retry & Backoff Controller"]
        end

        subgraph AGENT ["Agent Harness"]
            PR["Prompt Builder"]
            CTX["Context Assembler\n(brief + plan + prior outputs)"]
            PARSE["Structured Output Parser"]
        end

        subgraph GW ["Model Gateway"]
            ROUTER["Task → Model Router"]
            RATELIM["Rate Limiter\n(token-bucket)"]
            FALLBACK["Fallback Escalator"]
        end

        subgraph VERIFY ["Verification Subsystem"]
            LINT["Linter Runner\n(Ruff / ESLint)"]
            SYNCHK["Syntax Checker (AST parse)"]
            TESTRUN["Test Runner (sandboxed)"]
        end

        subgraph PERSIST ["Persistence Layer"]
            DB[("SQLite DB (WAL mode)\nProjects · Tasks")]
            EVTLOG[("Append-only JSONL\nEvent Log")]
            FS["Workspace File Manager\n(project-scoped dirs)"]
        end

        APPROVAL["Human Approval Gate\n(interactive CLI prompt)"]
        CFG["Config & Secrets Manager\n(config.toml + env vars)"]
        LOG["Structured Logger\n(structlog + per-project files)"]
    end

    %% ── Sandbox ─────────────────────────────────────────────
    subgraph SBX ["Sandbox Executor"]
        SBXPROC["Restricted Subprocess\n(project tmp dir only)"]
    end

    %% ── External ────────────────────────────────────────────
    subgraph EXT ["External Services (Together AI — HTTPS only)"]
        direction LR
        GLM["GLM-5.1\n(Planner / UI / Docs)"]
        QWENC["Qwen3-Coder-480B\n(Backend / Tests / DevOps)"]
        MINIMAX["MiniMax M2.7\n(Bulk Code / Scripts)"]
        GEMMA["Gemma 4 31B\n(Verifier / QA / Review)"]
        DEEPSEEK["DeepSeek V4-Pro\n(Research / RAG / Long-ctx)"]
        QWENP["Qwen3.6-Plus\n(Large-ctx / Fallback Primary)"]
        KIMI["Kimi-K2.6\n(Architecture / UI Fallback)"]
    end

    %% ── Flows ───────────────────────────────────────────────
    USER -->|"CLI commands"| CLI
    CMD_INIT --> SM
    CMD_PLAN --> SM
    CMD_GEN  --> SM
    CMD_ASSEMBLE --> SM
    CMD_MGMT --> SM

    SM -->|"state transitions"| DAG
    SM -->|"write / read"| DB
    SM -->|"emit events"| EVTLOG

    DAG -->|"dispatch ready tasks"| AGENT
    DAG --> RETRY
    RETRY -->|"re-queue task"| DAG

    AGENT --> PR
    PR --> CTX
    CTX -->|"assembled prompt"| GW

    GW --> ROUTER
    ROUTER --> RATELIM
    RATELIM -->|"API request"| EXT
    EXT -->|"raw response"| FALLBACK
    FALLBACK -->|"parsed result"| PARSE

    PARSE -->|"code / text artifact"| FS
    PARSE -->|"task output recorded"| DB

    FS -->|"code artifact"| VERIFY
    VERIFY --> LINT
    VERIFY --> SYNCHK
    VERIFY -->|"execute tests"| SBXPROC
    SBXPROC -->|"exit code + stdout"| TESTRUN
    TESTRUN -->|"pass"| DAG
    TESTRUN -->|"fail — retry"| RETRY
    TESTRUN -->|"fail — escalate"| APPROVAL

    APPROVAL -->|"user decision"| SM
    APPROVAL --> EVTLOG

    SM -->|"all tasks done"| CMD_ASSEMBLE
    CMD_ASSEMBLE --> FS

    CFG -.->|"API keys, defaults"| GW
    CFG -.->|"concurrency limits"| DAG
    LOG -.->|"structured events"| EVTLOG

    style USER fill:#4f46e5,color:#fff
    style APPROVAL fill:#f59e0b,color:#000
    style DB fill:#10b981,color:#fff
    style EVTLOG fill:#10b981,color:#fff
```

---

### Data Flow Summary

| Stage | Trigger | Primary Data Movement |
|-------|---------|----------------------|
| `init` | User command | Brief text → DB (Project record) + workspace dir created |
| `plan` | User command | Project brief → GLM-5.1 → DAG JSON → DB (Task records) → human approval gate |
| `generate` | User command | Task records → Agent Harness → Model Gateway → Together AI → artifact files + DB update |
| `verify` | Automatic (per task) | Artifact files → Linter/Sandbox → pass/fail signal → DAG or Retry or Approval |
| `assemble` | User command | All verified artifact files → merged output dir + README + event manifest |

Every state transition writes to SQLite atomically. Every AI prompt and response is archived in the JSONL event log. On crash recovery, the orchestrator reads DB state — not the event log — to reconstruct the in-memory task graph and resume from the last consistent checkpoint.

---

## Technology Stack

### Layer 1 — Language Runtime

**Decision: Python 3.12**

Python 3.12 is the sole language for all application code. The AI/ML ecosystem (LLM SDKs, async HTTP, data validation) is Python-native and matures faster there than in any other language. Python 3.12 adds significant `asyncio` performance improvements and faster CPython bytecode evaluation. `tomllib` was added to the stdlib in Python 3.11 (read-only); Python 3.12 is chosen over 3.11 for the async performance gains and to give a stable, well-tested baseline. `tomli-w>=1.0` is declared as a production dependency for TOML write operations, since `tomllib` is read-only. The CLI target audience (developers, devops engineers) universally have Python available; a Go or Rust binary would require cross-compilation for three platforms with no meaningful benefit given that all latency is network-bound to Together AI.

**Rejected:** Go — excellent binary distribution, but lacks mature async LLM SDKs and the structured output parsing (Pydantic) ecosystem. Node.js/TypeScript — viable async runtime, but Python's `asyncio` + `httpx` is equivalent and better integrated with AI tooling. Rust — unjustifiable compile-time complexity for an I/O-bound orchestrator.

---

### Layer 2 — CLI Framework

**Decision: [Typer](https://typer.tiangolo.com/) (v0.12+) backed by Click**

Typer provides type-annotated command definitions with zero boilerplate — subcommands, flags, options, and help text are generated from Python function signatures and docstrings. It wraps Click under the hood, so the full Click escape hatch (custom parameter types, shell completion generation via `--install-completion`) is available. Typer produces `--help` output that is readable and complete without manual curation. Rich integration (via `rich`) gives coloured progress output, tables for `status`/`list`, and syntax-highlighted JSON — all critical for the UX requirements in the spec.

**Rejected:** `argparse` — verbose, error-prone for nested subcommands, no built-in Rich integration. Raw Click — requires more boilerplate than Typer with no additional capability for this use case. `fire` — inadequate control over help text, exit codes, and structured parameter validation.

---

### Layer 3 — Async Runtime & Concurrency Model

**Decision: Python `asyncio` with `anyio` compatibility shim + `asyncio.Semaphore` for task concurrency**

All AI API calls, file I/O, and DB writes are async. The orchestrator runs a single `asyncio` event loop per `prod-factory` invocation. Parallel task dispatch uses `asyncio.gather()` bounded by an `asyncio.Semaphore(n)` where `n` defaults to `min(cpu_count, 8)` and is user-configurable via `--limit`. `anyio` is used as the compatibility shim so that the internal transport layer is testable with `pytest-anyio` without restructuring production code.

`httpx` with `AsyncClient` handles all outbound HTTP (Together AI calls). No threads are spawned by the orchestrator itself; only the Sandbox Executor spawns subprocesses via `asyncio.create_subprocess_exec`.

**Rejected:** `threading.ThreadPoolExecutor` — shareable state between threads requires explicit locking throughout the codebase; `asyncio` gives cooperative concurrency with zero lock overhead for the I/O-dominant workload. `multiprocessing` — process-per-task model with serialization cost and no shared SQLite connection; overkill and slower for API-bound work. Celery — as rejected in Phase 1: requires a running broker, incompatible with zero-infrastructure CLI requirement.

---

### Layer 4 — Persistence

**Decision: SQLite 3 (WAL mode) via SQLAlchemy 2.x async ORM + Alembic migrations**

SQLite with WAL (Write-Ahead Logging) mode provides full ACID guarantees, supports multiple concurrent readers (across simultaneous `prod-factory status` invocations while `generate` runs), and requires zero server infrastructure. The database file lives at `~/.prod-factory/state.db`. `aiosqlite` provides the async driver layer; SQLAlchemy 2.x's async session API wraps it with an ORM that maps directly to the Project and Task entities. Alembic manages schema migrations — critical for a pip-installable tool that users upgrade over time.

The append-only JSONL event log is a flat file per project at `~/.prod-factory/projects/<id>/events.jsonl`. It is written with `aiofiles` in append mode; no DB involvement. This separation means the event log can be `tail -f`'d, `grep`'d, and `jq`'d independently of the ORM.

**Rejected:** PostgreSQL — requires a running server; violates the zero-infrastructure constraint. TinyDB / JSON files for state — no transactions, no concurrency safety, no query capability. Raw `sqlite3` (sync) — blocks the event loop during writes; `aiosqlite` + SQLAlchemy async removes this at negligible overhead cost.

---

### Layer 5 — Data Validation & Structured Output

**Decision: Pydantic v2**

All domain models (Project, Task, Brief, ArchitecturePlan, TaskOutput, ModelConfig) are Pydantic v2 `BaseModel` subclasses. This gives: (1) automatic JSON schema generation used in AI prompt construction (the model is told exactly what JSON shape to return), (2) runtime validation of every AI response before it touches the DB, (3) serialisation/deserialisation for the JSONL event log, and (4) SQLAlchemy integration via `pydantic-settings` for config models. Pydantic v2's Rust-backed validation core is ~5–50× faster than v1, relevant when parsing large AI responses.

**Rejected:** `dataclasses` + `marshmallow` — two libraries doing the job of one; no JSON schema generation for prompt engineering. `attrs` — no JSON schema generation, weaker ecosystem integration with FastAPI/SQLAlchemy tooling that may be reused in future.

---

### Layer 6 — Configuration & Secrets

**Decision: `pydantic-settings` for config model + TOML file (`~/.prod-factory/config.toml`) + environment variable override**

`pydantic-settings` reads from three sources in priority order: environment variables → `.env` file → `config.toml` defaults. This means `TOGETHER_API_KEY` set in the shell always wins over the config file, which is the expected developer behaviour. The config file is TOML (not JSON or YAML) because Python 3.11+ includes `tomllib` in stdlib (read-only) and `tomli-w>=1.0` handles writes — `tomli-w` is a declared production dependency in `pyproject.toml`. Secrets (API keys) are never logged; `pydantic-settings` marks secret fields with `SecretStr` which redacts them from `repr()` and log serialisation automatically.

**Rejected:** `.env`-only approach — poor UX for multi-key configuration; TOML gives structure and comments. YAML — requires PyYAML, a non-trivial dependency with historical CVEs; TOML is simpler and safer. Keychain/OS secret store — adds platform-specific code for negligible security benefit given that the primary threat model is already covered by env-var isolation.

---

### Layer 7 — Logging & Observability

**Decision: `structlog` with JSON renderer in production, ConsoleRenderer in interactive mode**

`structlog` provides structured, context-bound logging where each log record carries a `project_id` and `task_id` automatically bound at context creation. In interactive terminals, it renders as coloured human-readable lines. When `--json` is passed or stdout is not a TTY, it emits newline-delimited JSON — machine-parseable for log aggregators. Per-project log files are written to `~/.prod-factory/projects/<id>/run.log` using `structlog`'s `FileHandler`. Every AI prompt and raw response is logged at `DEBUG` level to `~/.prod-factory/projects/<id>/ai_trace.log`, providing the full audit trail required by the spec.

Log levels: `INFO` for pipeline stage transitions, `WARNING` for retries and fallbacks, `ERROR` for task failures, `DEBUG` for prompts/responses and internal state. `--verbose` raises the global level to `DEBUG`; `--quiet` suppresses everything below `WARNING`.

**Rejected:** Standard `logging` module — no structured context binding, verbose configuration, no built-in JSON renderer without third-party formatters. `loguru` — simpler API but no structured context propagation across async tasks; `structlog` handles `asyncio` context variables natively via `contextvars`.

**Async context binding pattern** (mandatory for all developers):
```python
# At task dispatch start — bind project_id and task_id to the async context
structlog.contextvars.bind_contextvars(project_id=project.id, task_id=task.id)
try:
    ...  # all log calls within this coroutine automatically carry project_id + task_id
finally:
    structlog.contextvars.clear_contextvars()  # must clear to avoid context leak across tasks
```
Do NOT use `structlog.get_logger().bind(...)` for per-task context — this creates a new logger instance that does not propagate context to nested callees. `bind_contextvars` / `clear_contextvars` are the only approved pattern.

---

### Layer 8 — AI Model Gateway & HTTP Client

**Decision: Custom `ModelGateway` class built on `httpx.AsyncClient`; Together AI via OpenAI-compatible REST endpoint**

All LLM calls route through a single `ModelGateway` service class wrapping `httpx.AsyncClient`. Together AI exposes an OpenAI-compatible `/v1/chat/completions` endpoint. We use `httpx` directly rather than the `openai` SDK for three reasons: (1) granular per-task timeout and retry configuration without conflicting with the SDK's own retry logic, (2) easy base-URL swap for local endpoints (Ollama, LM Studio) via a single config value, (3) response validation is Pydantic-first — the raw JSON never passes through an SDK's own model classes.

The gateway exposes one async method:
```python
async def complete(task_type: TaskType, messages: list[Message], **kwargs) -> ModelResponse
```
Internally: resolves task type → model name via routing table → enforces token-bucket rate limiting per model (`aiolimiter`) → calls Together AI → validates response with Pydantic → triggers fallback to secondary model on `429`, `503`, or empty-content.

**Model Routing Table** (final, from `model-selection.md`):

| Task Type | Primary | Secondary | Tertiary |
|-----------|---------|-----------|----------|
| `planning` / `requirements_analysis` | GLM-5.1 | Qwen3.6-Plus | DeepSeek-V4-Pro |
| `system_architecture` | GLM-5.1 | Kimi-K2.6 | Qwen3.6-Plus |
| `ui_design` / `frontend_codegen` | GLM-5.1 | Kimi-K2.6 | Qwen3-Coder-480B |
| `backend_codegen` / `api_impl` | Qwen3-Coder-480B | MiniMax-M2.7 | GLM-5.1 |
| `business_logic` | MiniMax-M2.7 | Qwen3-Coder-480B | GLM-5.1 |
| `schema_design` | GLM-5.1 | Qwen3-Coder-480B | MiniMax-M2.7 |
| `test_generation` | Qwen3-Coder-480B | Gemma-4-31B | MiniMax-M2.7 |
| `security_review` | Gemma-4-31B | DeepSeek-V4-Pro | GLM-5.1 |
| `devops_scripts` | MiniMax-M2.7 | Qwen3-Coder-480B | Gemma-4-31B |
| `documentation` | GLM-5.1 | Gemma-4-31B | Kimi-K2.6 |
| `rag_retrieval` / `long_context` | DeepSeek-V4-Pro | Qwen3.6-Plus | GLM-5.1 |
| `verification_revision` | Gemma-4-31B | Qwen3-Coder-480B | MiniMax-M2.7 |
| `assembly_readme` | GLM-5.1 | Gemma-4-31B | — |

**Rejected:** LangChain — heavyweight abstraction with its own state management and breaking API history; the orchestrator's own Agent Harness replaces it cleanly with better testability. `openai` SDK directly — couples response types to OpenAI's schema rather than our validated Pydantic models; precludes easy backend swapping.

---

### Layer 9 — Verification Toolchain

**Decision: `ruff check` (Python) + `ast.parse()` syntax gate + `eslint` (JS/TS, optional) + `asyncio` subprocess test runner**

For Python artifacts: `ast.parse()` is the zero-dependency syntax gate run first — `SyntaxError` aborts immediately without invoking lint. `ruff check --output-format json` then runs in under 100 ms, returning machine-parseable error objects consumed by the orchestrator. For JavaScript/TypeScript: `npx eslint --format json` runs in the sandboxed subprocess. Node.js is an **optional system dependency** — its absence is detected at startup, the user is warned, and JS verification degrades gracefully to `acorn`-based syntax checking (bundled).

Test execution uses `asyncio.create_subprocess_exec` with a 120 s default timeout. `cwd` is the project's isolated workspace; no host filesystem access outside it. Exit code 0 = pass; any non-zero = fail, stderr captured as the failure reason surfaced in the retry prompt.

The `VerificationDispatcher` is a concrete class that routes by task type using the `VERIFICATION_ROUTING` table. Adding Go (`go vet`), Rust (`cargo check`), or any other language requires only a new `LanguageVerifier` implementation and a table entry - zero orchestrator changes.

**Rejected:** Running lint synchronously in the event loop — blocks all concurrent AI calls; all verification is async subprocess. Ruff auto-fix during verification — would silently mutate AI output, obscuring what the model actually produced; fixes are delegated to the Revision agent.

---

### Layer 10 — Sandbox Executor

**Decision: `asyncio` subprocess with project-scoped `cwd` + resource limits; Docker upgrade when available on host**

Generated code tests run via `asyncio.create_subprocess_exec` with `cwd` fixed to `~/.prod-factory/projects/<id>/sandbox/`. The subprocess inherits only an explicit env allowlist (`PATH`, `PYTHONPATH`, `NODE_PATH`).

**Linux/macOS resource limits:** `resource.setrlimit(resource.RLIMIT_DATA, (512*1024*1024, 512*1024*1024))` + `resource.setrlimit(resource.RLIMIT_CPU, (30, 30))` applied via `preexec_fn` in `asyncio.create_subprocess_exec`. `RLIMIT_DATA` caps the heap/data segment (the correct limit for generated-code memory usage) without triggering false-positive crashes caused by Python's large virtual address space footprint at startup. **`RLIMIT_AS` (virtual address space) is explicitly NOT used** — a 512 MB `RLIMIT_AS` causes the Python subprocess to crash at import time on 64-bit Linux because Python's own startup virtual footprint exceeds 512 MB due to shared-library mmaps, regardless of actual physical memory usage. `RLIMIT_DATA` is the correct and safe limit. This is zero-dependency (stdlib `resource` module). Note: `RLIMIT_DATA` enforcement varies on macOS; Docker mode is the production-recommended path for reliable memory enforcement on all platforms.

**Windows resource limits:** Memory capping via Win32 Job Objects requires `pywin32` (`win32job` module), declared as a Windows-conditional dependency (`pywin32>=306; sys_platform=="win32"`). On Windows the `SandboxExecutor.__init__` calls `win32job.CreateJobObject()` + `win32job.SetInformationJobObject()` with `JobObjectExtendedLimitInformation` to cap working-set memory at 512 MB, then `win32job.AssignProcessToJobObject()` after subprocess creation. CPU time is enforced by an `asyncio.wait_for` watchdog coroutine (no native CPU-time limit on Windows without kernel-mode APIs). Windows users who cannot install `pywin32` will receive a startup warning: `Warning: pywin32 not available; sandbox memory limits disabled on Windows.` and execution continues with time-limit-only enforcement.

If `docker info` succeeds at startup, the executor transparently upgrades to Docker isolation: `python:3.12-slim` container, workspace bind-mounted read-only, writable `/tmp` scratch. The orchestrator sees the same `(exit_code, stdout, stderr)` tuple regardless of isolation backend.

**Rejected:** Docker-only — not universally available; the subprocess fallback ensures zero-infra operation. VM isolation (Firecracker) — 300 ms+ startup per test is unacceptable at 30+ modules per project.

---

### Layer 11 — Packaging & Distribution

**Decision: `hatchling` build backend + `hatch-vcs` for version + PyPI distribution; `pipx` as recommended install method**

Single `pyproject.toml` (PEP 517/518/621). Entry point:
```toml
[project.scripts]
prod-factory = "prod_factory.cli:app"
```
`hatch-vcs` derives `__version__` from git tags — no manual version file. `pipx install prod-factory` is the first-class documented path; it fully isolates the tool's dependencies from the user's environment. PyPI publish uses OIDC trusted publishing — no stored API tokens in CI.

**Rejected:** `setuptools` + `setup.py` — legacy. `PyInstaller` standalone binary — 80–150 MB artifact, 3-OS build matrix, no meaningful UX improvement over `pipx`.

---

### Layer 12 — Testing Framework

**Decision: `pytest` + `pytest-anyio` + `respx` + `factory_boy`**

`pytest-anyio` runs async tests under the same `anyio` backend as production, ensuring event-loop behaviour matches. `respx` mocks `httpx` at the transport layer — all Together AI calls return pre-canned Pydantic-valid fixtures with zero network access. `factory_boy` provides `ProjectFactory` and `TaskFactory` classes that generate realistic `Project` and `Task` Pydantic model instances; these are used in all unit and integration tests as the canonical fixture source (do not construct domain objects by hand in tests — always use the factory to remain resilient to schema changes). Coverage gate: 85% line coverage enforced in CI via `pytest-cov`.

Test layers: **unit** (mocked I/O, isolated modules), **integration** (full pipeline with mock AI + real SQLite in temp dir), **contract** (Pydantic schema validation of representative AI response payloads), **concurrency** (parallel task dispatch stress tests checking for race conditions).

---

### Layer 13 — CI/CD

**Decision: GitHub Actions — 3-OS matrix (ubuntu, macos, windows) × Python 3.12 + OIDC PyPI publish on tag**

Every push/PR runs: `ruff check` → `mypy --strict` → `pytest -x --cov --cov-fail-under=85`. Release workflow triggers on `v*` tags: build wheel + sdist → test → publish to PyPI via OIDC. Dependabot updates Python dependencies weekly. The 3-OS matrix is the portability integration test.

---

### Consolidated Stack Reference Table

| Layer | Decision | Version | Justification Summary |
|-------|----------|---------|----------------------|
| Language | Python | 3.12 | Ecosystem fit, async perf, stdlib `tomllib` |
| CLI Framework | Typer + Rich | 0.12+ | Type-annotated commands, Rich UX, Click escape hatch |
| Async Runtime | asyncio + anyio | stdlib / 4.x | I/O-bound workload, no broker needed |
| HTTP Client | httpx AsyncClient | 0.27+ | Full async, granular timeout/retry, base-URL swap |
| ORM | SQLAlchemy 2.x async + aiosqlite | 2.0+ | ACID without a server, async-native |
| Migrations | Alembic | 1.13+ | Schema versioning for pip-upgradeable installs |
| Event Log | JSONL flat file via aiofiles | — | Grep/jq-able audit trail, decoupled from ORM |
| Data Validation | Pydantic v2 | 2.7+ | JSON schema for prompts, Rust-speed validation |
| Config | pydantic-settings + TOML | 2.x | Env-var priority, `SecretStr` redaction |
| TOML Writes | tomli-w | 1.0+ | Write support for `config.toml`; `tomllib` stdlib is read-only |
| Logging | structlog | 24.x | Async context binding, console + JSON dual renderer |
| AI Gateway | Custom `ModelGateway` + httpx | — | Full routing control, rate limiting, Pydantic validation |
| Rate Limiting | aiolimiter | 1.1+ | Per-model async token buckets |
| AI Provider | Together AI (OpenAI-compatible) | — | Hosts all 7 models; single API key |
| LLM Models | GLM-5.1 · Qwen3-Coder-480B · MiniMax-M2.7 · Gemma-4-31B · DeepSeek-V4-Pro · Qwen3.6-Plus · Kimi-K2.6 | — | Per-task routing from model-selection research |
| Python Verifier | Ruff + ast.parse() | 0.4+ | Sub-100 ms, JSON output, zero config |
| JS Verifier | ESLint (optional Node.js) | 9.x | Standard; graceful degradation if Node absent |
| Sandbox | asyncio subprocess + optional Docker | — | Zero-infra fallback; transparent Docker upgrade |
| Build Backend | hatchling + hatch-vcs | 1.21+ | Declarative, git-tag versioning, PEP 621 |
| Distribution | PyPI via pipx | — | Dependency-isolated install |
| Test Runner | pytest + pytest-anyio + respx | 8.x / 0.23+ / 0.21+ | Async parity, zero-network AI mocking |
| CI | GitHub Actions (3-OS matrix) | — | Portability validation, OIDC PyPI publish |
| Type Checker | mypy --strict | 1.10+ | Async type correctness enforced in CI |

---

## Features & Data Model

### Domain 1 — Project Intake & Initialization

#### F-1.1 Project Creation (`init`)
**Behaviour:** `prod-factory init --name <name> --brief-file <path>` (or `--brief "<text>"`) creates a new project record, assigns a UUID, creates the workspace directory at `~/.prod-factory/projects/<uuid>/` (or at the path given by `--workspace-path`), and writes the brief to `brief.txt` in that directory. Exits with a confirmation summary and the project UUID.

`--workspace-path <dir>` (optional) overrides the default `~/.prod-factory/` workspace root for this project only. Useful when the home directory is on a small disk; the given path must be an absolute, writable directory. The path is stored in the project record and respected by all subsequent commands (`generate`, `assemble`, `logs`) without requiring the user to re-specify it.

**Implementation notes:** Project names must match `^[a-zA-Z0-9_-]{1,64}$` and must be globally unique within the state DB. Name collision produces a clear error with a suggestion to use `list` to see existing projects. The `--brief` inline flag supports multi-line input via shell quoting; for large briefs (>10 KB) the file path flag is recommended and enforced by a soft warning. Brief text is stored verbatim in the DB and also written to disk; the disk copy is the canonical source for agent prompts.

#### F-1.2 Brief Validation & Enrichment
**Behaviour:** Before storing, the brief passes through a structural validation step: minimum 50 characters, at least one identifiable intent (keyword detection: "build", "create", "design", "develop", "implement", "generate", "write", "make", "add", "integrate", "migrate", "refactor"). If the brief is too short or ambiguous, the CLI prints a warning and asks the user to confirm or augment. This is not an AI call — it is a deterministic heuristic gate.  
**Implementation notes:** Brief enrichment is an optional future feature (AI-assisted brief expansion). For v1, validation is purely rule-based to keep `init` fast and offline-capable. The validation result is stored as `brief_quality_flags` JSON in the Project record.

#### F-1.3 Language & Framework Targeting
**Behaviour:** `--language <lang>` and `--framework <name>` optional flags constrain the Planner agent's output. Supported values are enumerated and validated at parse time. Examples: `--language python --framework fastapi`, `--language typescript --framework nextjs`. These are stored as project-level constraints and injected into all agent prompts.  
**Implementation notes:** Unsupported language/framework combinations produce an error at init time, not at plan time. The constraint list is a config-driven enum, not hardcoded, so new entries are added via config without code changes.

---

### Domain 2 — Planning

#### F-2.1 AI-Driven Plan Generation (`plan`)
**Behaviour:** `prod-factory plan --project <name>` invokes the Planner agent (GLM-5.1). The agent receives the brief, language/framework constraints, and a JSON schema defining the required `ArchitecturePlan` output format. It returns a DAG of typed tasks. The CLI renders the plan as a Rich table (task name, type, dependencies, assigned model, estimated complexity S/M/L). Project state transitions: `CREATED → PLANNING → AWAITING_APPROVAL`.  
**Implementation notes:** The Planner prompt includes the full Pydantic JSON schema for `ArchitecturePlan` in the system message, forcing structured output. If the model returns malformed JSON, the output parser retries the call once with an explicit correction prompt ("Your previous response was not valid JSON. Return only the JSON object matching this schema: ...") before failing the planning stage. Task IDs within the plan are assigned by the orchestrator (not by the model) to guarantee uniqueness.

#### F-2.2 Plan Review & Human Approval Gate
**Behaviour:** After plan generation, the CLI prints the full plan and prompts: `Approve this plan? [y/N] (or 'e' to export plan JSON for editing)`. Typing `y` transitions state to `GENERATING`. Typing `N` or pressing Enter rejects and resets to `CREATED` (the user can re-run `plan`). Typing `e` exports `plan.json` to the current directory for manual editing; after editing, the user runs `prod-factory plan --project <name> --import plan.json` to load the modified plan.  
**Implementation notes:** The `--auto-approve` flag bypasses the interactive prompt (for CI pipelines), directly transitioning to `GENERATING`. TTY detection: if stdin is not a TTY and `--auto-approve` is not set, the command exits with code 2 and a clear message. The exported plan JSON is fully round-trippable through the Pydantic `ArchitecturePlan` schema.

#### F-2.3 Plan Re-generation (`plan --update`)
**Behaviour:** `prod-factory plan --project <name> --update` re-runs planning from scratch, discarding any prior plan and resetting all associated tasks. Only allowed when the project is in `CREATED`, `AWAITING_APPROVAL`, or `FAILED` state — not while `GENERATING` is active.  
**Implementation notes:** Re-generation preserves the original brief. It does not preserve prior task outputs. If called while generation is running, the command fails with a clear state-conflict error.

---

### Domain 3 — Generation (Orchestration Engine)

#### F-3.1 Parallel Task Dispatch (`generate`)
**Behaviour:** `prod-factory generate --project <name> [--limit N] [--dry-run]` starts the async orchestration loop. Tasks with no unmet dependencies are dispatched immediately, up to the `--limit N` concurrency ceiling (default: `min(cpu_count, 8)`; minimum: 1; maximum: 32). As tasks complete, newly unblocked tasks are dispatched automatically. A live Rich progress display shows task names, status (PENDING / IN_PROGRESS / COMPLETED / FAILED), and elapsed time per task.

`--limit N` (integer, optional) sets the maximum number of AI tasks dispatched concurrently. It overrides `AppSettings.max_concurrency` for this invocation only. Example: `prod-factory generate --project MyApp --limit 4`.  
**Implementation notes:** The DAG scheduler uses a topological sort at startup to build an execution order. At runtime it maintains a ready-queue: tasks whose dependency set is a subset of `COMPLETED` task IDs. The `asyncio.Semaphore` gates actual concurrent API calls. Task state is written to SQLite atomically after every state change (not buffered), so any crash leaves the DB in a consistent last-known state.

**Pre-generation disk space check (C-6):** Before dispatching any tasks, `run_generate()` calls `shutil.disk_usage(project.workspace_path).free` and computes the estimate `pending_task_count × 2 × 1024 × 1024` bytes (2 MB per pending task is a conservative per-task artifact estimate). If `free < estimate`, a `WARNING`-level log is emitted and the following message is printed to stderr: `Warning: Low disk space on workspace volume (<X> MB free, ~<Y> MB estimated). Generation will continue but may fail mid-run. Use --workspace-path on init to redirect to a larger disk.` This is a **non-blocking warning** — generation is not aborted. The check runs **once at startup** before the first task is dispatched, not per-task. Unit test: mock `shutil.disk_usage` to return a low-space value; assert warning emitted and generation proceeds.

#### F-3.2 Context-Aware Prompt Construction
**Behaviour:** Each task's prompt is assembled from four components: (1) the global system role for the agent type, (2) the project brief, (3) the task's specific description and constraints from the ArchitecturePlan, (4) the `output_path` and `output_content` of all dependency tasks (injected as prior context). This gives each agent full awareness of what upstream agents produced.  
**Implementation notes:** Context injection is character-budget-aware using the approximation 4 chars ≈ 1 token. The `ContextAssembler` computes the total character budget as `(model_context_window_tokens - 4096) × 4`. The 4,096-token reserve guarantees headroom for the model's response. If total dependency output characters exceed the remaining budget (after deducting the system message and task description), each dependency output is truncated to **first 8,000 chars + last 2,000 chars** with a `[... N chars truncated ...]` marker. When even 10,000 chars per dep would exceed the budget, the budget is divided equally across all deps. This operation is deterministic and requires no AI call.

#### F-3.3 Model Fallback & Retry
**Behaviour:** On API failure (`429`, `503`, timeout, empty content), the gateway waits for the rate-limit retry-after header (or a configurable backoff: 2s, 4s, 8s) and retries up to 3 times on the primary model. After 3 primary failures, it transparently switches to the secondary model and resets the retry counter. After 3 secondary failures, it tries the tertiary model. If all three exhausted, the task is marked `FAILED` and the user is prompted.  
**Implementation notes:** Two independent counters track failures: `Task.retry_count` tracks **gateway/model retries only** (429s, timeouts, API errors, model fallbacks) and increments on each attempt regardless of model tier. Its ceiling is `Task.max_retries = 9` (3 per tier × 3 tiers). `Task.revision_count` tracks **verification-driven revisions only** (lint failures, syntax errors, test failures) and increments each time `AgentHarness.run_revision()` is called. Its ceiling is `Task.max_revisions = 2`. These counters are completely independent — a task can exhaust `retry_count` (all 9 API attempts failed) or `revision_count` (2 revision cycles failed) or both, and each path triggers the human escalation gate independently. The user sees a concise inline message: `Task "Create Login API" → attempt 2/3 on Qwen3-Coder-480B...` without halting the progress display.

**`ModelGateway.complete()` ownership of retry counter (M-3):** `ModelGateway.complete()` raises immediately on first failure — it performs **no internal retry loop** and no counter increment. `OrchestratorEngine` catches the raised exception, delegates to `RetryController` to increment `Task.retry_count`, compute the correct model slug for the next tier, and calculate the backoff duration, then re-dispatches the task. This keeps the gateway stateless and decoupled from the persistence layer.

**`AgentOutputParseError` correction-retry semantics (M-1):** When `AgentHarness.run_task()` cannot parse the model's response, it makes **one** correction-prompt retry (a second call with an instruction like `"Your previous response was not valid JSON. Return only the JSON object."`). This one-shot correction attempt does **not** increment `Task.retry_count` — it is invisible to the orchestrator's retry accounting. If the correction-prompt retry also fails to parse, `AgentOutputParseError` propagates to `OrchestratorEngine`, which treats it identically to a `ModelGatewayError`: calls `RetryController.increment()`, writes the updated `Task` to DB, sleeps the backoff, and re-dispatches. This prevents parse failures from short-circuiting the normal retry/fallback path while keeping correction transparent.

#### F-3.4 Dry Run Mode
**Behaviour:** `prod-factory generate --project <name> --dry-run` validates the plan (dependency graph integrity, model availability check via a lightweight API ping) and prints what would execute — task names, assigned models, estimated token budgets — without making any generation calls.  
**Exit codes (m-2):**
- Exit `0` — plan is structurally valid (no cycles, all deps present). API ping failure is a **warning only**, not a blocking error in dry-run mode; a warning line is printed but exit code is still 0.
- Exit `1` — plan validation failed (cycle detected, missing dependency, or invalid `TaskSpec`). Never occurs in combination with exit 0.
- Exit `2` — usage error (project not in `AWAITING_APPROVAL` state, `--project` name not found).

**State transition:** Dry run does **not** change project state. After dry-run exits, the project remains in `AWAITING_APPROVAL`; a subsequent real `generate` call is valid.  
**Implementation notes:** The API ping is a minimal `GET /v1/models` call to Together AI to confirm the key is valid and the models are listed. Token budget estimates use the character-count approximation.

#### F-3.5 Pause & Resume
**Behaviour:** `prod-factory pause --project <name>` sets project state to `PAUSED`. Running tasks are allowed to complete (they are not killed mid-API-call); no new tasks are dispatched after the current wave finishes. `prod-factory resume --project <name>` restores the previous active state and restarts the generation loop.  
**Implementation notes:** Pause works across OS processes via SQLite as the IPC channel. When `prod-factory pause --project <name>` is invoked in a separate terminal, it writes `state = PAUSED` to the `projects` table. The running `generate` process polls for `state == PAUSED` between each task dispatch cycle (polling interval: 500 ms on the scheduler's idle loop iteration). On detecting `PAUSED`, the DAG scheduler stops accepting new tasks from the ready queue; in-flight tasks are allowed to complete normally. The `generate` process exits cleanly with code 0 after all in-flight tasks settle.

`prod-factory resume --project <name>` writes `state = GENERATING` to the DB. The user must then re-invoke `prod-factory generate --project <name>`, which executes the crash-recovery startup path (F-3.6) to re-queue any incomplete tasks and restart the scheduling loop. `resume` alone does not restart the process — it only unblocks the next `generate` invocation.

A pidfile is written to `~/.prod-factory/projects/<uuid>/generate.pid` at generate start and deleted at clean exit. A concurrent `generate` call on the same project detects the pidfile and exits with code 2: `Error: A generation run is already active for project "<name>". Use prod-factory status to monitor it.` On Linux/macOS the lock is double-checked via `fcntl.flock()`; on Windows via `msvcrt.locking()`. If the process owning the pidfile is no longer alive (stale lock), the lock is cleared automatically.

#### F-3.6 Crash Recovery & Resumption
**Behaviour:** If the `generate` process exits unexpectedly (SIGKILL, power loss, etc.), any task that was `IN_PROGRESS` at crash time is reset to `PENDING` on next startup. `prod-factory generate --project <name>` called again resumes from the last consistent state: completed tasks are skipped, failed tasks respect retry state, pending tasks re-enter the queue.  
**Implementation notes:** The orchestrator's startup routine runs a `SELECT * FROM tasks WHERE state = 'IN_PROGRESS' AND project_id = ?` and resets those to `PENDING`. This is idempotent — calling `generate` on a completed project is a no-op with a clear message.

---

### Domain 4 — Verification

#### F-4.1 Automatic Post-Generation Verification
**Behaviour:** Immediately after a task output is written to disk, verification runs automatically before the task is marked `COMPLETED`. For code tasks: syntax check → lint → (if tests were generated) test execution. For non-code tasks (documentation, specs): a Pydantic schema validation check only. Verification results are stored on the Task record and emitted as events.  
**Implementation notes:** Verification is non-blocking with respect to other tasks: it runs as an async subprocess, freeing the event loop to dispatch the next task. A task is only marked `COMPLETED` after verification passes — the dependency graph is not unblocked until then.

#### F-4.2 Automated Revision Agent
**Behaviour:** On verification failure, the orchestrator invokes the Revision agent (Gemma 4 31B as primary, Qwen3-Coder-480B as secondary). The Revision agent receives: the original task description, the failing artifact, the lint/test error output, and an instruction to produce a corrected version. The corrected artifact replaces the original and verification re-runs. This counts as one retry.  
**Implementation notes:** The Revision agent's prompt template explicitly includes the raw error output (truncated to 4000 chars if the test stderr is very long). The revision loop can run at most `task.max_revision_attempts` times (default: 2), after which the task is escalated to the human approval gate regardless of retry counter state.

#### F-4.3 Human Escalation on Verification Failure
**Behaviour:** When automated revision exhausts its attempts, the CLI interrupts the progress display and shows: the task name, the error summary, and three choices: `[R]etry with same model`, `[S]kip this task (mark as skipped, continue)`, `[A]bort project`. Choosing R resets the retry counter and re-dispatches. S marks the task `SKIPPED` and unblocks its dependents (they run with a `[WARNING: dependency skipped]` annotation in their context). A transitions project to `FAILED`.  
**Implementation notes (M-2 — transitive SKIPPED chain):** Skip introduces a known risk: downstream tasks may produce incorrect output because their dependency was not completed. The `SKIPPED` status is stored and surfaced in `status` output. For **transitive skip chains** (task C depends on B, B is SKIPPED, C also produces bad output and is SKIPPED), the `ContextAssembler` collects **all** `SKIPPED` ancestors — not just direct parents — and injects one consolidated warning into the downstream prompt: `[WARNING: X upstream tasks were skipped: <name1>, <name2>, ...]`. Task dispatch proceeds regardless of chain depth; the warning provides maximum context to the downstream agent about what prior work is missing. The final `assemble` command warns once at assembly time if **any** task in the graph is FAILED or SKIPPED, listing all such tasks and their positions in the dependency chain.

---

### Domain 5 — Assembly

#### F-5.1 Module Merge & Output Assembly (`assemble`)
**Behaviour:** `prod-factory assemble --project <name> [--output-dir <path>]` copies all verified task output files from the workspace into a structured final directory (default: `./<project-name>-output/`). Directory structure mirrors the module hierarchy defined in the ArchitecturePlan. Assembly proceeds when all tasks are **terminal** — state ∈ {`COMPLETED`, `SKIPPED`, `FAILED`}. FAILED tasks are treated identically to SKIPPED tasks: their output files are absent from the output directory. The `AssembleResult.has_skipped_dependencies` field is `True` if any task is `FAILED` or `SKIPPED`. The CLI prints a warning listing all FAILED/SKIPPED tasks and their position in the dependency chain. **v1.0 note:** Cross-module import references are NOT rewritten by the assembler; a `sys.path` setup section is included in the generated README. Import reconciliation (AST-level rewriting) is deferred to v1.1.  
**Implementation notes:** Assembly is deterministic and idempotent. Running it twice produces the same output directory. It does not modify the workspace — it only reads from it. The output directory is created fresh each time (existing contents overwritten, not merged).

#### F-5.2 Auto-Generated README
**Behaviour:** The Assembler invokes the `assembly_readme` task type (routed to GLM-5.1): it receives the project brief, the ArchitecturePlan summary, and the list of all generated modules with their descriptions. It produces a structured `README.md` covering: project overview, tech stack, directory structure, setup instructions, and API/usage summary.  
**Implementation notes:** The README generation is the final task in the assembly phase. If it fails (model error), assembly completes without a README and the user is warned — it is not a blocking failure. The README is written to the output directory root, not the workspace.

#### F-5.3 Audit Event Manifest
**Behaviour:** Assembly produces `audit_manifest.json` in the output directory: a structured record of every task (ID, name, type, model used, retry count, verification status, output file paths, timestamps). This gives the project's consumer a full provenance record for the generated code.  
**Implementation notes:** The manifest is generated from the DB state at assembly time — it reflects the final settled state of all tasks. It is Pydantic-serialised, so it is always valid JSON matching the documented schema.

---

### Domain 6 — Project Management & CLI Operations

#### F-6.1 Project List (`list`)
**Behaviour:** `prod-factory list [--json]` prints a table of all projects: name, UUID (first 8 chars), state, created date, task counts (total / completed / failed). `--json` emits a JSON array.

#### F-6.2 Project Status (`status`)
**Behaviour:** `prod-factory status --project <name> [--json]` prints a detailed view: project metadata, state machine position, and a per-task breakdown table (task name, type, state, model, retry count, duration). `--json` emits the full structured record.

#### F-6.3 Log Viewing (`logs`)
**Behaviour:** `prod-factory logs --project <name> [--task <id>] [--tail] [--level debug|info|warn|error]` streams or displays the project's `run.log`. `--task` filters to a single task's events. `--tail` follows the file live (like `tail -f`) during active generation. `--level debug` includes AI prompt/response archive from `ai_trace.log`.

#### F-6.4 Manual Task Retry (`retry`)
**Behaviour:** `prod-factory retry --project <name> --task <id>` resets a specific `FAILED` task back to `PENDING` and (if the project is in `GENERATING` state) immediately re-dispatches it. If the project is not actively generating, `retry` resets the task and requires the user to call `generate` again to resume.

#### F-6.5 Project Cancellation (`cancel`)
**Behaviour:** `prod-factory cancel --project <name>` transitions the project to `FAILED` (terminal state). Running tasks are allowed to finish (not killed). Workspace files are preserved. The project is not deleted from the DB — it remains inspectable via `status` and `logs`. A `--purge` flag additionally deletes the workspace directory.

#### F-6.6 Config Management (`config`)
**Behaviour:** `prod-factory config get <key>`, `config set <key> <value>`, `config list` — reads and writes the global `config.toml`. Secret fields (`*_api_key`) are displayed as `[REDACTED]` in `get` and `list` output. `config set together_api_key <value>` stores the key in the TOML file (mode 0600 on Linux/macOS).  
**First-run creation (m-7):** `config.toml` is created automatically by the **first** `prod-factory config set <key> <value>` call **or** by `prod-factory init` (whichever runs first). If the file does not exist at any command's startup, `AppSettings` loads coded defaults only and does not raise an error — this is correct pydantic-settings behaviour. `ConfigManager.write_key()` creates the parent directory (`~/.prod-factory/`) with mode `0700` and the file itself with mode `0600` on Linux/macOS if they do not already exist. On Windows, directory and file creation use the OS default ACLs (no `chmod` equivalent). These creation side-effects are tested in Sprint 1 acceptance criteria (`config set together_api_key <key>` creates the file with mode 0600 on Linux/macOS).

---

### Domain 7 — Scripting, Automation & Non-Interactive Mode

#### F-7.1 JSON Output Mode (`--json`)
**Behaviour:** `--json` is a **per-command flag** (not a global root flag) available on every command that produces structured output: `list`, `status`, `logs`, `plan`, and `generate` (final summary). When set, the command emits a single newline-delimited JSON object (or array) to stdout, suppressing all Rich formatting, colour, progress bars, and interactive prompts. Stderr still receives human-readable error messages. Exit codes are unchanged.
**Implementation notes:** JSON output is produced by calling `.model_dump_json()` on the relevant Pydantic models. No ad-hoc dict construction — the JSON schema of the output is always the same as the internal domain model. This makes the CLI directly scriptable with `jq` and pipeable into other tools. `--json` is implemented as a Typer `Option` on each individual command function, not as a callback on the root `app` object, to avoid affecting commands that have no structured output (e.g. `config set`, `--install-completion`).

#### F-7.2 Non-Interactive / CI Mode (`--yes` / `--auto-approve`)
**Behaviour:** `--yes` (global flag, alias `-y`) answers `yes` to all interactive confirmation prompts. `--auto-approve` on `plan` specifically skips the plan approval gate. When combined with `--json`, the tool becomes fully non-interactive and suitable for embedding in shell scripts or CI pipelines.
**Implementation notes:** TTY detection at startup: if `sys.stdin.isatty()` returns `False` and neither `--yes` nor `--auto-approve` is set, any command that would require interactive input exits with code 2 and an explicit message: `Error: interactive prompt required but stdin is not a TTY. Use --yes to proceed non-interactively.`

#### F-7.3 Quiet Mode (`--quiet`)
**Behaviour:** `--quiet` (global flag, alias `-q`) suppresses all informational output. Only warnings and errors are printed. Progress bars and status tables are hidden. Useful when the CLI is run as part of a larger script where stdout is consumed programmatically.
**Implementation notes:** `--quiet` sets the global log level to `WARNING`. It is mutually exclusive with `--verbose`; if both are passed, the CLI exits with a usage error (exit code 2).

#### F-7.4 Verbose / Debug Mode (`--verbose`)
**Behaviour:** `--verbose` (global flag, alias `-v`) enables `DEBUG`-level output: all internal state transitions, every prompt sent to AI models, every raw model response, every DB write, and every file operation. Output is substantial — recommended to redirect to a file: `prod-factory generate --project MyApp --verbose 2>debug.log`.
**Implementation notes:** In verbose mode, the AI trace log (`ai_trace.log`) is also streamed to stderr in real time, not just written to file. This allows live inspection during long generation runs.

#### F-7.5 Exit Codes & Scripting Contract
**Behaviour:** The CLI guarantees the following exit code contract:
- `0` — command completed successfully
- `1` — command failed due to a runtime error (API failure, task failure, DB error)
- `2` — command failed due to invalid usage (bad flags, missing required arguments, state conflict)
- `3` — command was cancelled by the user (interactive `[A]bort` or Ctrl+C)

**Implementation notes:** All Typer command callbacks are wrapped in a top-level exception handler that maps exception types to exit codes. `typer.Exit(code=N)` is raised explicitly rather than relying on Python's default exit behaviour. This ensures consistent exit code semantics across all three platforms (Linux, macOS, Windows).

#### F-7.6 Shell Completion
**Behaviour:** `prod-factory --install-completion` installs tab-completion for the current shell (bash, zsh, fish, PowerShell). Completion covers all subcommands, flags, and (for `--project`) the list of existing project names pulled from the DB.
**Implementation notes:** Typer's built-in Click completion mechanism handles static completion (subcommands, flags). Dynamic completion for `--project` values uses a Click callback that queries the SQLite DB synchronously (this is the one acceptable sync DB call — it runs in a completion context, not in the async orchestration loop).

---

### Data Model

Four SQLAlchemy ORM entities persist to SQLite (`state.db`). One non-ORM structure (`EventRecord`) is written as append-only JSONL. All enums are Python `enum.Enum` subclasses mapped to `VARCHAR` columns.

---

#### Enumerations

```python
class ProjectState(str, Enum):
    CREATED            = "CREATED"           # after init
    PLANNING           = "PLANNING"           # plan command running
    AWAITING_APPROVAL  = "AWAITING_APPROVAL"  # plan ready, gate open
    GENERATING         = "GENERATING"         # generate running
    PAUSED             = "PAUSED"             # user paused
    ASSEMBLING         = "ASSEMBLING"         # assemble running
    COMPLETED          = "COMPLETED"          # terminal: success
    FAILED             = "FAILED"             # terminal: error or cancel

class TaskState(str, Enum):
    PENDING     = "PENDING"      # waiting for dependencies
    IN_PROGRESS = "IN_PROGRESS"  # API call in flight
    COMPLETED   = "COMPLETED"    # verified and done
    FAILED      = "FAILED"       # all retries exhausted
    SKIPPED     = "SKIPPED"      # user chose to skip

class TaskType(str, Enum):
    PLANNING               = "planning"
    REQUIREMENTS_ANALYSIS  = "requirements_analysis"
    SYSTEM_ARCHITECTURE    = "system_architecture"
    UI_DESIGN              = "ui_design"
    FRONTEND_CODEGEN       = "frontend_codegen"
    BACKEND_CODEGEN        = "backend_codegen"
    API_IMPL               = "api_impl"
    BUSINESS_LOGIC         = "business_logic"
    SCHEMA_DESIGN          = "schema_design"
    TEST_GENERATION        = "test_generation"
    SECURITY_REVIEW        = "security_review"
    DEVOPS_SCRIPTS         = "devops_scripts"
    DOCUMENTATION          = "documentation"
    VERIFICATION_REVISION  = "verification_revision"
    ASSEMBLY_README        = "assembly_readme"

class AgentRole(str, Enum):
    PLANNER            = "PLANNER"
    FRONTEND_DEV       = "FRONTEND_DEV"
    BACKEND_DEV        = "BACKEND_DEV"
    TESTER             = "TESTER"
    SECURITY_REVIEWER  = "SECURITY_REVIEWER"
    DEVOPS_ENGINEER    = "DEVOPS_ENGINEER"
    TECHNICAL_WRITER   = "TECHNICAL_WRITER"
    REVISION_AGENT     = "REVISION_AGENT"
    ASSEMBLER          = "ASSEMBLER"

class VerificationStatus(str, Enum):
    PENDING = "PENDING"
    PASS    = "PASS"
    FAIL    = "FAIL"
    SKIPPED = "SKIPPED"

class ModelTier(str, Enum):
    PRIMARY   = "PRIMARY"
    SECONDARY = "SECONDARY"
    TERTIARY  = "TERTIARY"

class EventType(str, Enum):
    PROJECT_CREATED       = "PROJECT_CREATED"
    PROJECT_STATE_CHANGED = "PROJECT_STATE_CHANGED"
    PLAN_GENERATED        = "PLAN_GENERATED"
    USER_APPROVED         = "USER_APPROVED"
    USER_REJECTED         = "USER_REJECTED"
    TASK_STARTED          = "TASK_STARTED"
    TASK_COMPLETED        = "TASK_COMPLETED"
    TASK_FAILED           = "TASK_FAILED"
    TASK_RETRY            = "TASK_RETRY"
    TASK_SKIPPED          = "TASK_SKIPPED"
    MODEL_FALLBACK        = "MODEL_FALLBACK"
    VERIFICATION_PASSED   = "VERIFICATION_PASSED"
    VERIFICATION_FAILED   = "VERIFICATION_FAILED"
    REVISION_STARTED      = "REVISION_STARTED"
    REVISION_COMPLETED    = "REVISION_COMPLETED"
    ASSEMBLY_STARTED      = "ASSEMBLY_STARTED"
    ASSEMBLY_COMPLETED    = "ASSEMBLY_COMPLETED"
    AI_PROMPT             = "AI_PROMPT"    # DEBUG level only
    AI_RESPONSE           = "AI_RESPONSE"  # DEBUG level only

class LogLevel(str, Enum):
    """Log severity level for EventRecord.level field."""
    DEBUG   = "DEBUG"
    INFO    = "INFO"
    WARNING = "WARNING"
    ERROR   = "ERROR"
```

---

#### Canonical `TaskType → AgentRole` Mapping (C-2)

This mapping is the **sole authority** for which `AgentRole` a task carries. It is defined as a module-level constant in `prod_factory/domain/task.py`. After the Planner agent returns a plan, `OrchestratorEngine` overwrites each `TaskSpec.agent_role` using this table before persisting tasks — the model's own `agent_role` assignment is treated as advisory only and never trusted.

```python
from typing import Final

TASK_TYPE_TO_AGENT_ROLE: Final[dict[TaskType, AgentRole]] = {
    TaskType.PLANNING:               AgentRole.PLANNER,
    TaskType.REQUIREMENTS_ANALYSIS:  AgentRole.PLANNER,
    TaskType.SYSTEM_ARCHITECTURE:    AgentRole.PLANNER,
    TaskType.UI_DESIGN:              AgentRole.FRONTEND_DEV,
    TaskType.FRONTEND_CODEGEN:       AgentRole.FRONTEND_DEV,
    TaskType.BACKEND_CODEGEN:        AgentRole.BACKEND_DEV,
    TaskType.API_IMPL:               AgentRole.BACKEND_DEV,
    TaskType.BUSINESS_LOGIC:         AgentRole.BACKEND_DEV,
    TaskType.SCHEMA_DESIGN:          AgentRole.BACKEND_DEV,
    TaskType.TEST_GENERATION:        AgentRole.TESTER,
    TaskType.SECURITY_REVIEW:        AgentRole.SECURITY_REVIEWER,
    TaskType.DEVOPS_SCRIPTS:         AgentRole.DEVOPS_ENGINEER,
    TaskType.DOCUMENTATION:          AgentRole.TECHNICAL_WRITER,
    TaskType.VERIFICATION_REVISION:  AgentRole.REVISION_AGENT,
    TaskType.ASSEMBLY_README:        AgentRole.ASSEMBLER,
}
```

`TaskSpec.agent_role` is declared `Optional[AgentRole] = None` in the Pydantic model (a hint from the model, not an authority). `OrchestratorEngine.import_plan()` and `run_plan()` both call `task.agent_role = TASK_TYPE_TO_AGENT_ROLE[task.type]` before writing tasks to the DB. If a `TaskType` value has no entry in this table (e.g. a new enum member added without updating the map), `OrchestratorEngine` raises `PlanValidationError` at plan-import time with message: `Unknown TaskType "<value>" has no AgentRole mapping. Update TASK_TYPE_TO_AGENT_ROLE.`

---

#### Entity Schemas

**`projects` table**

```
Field                  Type              Constraints
---------------------- ----------------- ----------------------------------------
id                     UUID              PK, default uuid4()
name                   VARCHAR(64)       NOT NULL, UNIQUE
brief_text             TEXT              NOT NULL
brief_file_path        VARCHAR(512)      NULLABLE
language               VARCHAR(32)       NULLABLE  (e.g. "python", "typescript")
framework              VARCHAR(64)       NULLABLE  (e.g. "fastapi", "nextjs")
brief_quality_flags    JSON              NOT NULL, default {}
architecture_plan      JSON              NULLABLE  (null until plan generated)
state                  VARCHAR(32)       NOT NULL, FK to ProjectState enum
workspace_path         VARCHAR(512)      NOT NULL  (~/.prod-factory/projects/<id>/)
output_location        VARCHAR(512)      NULLABLE  (set after assemble)
created_at             DATETIME          NOT NULL, default utcnow()
updated_at             DATETIME          NOT NULL, onupdate utcnow()
```

**`tasks` table**

```
Field                  Type              Constraints
---------------------- ----------------- ----------------------------------------
id                     UUID              PK, default uuid4()
project_id             UUID              NOT NULL, FK → projects.id, CASCADE DELETE
name                   VARCHAR(256)      NOT NULL
description            TEXT              NOT NULL
type                   VARCHAR(64)       NOT NULL, FK to TaskType enum
agent_role             VARCHAR(64)       NOT NULL, FK to AgentRole enum
assigned_model         VARCHAR(128)      NOT NULL  (primary model slug)
current_model_tier     VARCHAR(16)       NOT NULL, default PRIMARY
state                  VARCHAR(16)       NOT NULL, default PENDING
retry_count            INTEGER           NOT NULL, default 0
revision_count         INTEGER           NOT NULL, default 0
max_retries            INTEGER           NOT NULL, default 9
max_revisions          INTEGER           NOT NULL, default 2
output_path            VARCHAR(512)      NULLABLE  (relative to workspace_path)
output_content         TEXT              NULLABLE  (cached for context injection)
verification_status    VARCHAR(16)       NOT NULL, default PENDING
verification_errors    JSON              NULLABLE
error_message          TEXT              NULLABLE
started_at             DATETIME          NULLABLE
completed_at           DATETIME          NULLABLE
created_at             DATETIME          NOT NULL, default utcnow()
```

**`task_dependencies` table** *(join table — no ORM model class, mapped via SQLAlchemy `Table`)*

```
Field                  Type              Constraints
---------------------- ----------------- ----------------------------------------
task_id                UUID              PK (composite), FK → tasks.id CASCADE
depends_on_task_id     UUID              PK (composite), FK → tasks.id CASCADE
```

**`model_registry` table** *(seeded at startup from config, not user-managed)*

```
Field                  Type              Constraints
---------------------- ----------------- ----------------------------------------
model_id               VARCHAR(128)      PK  (Together AI slug, e.g. "glm-5.1")
display_name           VARCHAR(128)      NOT NULL
provider               VARCHAR(64)       NOT NULL  (e.g. "Zhipu AI")
context_window_tokens  INTEGER           NOT NULL
input_cost_per_1k      DECIMAL(10,4)     NOT NULL
output_cost_per_1k     DECIMAL(10,4)     NOT NULL
supported_task_types   JSON              NOT NULL  (list of TaskType values)
is_active              BOOLEAN           NOT NULL, default True
```

**`EventRecord`** *(JSONL only — not persisted to SQLite)*

```
Field        Type        Notes
------------ ----------- --------------------------------------------------
id           UUID        Unique per event, uuid4()
timestamp    ISO8601     UTC, microsecond precision
project_id   UUID        Always present
task_id      UUID|null   Present for task-scoped events
event_type   EventType   One of the EventType enum values
level        LogLevel    INFO / WARNING / ERROR / DEBUG
message      str         Human-readable summary
payload      dict        Structured context (model used, error text, etc.)
```

---

#### Entity Relationship Diagram

```mermaid
erDiagram
    PROJECT {
        uuid        id             PK
        varchar     name           UK
        text        brief_text
        varchar     brief_file_path
        varchar     language
        varchar     framework
        json        brief_quality_flags
        json        architecture_plan
        varchar     state
        varchar     workspace_path
        varchar     output_location
        datetime    created_at
        datetime    updated_at
    }

    TASK {
        uuid        id                  PK
        uuid        project_id          FK
        varchar     name
        text        description
        varchar     type
        varchar     agent_role
        varchar     assigned_model      FK
        varchar     current_model_tier
        varchar     state
        int         retry_count
        int         revision_count
        int         max_retries
        int         max_revisions
        varchar     output_path
        text        output_content
        varchar     verification_status
        json        verification_errors
        text        error_message
        datetime    started_at
        datetime    completed_at
        datetime    created_at
    }

    TASK_DEPENDENCY {
        uuid    task_id             PK
        uuid    depends_on_task_id  PK
    }

    MODEL_REGISTRY {
        varchar     model_id               PK
        varchar     display_name
        varchar     provider
        int         context_window_tokens
        decimal     input_cost_per_1k
        decimal     output_cost_per_1k
        json        supported_task_types
        boolean     is_active
    }

    PROJECT      ||--o{  TASK             : "contains (1 project → many tasks)"
    TASK         }o--o{  TASK_DEPENDENCY  : "is depended upon"
    TASK_DEPENDENCY }o--|{  TASK          : "depends on"
    TASK         }o--||  MODEL_REGISTRY   : "assigned_model → model_id"
```

---

#### State Machine Transitions

**Project State Machine**

```mermaid
stateDiagram-v2
    [*]                --> CREATED            : prod-factory init
    CREATED            --> PLANNING           : prod-factory plan
    PLANNING           --> AWAITING_APPROVAL  : GLM-5.1 returns valid plan
    PLANNING           --> FAILED             : plan generation fails after retries
    AWAITING_APPROVAL  --> GENERATING         : user approves (y / --auto-approve)
    AWAITING_APPROVAL  --> CREATED            : user rejects (N)
    AWAITING_APPROVAL  --> AWAITING_APPROVAL  : user imports edited plan
    GENERATING         --> PAUSED             : prod-factory pause
    GENERATING         --> ASSEMBLING         : all tasks terminal (COMPLETED | SKIPPED | FAILED)
    GENERATING         --> FAILED             : user aborts / unrecoverable error
    PAUSED             --> GENERATING         : prod-factory resume
    PAUSED             --> FAILED             : prod-factory cancel
    ASSEMBLING         --> COMPLETED          : assembly succeeds
    ASSEMBLING         --> FAILED             : assembly error (non-README)
    COMPLETED          --> [*]
    FAILED             --> [*]
    FAILED             --> PLANNING           : prod-factory plan --update (reset)
```

**Task State Machine**

```mermaid
stateDiagram-v2
    [*]          --> PENDING      : task record created
    PENDING      --> IN_PROGRESS  : dependencies met + semaphore acquired
    IN_PROGRESS  --> COMPLETED    : AI call + verification pass
    IN_PROGRESS  --> PENDING      : retry (retry_count < max_retries)
    IN_PROGRESS  --> FAILED       : all retries exhausted
    IN_PROGRESS  --> PENDING      : crash recovery (reset from IN_PROGRESS)
    FAILED       --> PENDING      : user manual retry (prod-factory retry)
    FAILED       --> SKIPPED      : user chooses [S]kip at escalation gate
    SKIPPED      --> [*]
    COMPLETED    --> [*]
    FAILED       --> [*]          : project cancelled (FAILED terminal)
```

---

#### Key Invariants Enforced in Code

1. **No circular dependencies.** The DAG scheduler runs Kahn's topological sort at plan-load time. If a cycle is detected, the plan is rejected before any task is dispatched.
2. **Dependency gating.** A task transitions `PENDING → IN_PROGRESS` only when all `depends_on_task_id` entries resolve to `state = COMPLETED`. `SKIPPED` dependencies are allowed through with a context warning injected into the downstream prompt.
3. **Atomic state writes.** All `Task.state` and `Project.state` updates are committed inside a single SQLAlchemy `async with session.begin()` block. Partial updates cannot be observed by concurrent reads.
4. **Output content write rules (C-5).** `Task.output_content` starts as `NULL`. On the first generation attempt, it is set to the initial model output. On a **successful** revision (revised artifact passes verification), `output_content` is **overwritten** with the revised content. On a **failed** revision attempt, `output_content` is **not changed** — the prior content is preserved for display at the human escalation gate. Transition: `NULL → initial_output` (first attempt); `initial_output → revised_output` (only after revision verification passes). Revision draft content (before verification) is never written to `output_content` — it is held in memory only. Full revision history (content hash of each draft) is recorded in the JSONL event log via `REVISION_STARTED` events with `payload.draft_content_sha256`, providing a complete audit trail without polluting the `tasks` table.
5. **Workspace isolation.** Each project's `workspace_path` is a UUID-namespaced directory. No two projects share a file path. The filesystem structure under `workspace_path/` mirrors the task ID hierarchy: `workspace_path/tasks/<task_id>/<output_filename>`.

---

## API & Integrations

> This section defines the complete interface contract for the `prod_factory` Python package. It covers: (1) the internal module API — every service class, every public method, every Pydantic request/response type; (2) the Together AI HTTP integration contract; (3) all third-party tool integrations (Ruff, ESLint, Docker); and (4) the complete error state catalog. A developer could implement a full client or stub of any module from this section alone.

---

### Internal Module API — Package Structure

```
prod_factory/
├── cli/                  # Typer app, all command handlers
│   ├── app.py            # root Typer app, global flags, callback
│   ├── commands/
│   │   ├── init.py
│   │   ├── plan.py
│   │   ├── generate.py
│   │   ├── assemble.py
│   │   ├── status.py
│   │   ├── logs.py
│   │   ├── retry.py
│   │   ├── pause_resume.py
│   │   ├── cancel.py
│   │   └── config.py
│   └── output.py         # Rich table/JSON renderer, progress display
│
├── orchestrator/         # Core pipeline logic
│   ├── engine.py         # OrchestratorEngine class
│   ├── dag.py            # DAGScheduler class
│   ├── state_machine.py  # ProjectStateMachine class
│   └── retry.py          # RetryController class
│
├── agents/               # Agent Harness
│   ├── harness.py        # AgentHarness class
│   ├── prompts/          # Prompt template files (.jinja2)
│   │   ├── planner.j2
│   │   ├── frontend_dev.j2
│   │   ├── backend_dev.j2
│   │   ├── tester.j2
│   │   ├── security_reviewer.j2
│   │   ├── devops_engineer.j2
│   │   ├── technical_writer.j2
│   │   ├── revision.j2
│   │   └── assembler.j2
│   └── context.py        # ContextAssembler class
│
├── gateway/              # Model Gateway
│   ├── gateway.py        # ModelGateway class
│   ├── router.py         # TaskModelRouter class
│   ├── rate_limiter.py   # RateLimiter class (aiolimiter)
│   └── models.py         # ModelRegistry loader
│
├── verification/         # Verification Subsystem
│   ├── runner.py         # VerificationDispatcher class (concrete dispatcher)
│   ├── python_verifier.py
│   ├── js_verifier.py
│   └── sandbox.py        # SandboxExecutor class
│
├── persistence/          # Persistence Layer
│   ├── database.py       # async engine, session factory
│   ├── repositories/
│   │   ├── project_repo.py
│   │   └── task_repo.py
│   ├── models/           # SQLAlchemy ORM models
│   │   ├── project.py
│   │   ├── task.py
│   │   └── model_registry.py
│   └── event_log.py      # EventLogger class (JSONL writer)
│
├── config/               # Configuration & Secrets
│   ├── settings.py       # AppSettings (pydantic-settings)
│   └── manager.py        # ConfigManager (TOML read/write)
│
├── domain/               # Pydantic domain models (shared across layers)
│   ├── project.py
│   ├── task.py
│   ├── plan.py
│   ├── messages.py       # Message, ModelRequest, ModelResponse
│   └── events.py         # EventRecord
│
└── exceptions.py         # All custom exception classes
```

---

### `AppSettings` — Complete Field Specification

All fields defined as a `pydantic-settings` `BaseSettings` subclass in `config/settings.py`. Priority order: environment variable → `.env` file → `config.toml` → coded default.

```
Field                        Type          Default                  Env override
---------------------------- ------------- ------------------------ ----------------------------------------
together_api_key             SecretStr     (required; no default)   TOGETHER_API_KEY
workspace_dir                Path          ~/.prod-factory          PROD_FACTORY_WORKSPACE_DIR
max_concurrency              int           min(os.cpu_count(), 8)   PROD_FACTORY_MAX_CONCURRENCY
request_timeout_seconds      float         120.0                    PROD_FACTORY_TIMEOUT
log_level                    str           "INFO"                   PROD_FACTORY_LOG_LEVEL
docker_available             bool          (auto-detected; not       (not user-configurable)
                                           settable via env/config)
rate_limits                  dict[str,int] (see Per-Model Rate       config.toml [rate_limits] section
                                           Limit table below)        (RPM only; TPM enforced server-side)
```

**`rate_limits` TOML format (m-5):** Keys are Together AI model slugs; values are requests-per-minute integers. TPM limits are NOT stored here — they are enforced by Together AI's own rate limiter server-side. `AppSettings.rate_limits: dict[str, int]` stores RPM only.

```toml
[rate_limits]
# Keys are Together AI model slugs. Values are requests-per-minute (RPM).
# TPM limits are enforced server-side by Together AI, not by this application.
"glm-5.1"          = 60
"Qwen3-Coder-480B" = 40
"MiniMax-M2.7"     = 60
"gemma-4-31b"      = 60
"deepseek-v4-pro"  = 30
"Qwen3.6-Plus"     = 30
"kimi-k2-6"        = 30
```

If a model slug is absent from `[rate_limits]`, `RateLimiter` falls back to a conservative default of `30 RPM`. The TOML section is optional — omitting it entirely uses all defaults.

All fields are validated at startup. Missing `together_api_key` raises `MissingAPIKeyError` immediately before any command executes. `docker_available` is set once by `SandboxExecutor` during startup detection and stored on the live `AppSettings` instance — it is not read from config.

---

### Service Interface: `OrchestratorEngine`

The central coordinator. CLI commands call into this class. It owns no I/O directly — all I/O is delegated to injected service instances.

```python
class OrchestratorEngine:
    def __init__(
        self,
        project_repo: ProjectRepository,
        task_repo: TaskRepository,
        agent_harness: AgentHarness,
        gateway: ModelGateway,
        verifier: VerificationDispatcher,
        event_log: EventLogger,
        settings: AppSettings,
    ) -> None: ...

    # ── Project lifecycle ──────────────────────────────────────────────────

    async def init_project(
        self,
        name: str,
        brief: str,
        language: str | None,
        framework: str | None,
        workspace_path: Path | None = None,  # C-3: None → defaults to settings.workspace_dir/projects/<uuid>
    ) -> ProjectSummary:
        """
        Create project record + workspace directory. Returns summary with UUID.
        If workspace_path is None, defaults to settings.workspace_dir / "projects" / <uuid>.
        workspace_path is stored verbatim in projects.workspace_path and respected by all
        subsequent commands (generate, assemble, logs) without re-specification.
        """

    async def run_plan(
        self, project_name: str, auto_approve: bool = False
    ) -> PlanResult:
        """
        Invoke Planner agent (GLM-5.1), present plan, await approval.
        After plan import: overwrites each task's agent_role from TASK_TYPE_TO_AGENT_ROLE.
        Returns PlanResult.
        """

    async def import_plan(
        self, project_name: str, plan_json_path: Path
    ) -> PlanResult:
        """
        Load a user-edited plan JSON, validate against ArchitecturePlan schema,
        overwrite agent_role from TASK_TYPE_TO_AGENT_ROLE, store tasks. Returns PlanResult.
        """

    async def run_generate(
        self, project_name: str, concurrency_limit: int, dry_run: bool = False
    ) -> GenerateResult:
        """
        Execute approved plan. Runs pre-generation disk space check (non-blocking warning).
        Delegates dispatch loop to DAGScheduler.run(), passing project_repo and project_id
        for DB-state pause polling. Blocks until all tasks terminal or project PAUSED.
        """

    async def run_assemble(
        self,
        project_name: str,
        output_dir: Path | None,
        workspace_path_override: Path | None = None,  # C-3 / m-8: override stored workspace path
    ) -> AssembleResult:
        """
        Merge workspace artifacts into output directory.
        Uses project.workspace_path by default; workspace_path_override replaces it if given.
        """

    # ── Management operations ──────────────────────────────────────────────

    async def pause_project(self, project_name: str) -> None:
        """Set state PAUSED; in-flight tasks complete, no new dispatch."""

    async def resume_project(self, project_name: str) -> None:
        """
        Write state = GENERATING to DB (from PAUSED only; raises InvalidProjectStateError
        for any other state). Does NOT restart the dispatch loop — the user must re-invoke
        `prod-factory generate --project <name>` to resume task scheduling.
        This method only changes DB state; it performs no async task scheduling.
        """

    async def cancel_project(self, project_name: str, purge: bool) -> None:
        """Set state FAILED (terminal). Optionally delete workspace."""

    async def retry_task(self, project_name: str, task_id: UUID) -> TaskSummary:
        """Reset FAILED task to PENDING. Re-dispatch if project is GENERATING."""

    async def get_project_status(self, project_name: str) -> ProjectStatus:
        """Return full project + all task states."""

    async def list_projects(self) -> list[ProjectSummary]:
        """Return all projects (any state)."""
```

---

### Service Interface: `DAGScheduler`

Owns the execution graph and the dispatch loop. Called exclusively by `OrchestratorEngine`.

```python
class DAGScheduler:
    async def load(self, tasks: list[Task]) -> None:
        """Run Kahn's topological sort. Raises CyclicDependencyError if cycle found."""

    async def run(
        self,
        dispatch_fn: Callable[[Task], Awaitable[TaskResult]],
        semaphore: asyncio.Semaphore,
        project_repo: "ProjectRepository",   # C-1: DB-polling pause; forward-ref avoids circular import
        project_id: UUID,
        poll_interval_seconds: float = 0.5,
    ) -> DAGResult:
        """
        Main dispatch loop (C-1 — DB-state polling pause, not asyncio.Event):
        - Maintains ready_queue: tasks with all deps COMPLETED or SKIPPED.
        - Acquires semaphore before each dispatch; releases on task completion/failure/skip.
        - After each dispatch wave, polls project_repo.get_state(project_id) every
          poll_interval_seconds. If state == PAUSED, stops accepting new tasks from
          the ready queue; waits for all in-flight tasks to settle via asyncio.gather().
        - Does NOT self-resume from PAUSED: when state returns to GENERATING (written by
          resume_project()), the next generate invocation starts a fresh DAGScheduler.run().
        - Returns DAGResult when is_done() is True (no PENDING or IN_PROGRESS tasks remain).
        asyncio.Event is intentionally absent: pause must work across OS process boundaries
        (a separate terminal invoking `prod-factory pause`), which requires DB as the IPC
        channel, not an in-process event.
        """

    def get_ready_tasks(self) -> list[Task]:
        """Return tasks whose dependency set ⊆ COMPLETED task IDs."""

    def mark_completed(self, task_id: UUID) -> None: ...
    def mark_failed(self, task_id: UUID) -> None: ...
    def mark_skipped(self, task_id: UUID) -> None: ...
    def is_done(self) -> bool:
        """True when no tasks remain in PENDING or IN_PROGRESS."""
```

---

### Service Interface: `AgentHarness`

Assembles prompts and parses structured model responses.

```python
class AgentHarness:
    async def run_task(
        self,
        task: Task,
        project: Project,
        dependency_outputs: list[TaskOutput],
        gateway: ModelGateway,
    ) -> TaskOutput:
        """
        1. Resolve prompt template for task.agent_role.
        2. Call ContextAssembler.build() to inject brief + plan + dep outputs.
        3. Call gateway.complete(task.type, messages).
        4. Parse and validate response with OutputParser.
        5. Return TaskOutput (content + output_path).
        Raises: AgentOutputParseError, ModelGatewayError
        """

    async def run_revision(
        self,
        task: Task,
        failing_artifact: str,
        verification_errors: list[VerificationError],
        gateway: ModelGateway,
    ) -> TaskOutput:
        """
        Invoke REVISION_AGENT prompt. Injects original description + artifact +
        error output. Returns corrected TaskOutput.
        """
```

---

### Service Interface: `ContextAssembler`

Token-budget-aware prompt context builder.

```python
class ContextAssembler:
    def build(
        self,
        task: Task,
        project: Project,
        dependency_outputs: list[TaskOutput],
        model_context_window: int,
    ) -> list[Message]:
        """
        Returns [system_message, user_message] list.
        - system_message: agent role definition from .j2 template.
        - user_message: brief + task description + truncated dep outputs.
        Character budget: (model_context_window_tokens - 4096) x 4 chars total.
        Truncation: first 8,000 + last 2,000 chars per dep, with [... N chars truncated ...].
        When even 10,000 chars/dep exceeds budget, divide equally across all deps.
        """
```

---

### Service Interface: `RetryController` (M-3)

Owns all retry/fallback counter logic on behalf of `OrchestratorEngine`. `ModelGateway` is stateless with respect to retries — it raises immediately on any failure and never calls `sleep`. `RetryController` is the single authority for determining whether a task should be re-dispatched, which model tier to use, and how long to wait.

```python
class RetryController:
    def __init__(self, router: TaskModelRouter) -> None: ...

    def should_retry(self, task: Task) -> bool:
        """True if task.retry_count < task.max_retries (ceiling: 9)."""

    def current_model_slug(self, task: Task) -> str:
        """
        Derive the correct model slug from task.retry_count:
          retry_count 0–2  → primary slug   (tier 1)
          retry_count 3–5  → secondary slug (tier 2)
          retry_count 6–8  → tertiary slug  (tier 3)
        Uses TaskModelRouter.resolve(task.type, tier) internally.
        """

    async def backoff(self, task: Task) -> None:
        """
        Sleep for 2^(attempt_within_tier) seconds:
          attempt 0 within tier → 2s
          attempt 1 within tier → 4s
          attempt 2 within tier → 8s
        attempt_within_tier = task.retry_count % 3
        """

    def increment(self, task: Task) -> Task:
        """
        Return a new Task with retry_count += 1 and current_model_tier updated
        to match the new tier (PRIMARY / SECONDARY / TERTIARY).
        Does not write to DB — OrchestratorEngine calls task_repo.update_state() separately.
        """
```

**Ownership contract:** `OrchestratorEngine.run_generate()` catches `ModelGatewayError` (and `AgentOutputParseError` that survived its one-shot correction), calls `RetryController.should_retry(task)`, `RetryController.increment(task)`, persists the updated task, then calls `RetryController.backoff(task)` before re-dispatching. `ModelGateway.complete()` is a pure HTTP+Pydantic function — it raises on failure and returns on success. It never sleeps, never counts, never writes to DB.

---

### Service Interface: `ModelGateway`

Single entry point for all AI calls.

```python
class ModelGateway:
    async def complete(
        self,
        task_type: TaskType,
        messages: list[Message],
        *,
        timeout_seconds: float = 120.0,
        temperature: float | None = None,  # None = use model default
        max_tokens: int | None = None,
    ) -> ModelResponse:
        """
        Route task_type → model slug via TaskModelRouter.
        Apply rate limiting via RateLimiter (one acquire() per call).
        POST to Together AI /v1/chat/completions.
        On ANY failure (429, 503, timeout, empty content, Pydantic validation error):
          raise the appropriate ModelGatewayError subclass immediately.
          DO NOT retry internally. DO NOT sleep. Retry logic lives in RetryController.
        On success: validate response with Pydantic and return ModelResponse.
        """

    async def ping(self) -> bool:
        """GET /v1/models — returns True if API key valid and reachable."""
```

---

### Service Interface: `VerificationRunner` → `VerificationDispatcher` (M-4)

`VerificationRunner` is redefined as a concrete **dispatcher class** (not a Protocol) in `verification/runner.py`. It routes `task_type` to the appropriate concrete verifier using the canonical `VERIFICATION_ROUTING` table. Adding a new language requires only a new verifier class and a table entry — no orchestrator changes.

```python
# Canonical routing table — module-level constant in verification/runner.py
VERIFICATION_ROUTING: Final[dict[TaskType, str | None]] = {
    TaskType.BACKEND_CODEGEN:        "python",
    TaskType.API_IMPL:               "python",
    TaskType.BUSINESS_LOGIC:         "python",
    TaskType.TEST_GENERATION:        "python",
    TaskType.DEVOPS_SCRIPTS:         "python",    # shell scripts wrapped in .py runner
    TaskType.FRONTEND_CODEGEN:       "javascript",
    TaskType.UI_DESIGN:              "javascript",
    TaskType.SCHEMA_DESIGN:          None,         # JSON schema — no code execution
    TaskType.DOCUMENTATION:          None,         # prose — no code execution
    TaskType.PLANNING:               None,
    TaskType.REQUIREMENTS_ANALYSIS:  None,
    TaskType.SYSTEM_ARCHITECTURE:    None,
    TaskType.SECURITY_REVIEW:        None,         # review artifact, not executable
    TaskType.VERIFICATION_REVISION:  "python",    # revision output is always code
    TaskType.ASSEMBLY_README:        None,
}

class VerificationDispatcher:
    """Concrete dispatcher — selects PythonVerifier, JSVerifier, or no-op by task_type."""

    def __init__(
        self,
        python_verifier: PythonVerifier,
        js_verifier: JSVerifier,
    ) -> None: ...

    async def verify(
        self,
        artifact_path: Path,
        task_type: TaskType,
        sandbox: SandboxExecutor,
        timeout_seconds: float = 120.0,
    ) -> VerificationResult:
        """
        Look up VERIFICATION_ROUTING[task_type].
        "python"      → delegate to self._python_verifier.verify()
        "javascript"  → delegate to self._js_verifier.verify()
        None          → return VerificationResult(passed=True, errors=[], skipped=True)
        Unknown type  → raise VerificationSubsystemError (should never occur with exhaustive table)
        """
```

**Concrete implementations:**

```python
class PythonVerifier:
    """ast.parse() → ruff check --output-format json → optional test run"""

class JSVerifier:
    """acorn syntax check → eslint --format json (if node available) → optional test run"""
```

---

### Service Interface: `SandboxExecutor`

```python
class SandboxExecutor:
    async def run(
        self,
        command: list[str],
        cwd: Path,
        env_allowlist: dict[str, str],
        timeout_seconds: float,
    ) -> SubprocessResult:
        """
        Spawn asyncio subprocess. Apply resource limits (Linux: setrlimit;
        Windows: job object watchdog). Return SubprocessResult(exit_code, stdout, stderr).
        If Docker available: delegate to DockerSandbox.run() with same signature.
        """
```

---

### Pydantic Domain Types (Request / Response)

These are the types that cross module boundaries. All are `pydantic.BaseModel` subclasses.

```python
# ── Gateway Routing ───────────────────────────────────────────────────────

class ModelTierConfig(BaseModel):                     # C-4: used by TaskModelRouter
    """Routing configuration for one task type."""
    primary: str                                      # Together AI model slug (tier 1)
    secondary: str                                    # fallback slug (tier 2)
    tertiary: str | None = None                       # fallback slug (tier 3); None for 2-tier tasks

# gateway/router.py declares:
# ROUTING_TABLE: Final[dict[TaskType, ModelTierConfig]] = { ... }
# (13 entries, matching the Model Routing Table in Layer 8)
# TaskModelRouter.resolve(task_type, tier) -> str  uses this table.

# ── Messages ──────────────────────────────────────────────────────────────

class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str

class ModelRequest(BaseModel):
    model: str                        # Together AI model slug
    messages: list[Message]
    temperature: float = 0.2
    max_tokens: int = 8192
    stream: bool = False

class ModelResponse(BaseModel):
    model: str
    content: str                      # extracted from choices[0].message.content
    input_tokens: int
    output_tokens: int
    finish_reason: str                # "stop" | "length" | "tool_calls"
    raw_response: dict                # full JSON for audit log

# ── Task Outputs ──────────────────────────────────────────────────────────

class TaskOutput(BaseModel):
    task_id: UUID
    content: str                      # raw generated text / code
    output_path: str                  # relative to workspace_path
    language: str | None              # "python" | "typescript" | None

class TaskResult(BaseModel):
    task_id: UUID
    success: bool
    output: TaskOutput | None
    error_message: str | None
    retry_count: int
    model_used: str
    model_tier: ModelTier

# ── Verification ──────────────────────────────────────────────────────────

class VerificationError(BaseModel):
    code: str                         # e.g. "E501", "SyntaxError"
    message: str
    line: int | None
    col: int | None

class VerificationResult(BaseModel):
    passed: bool
    errors: list[VerificationError]
    stdout: str
    stderr: str
    duration_ms: float

class SubprocessResult(BaseModel):
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool

# ── Plan ──────────────────────────────────────────────────────────────────

class TaskSpec(BaseModel):
    """One task node in the plan as returned by the Planner agent."""
    name: str
    description: str
    type: TaskType
    agent_role: AgentRole
    dependencies: list[str]           # names of upstream tasks
    complexity: Literal["S", "M", "L", "XL"]
    output_filename: str              # e.g. "api/auth.py"

class ArchitecturePlan(BaseModel):
    """Full plan returned by GLM-5.1. Validated against this schema."""
    project_name: str
    summary: str
    tech_stack: dict[str, str]        # e.g. {"language": "python", "framework": "fastapi"}
    tasks: list[TaskSpec]

# ── CLI-facing summaries ──────────────────────────────────────────────────

class BriefQualityFlags(BaseModel):
    """(m-6) Stored as JSON in projects.brief_quality_flags. Serialise with .model_dump();
    deserialise with BriefQualityFlags.model_validate(json.loads(raw_json))."""
    min_length_passed: bool       # True if brief >= 50 chars
    intent_keyword_found: bool    # True if any intent keyword matched
    matched_keyword: str | None   # the keyword that triggered pass, or None
    char_count: int               # raw character count of the brief text
    warnings: list[str]           # human-readable warnings displayed at init time

class ProjectSummary(BaseModel):
    id: UUID
    name: str
    state: ProjectState
    created_at: datetime
    task_total: int
    task_completed: int
    task_failed: int

class TaskSummary(BaseModel):
    id: UUID
    name: str
    type: TaskType
    state: TaskState
    primary_model: str           # slug of the tier-1 model assigned at plan time (m-1)
    active_model: str            # slug actually being called now: resolved from current_model_tier
                                 # via TaskModelRouter.resolve(task.type, task.current_model_tier)
                                 # equals primary_model when no fallback is active
    current_model_tier: ModelTier
    retry_count: int
    verification_status: VerificationStatus
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: float | None
    # CLI status display shows: "<active_model> (tier 2 fallback)" when active_model != primary_model

class ProjectStatus(BaseModel):
    project: ProjectSummary
    tasks: list[TaskSummary]

class PlanResult(BaseModel):
    project_name: str
    plan: ArchitecturePlan
    task_count: int
    approved: bool

class GenerateResult(BaseModel):
    project_name: str
    total_tasks: int
    completed: int
    failed: int
    skipped: int
    duration_seconds: float

class DAGResult(BaseModel):
    """Internal result returned by DAGScheduler.run(). Not exposed to CLI."""
    total_tasks: int
    completed: int        # tasks in state COMPLETED
    failed: int           # tasks in state FAILED
    skipped: int          # tasks in state SKIPPED
    has_failures: bool    # True if any task is FAILED (not just SKIPPED)
    duration_seconds: float

class AssembleResult(BaseModel):
    project_name: str
    output_dir: Path
    modules_assembled: int
    has_readme: bool
    has_skipped_dependencies: bool   # True when any task is FAILED or SKIPPED
    manifest_path: Path
```

---

### Exception Hierarchy

```python
class ProdFactoryError(Exception): ...              # base

# Config
class ConfigError(ProdFactoryError): ...
class MissingAPIKeyError(ConfigError): ...

# Project lifecycle
class ProjectNotFoundError(ProdFactoryError): ...
class ProjectAlreadyExistsError(ProdFactoryError): ...
class InvalidProjectStateError(ProdFactoryError): ...  # e.g. generate before approval

# Planning
class PlanGenerationError(ProdFactoryError): ...
class PlanValidationError(ProdFactoryError): ...       # malformed plan JSON
class CyclicDependencyError(PlanValidationError): ...  # DAG cycle detected

# Model Gateway
class ModelGatewayError(ProdFactoryError): ...
class ModelRateLimitError(ModelGatewayError): ...
class ModelTimeoutError(ModelGatewayError): ...
class ModelGatewayExhaustedError(ModelGatewayError): ...  # all tiers failed

# Agent
class AgentOutputParseError(ProdFactoryError): ...     # response not valid JSON/schema

# Verification
class VerificationSubsystemError(ProdFactoryError): ...  # renamed: avoids collision with VerificationError Pydantic model
class SandboxTimeoutError(VerificationSubsystemError): ...

# Persistence
class DatabaseError(ProdFactoryError): ...
class WorkspaceError(ProdFactoryError): ...            # disk full, permission denied
```

---

### Together AI — HTTP Integration Contract

**Base URL:** `https://api.together.xyz`  
**Auth:** `Authorization: Bearer <TOGETHER_API_KEY>` header on every request.  
**Content-Type:** `application/json` on all POST requests.

#### Endpoint: `POST /v1/chat/completions`

**Request body** (matches OpenAI Chat Completions v1 schema):
```json
{
  "model":       "<together-ai-model-slug>",
  "messages":    [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}],
  "temperature": 0.2,
  "max_tokens":  8192,
  "stream":      false
}
```

**Success response** (`200 OK`):
```json
{
  "id":      "<response-id>",
  "model":   "<model-slug>",
  "choices": [{
    "message":       {"role": "assistant", "content": "<generated text>"},
    "finish_reason": "stop"
  }],
  "usage": {
    "prompt_tokens":     1234,
    "completion_tokens": 512,
    "total_tokens":      1746
  }
}
```

**Field extraction in `ModelGateway`:**
- `content`       ← `choices[0].message.content` (stripped)
- `input_tokens`  ← `usage.prompt_tokens`
- `output_tokens` ← `usage.completion_tokens`
- `finish_reason` ← `choices[0].finish_reason`
- Guard: if `content` is empty string or `finish_reason == "length"` with empty content → treat as soft failure, trigger retry.

#### Endpoint: `GET /v1/models`

Used by `ModelGateway.ping()` only. Returns model list. A `200 OK` with any body is sufficient to confirm connectivity.

#### HTTP Error Handling Matrix

| HTTP Status | Condition | Gateway Action |
|-------------|-----------|----------------|
| `200` | Success | Parse response, validate with Pydantic |
| `400` | Bad request (malformed body) | Raise `ModelGatewayError` immediately — no retry (logic bug, not transient) |
| `401` | Invalid API key | Raise `MissingAPIKeyError` immediately — surface to user |
| `403` | Model access not permitted | Raise `ModelGatewayError` immediately — check model slug |
| `422` | Validation error from Together AI | Raise `ModelGatewayError` immediately — no retry |
| `429` | Rate limit exceeded | Read `Retry-After` header (default 2s if absent); retry up to 3× on current model |
| `500` | Together AI internal error | Exponential backoff (2s/4s/8s); retry up to 3× then model fallback |
| `503` | Together AI unavailable | Exponential backoff (2s/4s/8s); retry up to 3× then model fallback |
| `504` | Gateway timeout | Same as 503 |
| `httpx.TimeoutException` | Request timeout (client-side) | Configurable per-task timeout (default 120s); same retry behaviour as 503 |
| `httpx.ConnectError` | No network | Raise `ModelGatewayError` immediately — no retry (offline) |

#### Per-Model Rate Limit Configuration

Stored in `config.toml` under `[rate_limits]`. Defaults below are conservative starting points; users may raise them if their Together AI tier supports it.

| Model | Default RPM | Default TPM | aiolimiter bucket |
|-------|-------------|-------------|-------------------|
| GLM-5.1 | 60 | 200,000 | 1 token/s (60 RPM) |
| Qwen3-Coder-480B | 40 | 150,000 | 0.67 token/s |
| MiniMax-M2.7 | 60 | 200,000 | 1 token/s |
| Gemma-4-31B | 60 | 150,000 | 1 token/s |
| DeepSeek-V4-Pro | 30 | 100,000 | 0.5 token/s |
| Qwen3.6-Plus | 30 | 120,000 | 0.5 token/s |
| Kimi-K2.6 | 30 | 100,000 | 0.5 token/s |

The `aiolimiter.AsyncLimiter` is keyed per model slug. A single `acquire()` call is made before each API request; the limiter suspends the coroutine until a token is available, preventing burst violations without blocking the event loop.

---

### Ruff — Integration Contract

**Invocation:**
```
ruff check <file_path> --output-format json --no-fix
```
Run via `asyncio.create_subprocess_exec`. `cwd` = workspace task directory. Timeout: 15 s (hard cap; ruff never needs more than 2 s in practice). Note: `--quiet` is intentionally omitted — `--output-format json` already suppresses all non-JSON output; combining both flags is redundant and may mask unexpected ruff warnings in CI.

**Exit codes:**
- `0` — no lint errors
- `1` — lint errors found (output contains JSON array)
- `2` — internal ruff error (binary not found, or unhandled exception)

**Output parsing** (exit code 1):
```json
[
  {
    "code":     "E501",
    "message":  "Line too long (120 > 88)",
    "filename": "api/auth.py",
    "location": {"row": 42, "column": 1}
  }
]
```
Mapped to `VerificationError(code=item["code"], message=item["message"], line=item["location"]["row"], col=item["location"]["column"])`.

**Ruff not found:** if the subprocess returns `FileNotFoundError`, log `WARNING: ruff not found in PATH; skipping lint` and return `VerificationResult(passed=True, errors=[])` with a `skipped=True` flag. Ruff is a dev dependency installed automatically via `pyproject.toml` in the tool's own environment; this guard is only for edge-case environments.

---

### ESLint — Integration Contract

**Prerequisite check at startup:** `node --version` is run once at process start. If Node.js ≥ 18 is available, JS verification is fully enabled. If absent, JS verification degrades to syntax-only mode.

**Invocation (full mode, ESLint 9.x flat config):**
```
npx eslint@9 <file_path> --no-config-lookup --rule '{"no-undef": "error", "no-unused-vars": "warn"}' --format json
```
`--no-config-lookup` replaces the deprecated `--no-eslintrc` (removed in ESLint 9). No project-level `eslint.config.js` is required — the minimal ruleset is passed inline. This avoids interference with the generated project's own lint config. ESLint version is pinned to `9.x` in the `npx` invocation to prevent accidental upgrades.

**Syntax-only mode (Node absent):** A pre-built `acorn_check.js` bundle is shipped as a checked-in static file at `prod_factory/verification/assets/acorn_check.js`. This file is a self-contained CommonJS bundle (produced once by `npx esbuild acorn_check.js --bundle --platform=node --outfile=prod_factory/verification/assets/acorn_check.js` and committed to the repository — it is **not** regenerated at install time). It is loaded at runtime via `importlib.resources.files("prod_factory.verification.assets").joinpath("acorn_check.js")` and executed with `node <temp_path>`. If Node is also absent, the syntax check is skipped entirely with a `Warning: JS syntax check skipped (Node.js not found)` message.

**Exit codes and output:** same shape as Ruff — exit 0 = pass, exit 1 = errors in JSON array. Mapped to `VerificationError` with the ESLint rule code as `code` field.

---

### Docker — Integration Contract

**Detection at startup:**
```python
result = await sandbox.run(["docker", "info"], cwd=Path("."), env_allowlist={}, timeout_seconds=5.0)
docker_available: bool = (result.exit_code == 0)
```
Result is cached on `AppSettings.docker_available` for the process lifetime.

**Container lifecycle per test run:**
```
docker run \
  --rm \
  --network none \
  --memory 512m \
  --cpus 1 \
  --read-only \
  --tmpfs /tmp:size=100m \
  --volume <workspace_task_dir>:/workspace:ro \
  --workdir /workspace \
  python:3.12-slim \
  python -m pytest <test_file> -x -q 2>&1
```
- `--rm` ensures cleanup on exit
- `--network none` prevents generated code from making outbound calls
- `--read-only` + `--tmpfs /tmp` prevents workspace mutation
- `--memory 512m` + `--cpus 1` enforces resource limits
- Container image `python:3.12-slim` is pulled once on first use; subsequent runs use the local cache

**Container naming strategy — M-5 (watchdog kill):** Each `docker run` invocation adds `--name prod-factory-<uuid4()>`. The container name is generated once before the subprocess is launched (using `str(uuid.uuid4())`) and stored as a local variable for the watchdog coroutine. On timeout, the watchdog calls `docker kill prod-factory-<uuid>` via a second `asyncio.create_subprocess_exec` call. The `--rm` flag ensures automatic container removal after the kill. The name is unique per invocation (UUID4), preventing collisions between concurrent sandbox runs.

**Timeout enforcement:** the `SandboxExecutor` watchdog coroutine kills the container via `docker kill prod-factory-<container_uuid>` if the timeout elapses before the process exits.

---

### Complete Error State Catalog

Every exception type, its trigger, HTTP status code (if from API), recovery action, and the exact message shown to the user.

| Exception | Trigger | HTTP | Recovery | User Message |
|-----------|---------|------|----------|--------------|
| `MissingAPIKeyError` | `TOGETHER_API_KEY` not in env or config | 401 | Set `TOGETHER_API_KEY` or run `config set` | `Error: Together AI API key not found. Set TOGETHER_API_KEY or run: prod-factory config set together_api_key <key>` |
| `ConfigError` | `config.toml` malformed or unreadable | — | Fix/recreate config file | `Error: Could not load config from ~/.prod-factory/config.toml: <reason>` |
| `ProjectNotFoundError` | `--project` name not in DB | — | Use `list` to see valid names | `Error: Project "<name>" not found. Run: prod-factory list` |
| `ProjectAlreadyExistsError` | `init` with duplicate name | — | Choose different name | `Error: Project "<name>" already exists. Use a different name or run: prod-factory list` |
| `InvalidProjectStateError` | Command called in wrong project state | — | Follow state machine | `Error: Cannot run "generate" while project is in state PLANNING. Expected: AWAITING_APPROVAL` |
| `PlanGenerationError` | Planner agent fails after all retries | — | Re-run `plan` or check API key | `Error: Plan generation failed after 3 attempts. Check logs with: prod-factory logs --project <name>` |
| `PlanValidationError` | Planner returns non-schema-conformant JSON | — | Re-run `plan`; check ai_trace.log | `Error: Planner returned an invalid plan structure. Details in ai_trace.log` |
| `CyclicDependencyError` | Imported plan has a dependency cycle | — | Edit plan JSON to remove cycle | `Error: The plan contains a cyclic dependency: <task A> → <task B> → <task A>. Export and fix the plan.` |
| `ModelRateLimitError` | 429 after 3 retries on all tiers | 429 | Wait and retry; increase rate limit config | `Warning: Rate limit hit on all model tiers for task "<name>". Retrying after <n>s...` |
| `ModelTimeoutError` | Request exceeds per-task timeout (default 120s) | — | Increase `timeout_seconds` in config | `Warning: Model timed out on task "<name>" (tier <tier>). Retrying...` |
| `ModelGatewayExhaustedError` | All 3 model tiers fail after 9 total attempts | 500/503 | Human intervention required | `Error: Task "<name>" failed on all model tiers after 9 attempts. Options: [R]etry [S]kip [A]bort` |
| `AgentOutputParseError` | Model returns non-parseable or non-JSON response | — | Automatic retry with correction prompt | `Warning: Task "<name>" returned unparseable output. Retrying with correction prompt...` |
| `VerificationSubsystemError` | Verification subsystem internal error (not a lint failure) | — | Check logs; retry task | `Error: Verification subsystem error on task "<name>": <reason>` |
| `SandboxTimeoutError` | Test subprocess exceeds timeout (default 120s) | — | Task marked FAILED; revision invoked | `Warning: Test run for task "<name>" timed out after 120s.` |
| `WorkspaceError` | Disk full or permission denied writing workspace | — | Free disk space; check permissions | `Error: Cannot write to workspace at <path>: <OS error>. Free disk space or check permissions.` |

---

## Execution Roadmap

> **14 weeks** to production-ready v1.0 across 7 sprints: Sprint 0 (1 week) + Sprints 1–5 (2 weeks each = 10 weeks) + Sprint 6 (3 weeks) = 14 weeks total. Each sprint is independently shippable — all prior sprint work is verified and merged before the next sprint begins. No sprint has speculative dependencies on future sprints.

---

### Sprint 0 — Project Scaffolding & Toolchain *(Week 1)*

**Scope:** Establish the complete project skeleton that all subsequent sprints build into. No business logic.

**Deliverables:**
- `pyproject.toml` with `hatchling` + `hatch-vcs`, all dependency groups declared (`[project.dependencies]`, `[project.optional-dependencies]` for `dev` and `test`). Production dependencies include `tomli-w>=1.0` for TOML writes; `pywin32>=306` as a Windows-conditional dependency for sandbox resource limits (`pywin32>=306; sys_platform=="win32"`).
- Full `prod_factory/` package directory tree (all `__init__.py` stubs, all module subdirectories)
- `alembic/` initialised with `env.py` wired to `prod_factory.persistence.database`
- First Alembic migration: empty `projects`, `tasks`, `task_dependencies`, `model_registry` tables
- GitHub Actions CI workflow: `ruff check`, `mypy --strict`, `pytest` (empty suite passes)
- Dependabot config for weekly Python dependency updates
- `Makefile` with targets: `lint`, `type-check`, `test`, `test-cov`, `release`
- `README.md` in repo root: development setup instructions only (not the generated product README)
- `.pre-commit-config.yaml`: `ruff`, `mypy`, trailing-whitespace, end-of-file-fixer

**Acceptance Criteria:**
- `pip install -e ".[dev,test]"` succeeds on Python 3.12, Linux, macOS, Windows
- `ruff check .` exits 0
- `mypy --strict prod_factory/` exits 0 (stub package passes trivially)
- `pytest` exits 0 (no tests yet, but collection succeeds)
- GitHub Actions green on a fresh branch push
- `alembic upgrade head` creates the expected tables in a fresh `state.db`

**Done definition:** CI is green on `main`. Every engineer on the team can clone, install, and get a green CI run within 10 minutes.

---

### Sprint 1 — Persistence Layer & Configuration *(Weeks 2–3)*

**Scope:** Everything that reads and writes state — SQLAlchemy models, repositories, event logger, config system. No AI calls.

**Deliverables:**
- `persistence/models/`: `ProjectORM`, `TaskORM`, `ModelRegistryORM` SQLAlchemy async models
- `persistence/database.py`: async engine factory, session context manager, WAL-mode pragma applied on connect
- `persistence/repositories/project_repo.py`: `ProjectRepository` with `create`, `get_by_name`, `get_by_id`, `list_all`, `update_state`, `delete`
- `persistence/repositories/task_repo.py`: `TaskRepository` with `create_batch`, `get_by_id`, `get_by_project`, `update_state`, `update_output`, `reset_in_progress`
- `persistence/event_log.py`: `EventLogger` — async append to JSONL, `aiofiles`-backed, `EventRecord` Pydantic serialisation
- `config/settings.py`: `AppSettings` (pydantic-settings), all config fields with types and defaults documented
- `config/manager.py`: `ConfigManager` — TOML read/write, `SecretStr` handling, file permission enforcement (chmod 0600 on secret writes)
- `domain/` models: `Project`, `Task`, `EventRecord` Pydantic models matching DB schema exactly
- Unit tests: 100% coverage on all repository methods using real SQLite in a `tmp_path` pytest fixture
- Integration test: full Project CRUD lifecycle through `ProjectRepository` + `EventLogger` in a temp dir

**Acceptance Criteria:**
- `pytest tests/unit/persistence/ tests/integration/test_persistence.py -v` exits 0
- `mypy --strict` passes with no new errors
- `alembic upgrade head` + `alembic downgrade base` roundtrip succeeds without data loss on sample fixtures
- EventLogger writes valid JSONL (each line parses to `EventRecord` via Pydantic)
- `AppSettings` correctly prioritises: env var > `.env` file > `config.toml` default
- `config set together_api_key <key>` creates the file with mode 0600 on Linux/macOS

**Done definition:** All persistence tests green. `mypy` green. No hardcoded paths or magic strings outside `AppSettings`.

---

### Sprint 2 — Model Gateway & Rate Limiting *(Weeks 4–5)*

**Scope:** The full AI call path from task type to Together AI response, including rate limiting, retry logic, model fallback, and response validation. No agent logic yet.

**Deliverables:**
- `gateway/router.py`: `TaskModelRouter` — the 13-row routing table as a typed `dict[TaskType, ModelTierConfig]`; `resolve(task_type, tier) -> str` returns model slug
- `gateway/rate_limiter.py`: `RateLimiter` — one `AsyncLimiter` per model slug, configured from `AppSettings.rate_limits`; `acquire(model_slug)` coroutine
- `gateway/gateway.py`: `ModelGateway` — `complete()` and `ping()` fully implemented; exponential backoff (2s/4s/8s); tier escalation; `httpx.AsyncClient` with `timeout=httpx.Timeout(120.0)`
- `gateway/models.py`: `ModelRegistry` — `MODEL_REGISTRY_DEFAULTS: list[ModelRegistryRecord]` constant defining all 7 model slugs, context windows, costs, and supported task types. `ModelGateway.__init__()` calls `await model_repo.seed_defaults(MODEL_REGISTRY_DEFAULTS)` using `INSERT OR IGNORE` semantics — idempotent on every startup.

  **M-6 — `MODEL_REGISTRY_DEFAULTS` values** *(confirm against current Together AI docs before Sprint 2 begins; values below are baseline estimates)*:

  | Model Slug | Context Window (tokens) | Input $/1K | Output $/1K |
  |---|---|---|---|
  | `glm-5.1` | 128,000 | 0.0009 | 0.0009 |
  | `Qwen3-Coder-480B` | 32,768 | 0.0030 | 0.0030 |
  | `MiniMax-M2.7` | 1,000,000 | 0.0003 | 0.0003 |
  | `gemma-4-31b` | 128,000 | 0.0008 | 0.0008 |
  | `deepseek-v4-pro` | 128,000 | 0.0014 | 0.0028 |
  | `Qwen3.6-Plus` | 128,000 | 0.0009 | 0.0009 |
  | `kimi-k2-6` | 128,000 | 0.0015 | 0.0015 |

  `ContextAssembler.build()` reads `context_window_tokens` from the `model_registry` table (populated by `seed_defaults`). Note: `Qwen3-Coder-480B` has a significantly smaller context window (32,768 tokens vs 128,000 for others) — the character budget for tasks routed to this model is correspondingly smaller: `(32768 - 4096) × 4 = 114,688` chars vs `(128000 - 4096) × 4 = 495,616` chars for 128K models.
- `domain/messages.py`: `Message`, `ModelRequest`, `ModelResponse` Pydantic models
- `respx` test fixtures: pre-canned responses for all 7 models, all HTTP error codes in the error matrix
- Unit tests: retry logic (verify 3 retries then fallback), tier escalation, rate limit acquire ordering, response Pydantic validation, empty-content guard, **model registry idempotent seeding (call `seed_defaults` twice; table has exactly 7 rows)**
- Contract tests: `ModelRequest` and `ModelResponse` validated against representative real Together AI response payloads (captured JSON stored as test fixtures)

**Acceptance Criteria:**
- `pytest tests/unit/gateway/ tests/contract/test_gateway_contract.py -v` exits 0
- `ModelGateway.ping()` returns `True` against `respx` mock of `GET /v1/models 200`
- `ModelGateway.complete()` with a mocked `429` followed by `200` demonstrates: 2s wait, one retry, success — verified by checking elapsed mock call times
- All-tiers-exhausted scenario raises `ModelGatewayExhaustedError` after exactly 9 total mock calls
- Zero real network calls in any test (enforced by `respx` transport at the `httpx` level)

**Done definition:** Gateway module complete, all tests green, no real HTTP calls in CI, rate limiter bucket counts verified in concurrency stress test (8 concurrent tasks on a 60 RPM model stays within 60 RPM over a simulated 60 s window).

---

### Sprint 3 — Orchestration Engine & DAG Scheduler *(Weeks 6–7)*

**Scope:** The core pipeline logic — DAG scheduling, project state machine, retry controller, and the `OrchestratorEngine` coordinator. Wired to real repositories (Sprint 1) and a mock gateway (Sprint 2 fixtures).

**Deliverables:**
- `orchestrator/dag.py`: `DAGScheduler` - Kahn's topological sort, ready-queue management, `asyncio.Semaphore`-gated dispatch loop, **DB-state polling pause** (polls `project_repo.get_state()` every 500 ms; no `asyncio.Event` - pause must work across OS process boundaries)
- `orchestrator/state_machine.py`: `ProjectStateMachine` — all 16 valid transitions enforced; invalid transitions raise `InvalidProjectStateError`
- `orchestrator/retry.py`: `RetryController` — implements the full `RetryController` interface defined in the Service Interfaces section (should_retry, current_model_slug, backoff, increment); owns all retry counter and tier-escalation logic; `ModelGateway` raises immediately and delegates all retry logic here
- `orchestrator/engine.py`: `OrchestratorEngine` — all 11 public methods implemented; dependency injection constructor; crash-recovery startup routine (`reset_in_progress` tasks)
- `domain/plan.py`: `TaskSpec`, `ArchitecturePlan`, `DAGResult`, `GenerateResult` Pydantic models
- Unit tests: topological sort correctness (linear chain, diamond DAG, wide fan-out), cycle detection, **pause detection via DB-state polling** (write `state = PAUSED` to real SQLite via `project_repo`; verify DAGScheduler stops dispatching within 1 polling cycle; verify no `asyncio.Event` or in-process flag is involved), crash-recovery `reset_in_progress` idempotency
- Integration test: full 5-task DAG with mock `dispatch_fn`, verify correct dependency ordering and concurrency limit enforcement

**Acceptance Criteria:**
- `pytest tests/unit/orchestrator/ tests/integration/test_dag.py -v` exits 0
- A 10-task diamond DAG with `semaphore(3)` dispatches tasks in topological order with exactly 3 concurrent workers at peak — verified by a `asyncio.gather` timing assertion
- Injecting a cycle into the plan raises `CyclicDependencyError` at `DAGScheduler.load()` time, before any task is dispatched
- Simulated crash (marking 3 tasks `IN_PROGRESS` in DB, then calling `engine.run_generate()` fresh) resets them to `PENDING` and re-dispatches
- All 16 valid state transitions pass; all invalid transitions raise `InvalidProjectStateError`

**Done definition:** Orchestrator is fully testable in isolation. Full pipeline (init → plan approval → generate → assembly state transitions) passes in an integration test with mocked AI calls.

---

### Sprint 4 — Agent Harness & Prompt System *(Weeks 8–9)*

**Scope:** The Agent Harness — prompt template rendering, context assembly with token budgeting, structured output parsing, and the revision agent loop. Wired to a mock gateway.

**Deliverables:**
- `agents/prompts/*.j2`: **all 9** Jinja2 prompt templates (planner, frontend_dev, backend_dev, tester, security_reviewer, devops_engineer, technical_writer, revision, assembler) — each reviewed against the model-selection research for agent-role alignment. Every `AgentRole` enum value has exactly one corresponding `.j2` file; missing templates raise `FileNotFoundError` at task dispatch time.
- `agents/context.py`: `ContextAssembler` — character budget calculation (`(context_window_tokens - 4096) × 4`), proportional dep-output truncation (first 8,000 + last 2,000 chars per dep), `[... N chars truncated ...]` marker insertion
- `agents/harness.py`: `AgentHarness` — `run_task()` and `run_revision()` fully implemented; `OutputParser` for code-fence extraction and JSON parsing; one-shot correction retry on `AgentOutputParseError`
- `domain/task.py`: `TaskOutput`, `TaskResult` Pydantic models
- Unit tests: character budget boundary conditions (exactly at limit, 1 char over, 10 deps all near limit), code-fence extraction (triple-backtick with language tag, without tag, no fence), JSON output parsing for planning tasks
- Integration test: `run_task()` end-to-end with `respx` mock gateway — verify prompt contains brief + task description + truncated dep output

**Acceptance Criteria:**
- `pytest tests/unit/agents/ tests/integration/test_harness.py -v` exits 0
- `ContextAssembler.build()` with 5 deps totalling 300K chars on a 200K-token model produces a message list whose total char count ≤ `(200K - 4096) * 4 = 783,616` chars
- `OutputParser` correctly extracts code from: ` ```python\n...\n``` `, ` ```\n...\n``` `, and bare code (no fences)
- `run_revision()` injects the full lint error output (up to 4000 chars, truncated with marker if longer) into the revision prompt
- All prompt templates render without Jinja2 errors when fed valid `Task` + `Project` fixtures

**Done definition:** Any `TaskType` can be dispatched through `AgentHarness` with a mocked gateway and produce a valid `TaskOutput`. Prompt content is verified against expected structure in all tests.

---

### Sprint 5 — Verification Subsystem & Sandbox *(Weeks 10–11)*

**Scope:** Python and JS verification, sandboxed test execution, Docker upgrade path, and the revision loop that feeds failed verification back into the Agent Harness.

**Deliverables:**
- `verification/python_verifier.py`: `PythonVerifier` — `ast.parse()` gate, `ruff check` subprocess, result parsing, graceful degradation
- `verification/js_verifier.py`: `JSVerifier` — Node detection at init, full ESLint path, syntax-only fallback
- `verification/sandbox.py`: `SandboxExecutor` — `asyncio.create_subprocess_exec`, resource limits (Linux `setrlimit`, Windows job-object watchdog), `DockerSandbox` upgrade path
- `verification/runner.py`: `VerificationDispatcher` concrete class — implements `VERIFICATION_ROUTING` table routing; delegates to `PythonVerifier`, `JSVerifier`, or returns a no-op `VerificationResult(passed=True, skipped=True)` for non-code task types
- Full revision loop integration in `OrchestratorEngine`: `verify → pass → COMPLETED` and `verify → fail → revision → verify → pass` and `verify → fail → revision × 2 → human escalation` paths
- Unit tests: Ruff output JSON parsing, ESLint output parsing, `SubprocessResult` timeout handling, Docker detection mock
- Integration tests: full verify-revise-verify cycle with `respx` mock gateway and real `PythonVerifier` on known-bad generated Python

**Acceptance Criteria:**
- `pytest tests/unit/verification/ tests/integration/test_verification.py -v` exits 0
- `PythonVerifier` run on a file with a deliberate `SyntaxError` returns `VerificationResult(passed=False)` with the correct error line without invoking ruff
- `PythonVerifier` run on a file with an `E501` lint error (and valid syntax) returns the error via ruff JSON parsing
- `SandboxExecutor` kills a subprocess that sleeps for 200s when `timeout_seconds=1.0` and returns `SubprocessResult(timed_out=True)`
- The revision loop invokes `AgentHarness.run_revision()` exactly `task.max_revisions` times (default 2) before surfacing the human escalation prompt

**Done definition:** A fully automated end-to-end test passes: `init → plan (mock) → approve → generate (mock AI) → automatic verify → revision → re-verify → COMPLETED`. No human input required in the test.

---

### Sprint 6 — Assembly, CLI Polish & Release *(Weeks 12–14)*

**Scope:** Assembly pipeline, all CLI commands fully wired, Rich UX polish, packaging, PyPI publish, and the full 3-OS CI matrix. This sprint ships v1.0.

**Deliverables:**
- `cli/commands/`: all 10 command handlers fully implemented with Rich output, `--json` mode, TTY detection, `--yes`/`--quiet`/`--verbose` global flags, exit code contract
- `cli/output.py`: Rich progress display (live task table during `generate`), `status` table renderer, `list` table renderer, JSON serialiser
- Assembly module: workspace-to-output-dir copy with module hierarchy, FAILED/SKIPPED task handling, `audit_manifest.json` generation with per-task terminal state. **Note: import rewriting is v1.1; v1.0 ships files as-is with sys.path setup guidance in the generated README.**
- `prod-factory assemble --workspace-path <dir>` flag — override workspace directory (consistent with `init --workspace-path`); stored path from project record is used by default
- `assembly_readme` task invocation: GLM-5.1 call for README generation, graceful non-blocking failure
- Shell completion: `--install-completion` wired for bash/zsh/fish/PowerShell; dynamic `--project` completion from DB
- `pyproject.toml` complete: version from `hatch-vcs`, entry point, all dependencies pinned with lower bounds
- GitHub Actions release workflow: `v*` tag → build wheel + sdist → test → PyPI OIDC publish
- 3-OS CI matrix (ubuntu-latest, macos-latest, windows-latest) × Python 3.12: all tests pass on all platforms
- User-facing documentation: `docs/` directory with `quickstart.md`, `configuration.md`, `commands.md`, `model-routing.md`
- `CHANGELOG.md` covering all 6 sprints’ features for the v1.0.0 release entry

**Acceptance Criteria:**
- `prod-factory --help` renders correctly on all three platforms
- Full happy-path end-to-end test (mocked AI) passes on ubuntu, macos, windows in CI
- `pip install prod-factory` (from the built wheel) and `prod-factory --version` works on a fresh Python 3.12 venv
- `pipx install prod-factory` works on all three platforms
- `prod-factory list --json | jq .` produces valid JSON on all three platforms
- Coverage ≥ 85% enforced by `--cov-fail-under=85` in CI
- PyPI release workflow publishes successfully to TestPyPI on a `v1.0.0-rc1` tag before the real `v1.0.0` tag

**Done definition:** `prod-factory` v1.0.0 is published to PyPI. A fresh `pipx install prod-factory` on a clean machine successfully completes a full project generation run (with a real Together AI API key). The 3-OS CI matrix is green on `main`.

---

### Sprint Summary

| Sprint | Weeks | Primary Deliverable | Key Dependency |
|--------|-------|--------------------|-----------------|
| 0 | 1 | Project skeleton, CI, toolchain | None |
| 1 | 2–3 | Persistence layer + config system | Sprint 0 |
| 2 | 4–5 | Model gateway + rate limiting | Sprint 0 |
| 3 | 6–7 | Orchestration engine + DAG | Sprints 1, 2 |
| 4 | 8–9 | Agent harness + prompt system | Sprints 2, 3 |
| 5 | 10–11 | Verification subsystem + sandbox | Sprints 3, 4 |
| 6 | 12–14 | Assembly + CLI + packaging + release | Sprints 1–5 |

**Critical path:** 0 → 1 → 3 → 4 → 5 → 6. Sprint 2 can run in parallel with Sprint 1 (no shared dependency). Sprint 4 can begin as soon as Sprint 3’s `OrchestratorEngine` interface is stable (mid-sprint), not necessarily at sprint boundary.


---

### Testing Strategy

#### Test Pyramid

| Layer | Tool | Count target | Runs in CI | Notes |
|-------|------|-------------|-----------|-------|
| **Unit** | pytest + pytest-anyio | >= 200 | Every push/PR | All I/O mocked; pure logic; sub-5 s total |
| **Integration** | pytest + real SQLite in tmp_path | >= 40 | Every push/PR | Real DB, real filesystem, mocked AI via respx |
| **Contract** | pytest + captured JSON fixtures | >= 15 | Every push/PR | Pydantic validation against real API response shapes |
| **Concurrency** | pytest-anyio stress tests | >= 5 | Every push/PR | Race conditions, semaphore limits, parallel dispatch |
| **End-to-end** | pytest + full pipeline (mocked AI) | >= 3 | Every push/PR (3-OS matrix) | Happy path, crash-recovery path, escalation path |
| **Smoke** | prod-factory ping + --help | 1 per platform | Release tag only | Real network; Together AI key in CI secret |

---

#### Unit Test Specifications

Every module below has dedicated unit tests at the method level. Convention: tests/unit/<module>/<ClassName>_test.py

| Module | Key scenarios covered |
|--------|-----------------------|
| ProjectRepository | create/get/list/update/delete; name collision error; missing name error |
| TaskRepository | create_batch; state transitions; reset_in_progress idempotency |
| EventLogger | append produces valid JSONL; 20 concurrent appends stay line-atomic |
| AppSettings | env-var priority over .env over TOML; SecretStr redaction in repr() |
| ConfigManager | TOML round-trip; secret write creates mode-0600 file; read-only error handling |
| TaskModelRouter | all 13 task types resolve to correct primary slug; tier 2 and 3 escalation |
| RateLimiter | 2nd acquire() blocks until 1/rate seconds elapsed; per-model isolation |
| ModelGateway.complete() | success; 429 retry with Retry-After header; 3x429 triggers fallback; empty content soft-fail; ModelGatewayExhaustedError after exactly 9 mock calls |
| DAGScheduler.load() | linear chain; diamond; wide fan-out; cycle raises CyclicDependencyError immediately |
| DAGScheduler.run() | semaphore limits concurrency; DB-state PAUSED stops dispatch; resume path handled by fresh generate invocation |
| RetryController | should_retry returns False at max_retries; current_model_slug returns correct tier slug for retry_count 0/3/6/8; backoff sleeps correct duration; increment increments count and updates tier |
| ProjectStateMachine | all 16 valid transitions pass; 5 invalid transitions raise InvalidProjectStateError |
| ContextAssembler.build() | under budget; exactly at budget; 1 char over triggers truncation; zero deps |
| OutputParser | code fence with lang tag; fence without tag; no fence; JSON response for planner |
| PythonVerifier.verify() | SyntaxError caught before ruff; ruff E501 parsed; ruff clean; ruff absent (graceful skip) |
| JSVerifier.verify() | Node present - full ESLint path; Node absent - syntax-only; both absent - skip with warning |
| SandboxExecutor.run() | exit 0; exit 1; timeout kill; env allowlist strips extra variables |

---

#### Integration Test Specifications

| Test ID | Scope | Key assertion |
|---------|-------|---------------|
| INT-01 | ProjectRepository + EventLogger + SQLite | Project created; state transitions recorded in JSONL; project deleted cleanly |
| INT-02 | DAGScheduler + mock dispatch_fn | 5-task diamond dispatches in topological order; semaphore(2) never exceeded |
| INT-03 | OrchestratorEngine + TaskRepository | 3 IN_PROGRESS tasks reset to PENDING on fresh run_generate() (crash recovery) |
| INT-04 | ModelGateway + respx | 429 -> 2s wait -> retry -> 200; verified by mock call order and elapsed time |
| INT-05 | AgentHarness + ContextAssembler + respx | Final prompt sent to mock contains project brief + dep output, correctly truncated |
| INT-06 | PythonVerifier + AgentHarness + respx | Known-bad Python -> FAIL -> revision (mock) -> known-good Python -> PASS -> COMPLETED |
| INT-07 | Full pipeline (all modules, mocked AI) | init -> plan -> approve -> generate -> verify -> assemble -> COMPLETED |
| INT-08 | Full pipeline escalation path | Task fails revision x2 -> escalation event emitted -> FAILED after simulated abort |

---

#### Concurrency Test Specifications

| Test ID | Setup | Assertion |
|---------|-------|-----------|
| CON-01 | 8 tasks, semaphore(4), mock 0.1s dispatch | Peak concurrency <= 4; total time ~0.2s (2 waves) |
| CON-02 | 70 concurrent acquire() calls on 60 RPM bucket | First 60 complete within ~1s; next 10 wait for token refill |
| CON-03 | 20 concurrent EventLogger.append() calls | All 20 lines present; each line valid JSON; no interleaved bytes |
| CON-04 | 1 writer (update_state) + 5 readers (get_by_project) under asyncio | No OperationalError; readers never observe partial writes (WAL mode) |
| CON-05 | 8 tasks dispatching; `project_repo.update_state(PAUSED)` called after 3 complete | No new tasks dispatched after PAUSED state detected via poll; 3 in-flight tasks finish; DAGResult reflects final counts |

---

### Pre-Release Deployment Checklist

Run by the release engineer before pushing the v1.0.0 tag. Every item must be checked.

#### Code Quality
- [ ] ruff check . exits 0 on main
- [ ] mypy --strict prod_factory/ exits 0 on main
- [ ] pytest --cov=prod_factory --cov-fail-under=85 exits 0 on main
- [ ] All concurrency tests pass (pytest tests/concurrency/ -v)
- [ ] No # type: ignore added in this release (grep confirms)
- [ ] No uncommented # noqa suppressions added without rationale
- [ ] CHANGELOG.md updated for v1.0.0
- [ ] docs/ reviewed -- quickstart, config, commands, model-routing all accurate

#### Security
- [ ] pip-audit finds no HIGH or CRITICAL CVEs in the production dependency set
- [ ] TOGETHER_API_KEY never written to logs even at DEBUG (grep test fixture content)
- [ ] config.toml written with mode 0600 on Linux/macOS (test_config_file_mode passes)
- [ ] --version output contains no internal paths or host information

#### Platform Verification
- [ ] 3-OS GitHub Actions matrix is green at the release commit SHA
- [ ] Manual install from built wheel on fresh Python 3.12 venv (Linux)
- [ ] Manual pipx install on macOS (Apple Silicon)
- [ ] Manual pipx install on Windows 11
- [ ] prod-factory --help renders correctly on all three (verified visually)

#### Together AI Smoke Test
- [ ] prod-factory generate --project smoke --dry-run exits 0 with valid API key
- [ ] ModelGateway.ping() returns True against live Together AI (CI smoke job)
- [ ] No 429 errors during a 5-task test project at default rate limits

#### Release Tag Sequence
- [ ] Tag v1.0.0-rc1 pushed -> TestPyPI publish workflow green -> install from TestPyPI verified
- [ ] Tag v1.0.0 pushed -> PyPI publish workflow green -> pipx install prod-factory from PyPI verified on clean machine

---

### Go-Live Criteria

All of the following must be true before v1.0.0 is announced:

1. **PyPI publish confirmed.** pip install prod-factory==1.0.0 succeeds on a clean machine.
2. **3-OS CI green.** GitHub Actions matrix passes for ubuntu-latest, macos-latest, windows-latest at the v1.0.0 commit SHA.
3. **Coverage gate met.** pytest --cov-fail-under=85 passes on main.
4. **Live smoke test passed.** A real project brief processed with a live Together AI key produces a complete, assembled output directory without manual intervention.
5. **No open P0/P1 issues.** GitHub Issues has no open bugs labelled priority:critical or priority:high targeting v1.0.
6. **Documentation live.** docs/ published (GitHub Pages); quickstart verified by at least one person outside the development team.
7. **Dependency audit clean.** pip-audit finds no HIGH or CRITICAL CVEs in production dependencies.

---

### Rollback Procedure

If a critical bug is discovered post-publish:

1. **Yank** the broken version from PyPI immediately. Yanked versions are not installed by pip by default but remain downloadable if explicitly pinned -- no data loss for existing users.
2. **Hotfix branch** cut from the v1.0.0 tag. Minimal targeted fix. All tests pass. Coverage gate holds.
3. **Patch tag** pushed (e.g. v1.0.1) -- full release workflow runs -- PyPI publish.
4. **GitHub Release** on the yanked version updated: body prepended with WARNING: This version has been yanked. Please upgrade to v1.0.1.
5. **Post-mortem** written within 48 h: root cause, detection gap, prevention measure added to test suite.

---

## Engineering Standards & Risk Register

---

### Code Style & Quality Standards

All rules are enforced in CI. No exceptions negotiated at PR time -- exceptions require a team discussion and an update to this document.

| Standard | Rule | Enforcement |
|----------|------|-------------|
| Formatting | ruff format (Black-compatible, line length 88) | ruff format --check in CI |
| Linting | ruff check, zero warnings | ruff check in CI |
| Type safety | mypy --strict; no implicit Any | mypy --strict in CI |
| Test coverage | >= 85% line coverage | pytest --cov-fail-under=85 in CI |
| Docstrings | All public classes and methods have Google-style docstrings | ruff D rule set enabled |
| Import ordering | isort-compatible (ruff I rules) | ruff check in CI |
| No print() | All output via structlog or Rich console | ruff T20 rule (no print) |
| No bare except | Always catch specific exception types | ruff E722 rule |
| Async purity | No blocking I/O in async functions (no time.sleep, no open()) | Code review; mypy checks |
| Secret safety | No secrets in source code or test fixtures | truffleHog in pre-commit |

---

### Pull Request Standards

- **Branch naming:** `feat/<slug>`, `fix/<slug>`, `chore/<slug>`, `docs/<slug>`
- **PR size:** Maximum 400 lines changed per PR (excluding generated files and migrations). Larger changes split into stacked PRs.
- **Required checks:** All CI checks green before merge. No self-merge.
- **Review requirement:** Minimum 1 approval from a team member who did not write the PR.
- **Commit messages:** Conventional Commits format (`feat:`, `fix:`, `chore:`, `docs:`, `test:`). Enforced by `commitlint` in pre-commit.
- **Migration PRs:** Any PR that adds an Alembic migration must include: the migration file, a `downgrade()` implementation, and a test that runs upgrade + downgrade roundtrip.
- **Breaking changes:** Any change to a public method signature, Pydantic model field name/type, or CLI flag must be labelled `breaking` and noted in `CHANGELOG.md`.

---

### Dependency Policy

- **Adding a new dependency:** Requires justification in the PR description: what it replaces, why an existing dependency cannot serve the purpose, and its maintenance status (last release < 12 months, active issue tracker).
- **Pinning:** All dependencies have lower bounds in `pyproject.toml` (e.g. `httpx>=0.27`). No upper bounds unless a known incompatibility exists. Upper bounds are a maintenance burden.
- **Vendoring:** No vendored dependencies. All third-party code is managed via pip.
- **Security updates:** Dependabot PRs for security patches merged within 48 hours of triage. Non-security updates merged within 1 week.
- **Deprecated packages:** Any package that has not had a release in 24 months is flagged for replacement in the next sprint.

---

### Risk Register

8 identified risks. Each has: probability (L/M/H), impact (L/M/H), mitigation already built into the design, and a residual risk rating.

#### Risk 1 -- Together AI API Breaking Change
**Probability:** M | **Impact:** H | **Residual:** M

Together AI may change their API response schema, deprecate a model slug, or alter rate limit policies without advance notice.

**Mitigations:**
- `ModelGateway` validates all responses through a versioned Pydantic schema. A schema mismatch surfaces as `AgentOutputParseError` immediately, not as silent data corruption.
- The model routing table is config-driven, not hardcoded. Updating a deprecated slug requires only a `config.toml` edit, not a code change.
- Contract tests use captured real API payloads stored as fixtures. When Together AI releases API changes, these fixtures are updated and the contract test suite catches schema drift before it reaches production.
- `ModelGateway.ping()` is called at CLI startup. API key invalidity or complete service unavailability is surfaced before any generation begins.

#### Risk 2 -- Model Quality Regression
**Probability:** M | **Impact:** M | **Residual:** L

A model update on Together AI may silently degrade output quality (e.g. GLM-5.1 stops producing valid JSON plans, Qwen3-Coder generates non-compiling code more frequently).

**Mitigations:**
- The verification subsystem catches non-compiling and non-linting code at task completion time, before it enters the dependency graph. Quality regressions manifest as increased retry rates, not silent bad output.
- The audit event manifest records which model and tier produced each task's final output. Increased retry counts on a specific model signal quality regression and trigger a routing table review.
- The fallback system (primary -> secondary -> tertiary) provides automatic degradation. A quality regression in the primary model results in more secondary/tertiary usage, not project failure.

#### Risk 3 -- SQLite Concurrency Limits
**Probability:** L | **Impact:** M | **Residual:** L

SQLite WAL mode supports multiple concurrent readers but only one writer. Under very high concurrency (>16 parallel tasks, all completing simultaneously), writer contention could cause `OperationalError: database is locked`.

**Mitigations:**
- Default concurrency limit is `min(cpu_count, 8)`, not unbounded. The `asyncio.Semaphore` caps writers naturally.
- SQLAlchemy's async session uses `check_same_thread=False` and a connection pool sized to the semaphore limit.
- Retry on `OperationalError: database is locked` is implemented in `TaskRepository` with 50ms backoff, up to 10 retries. This covers the rare simultaneous-write case without surfacing errors to the user.
- If SQLite proves insufficient (projects exceeding 50 concurrent tasks), the `AsyncSession` interface is database-agnostic. Migrating to PostgreSQL requires only a connection string change and a driver swap (`asyncpg` instead of `aiosqlite`).

#### Risk 4 -- Sandbox Escape / Generated Code Side Effects
**Probability:** L | **Impact:** H | **Residual:** L

Generated code executed in the sandbox could attempt to: write outside the workspace, make network calls, consume excessive memory, or spawn child processes.

**Mitigations:**
- Subprocess environment is stripped to an explicit allowlist (`PATH`, `PYTHONPATH`, `NODE_PATH`). No `HOME`, no `AWS_*`, no credential variables.
- `cwd` is fixed to the project sandbox directory. Relative path traversal (`../../`) is blocked by the OS at the subprocess level.
- Resource limits: 512 MB RSS cap (Linux `setrlimit`; Windows job object), 30 s CPU time hard limit.
- `--network none` in Docker mode prevents all outbound connections.
- `--read-only` filesystem in Docker mode prevents writes outside `/tmp`.
- The subprocess fallback (non-Docker) does not prevent network calls -- this is a known residual risk, accepted for developer workstation use. Docker mode is the production-recommended configuration for security-sensitive environments, and is surfaced as a recommendation in the documentation.

#### Risk 5 -- Token Budget Overflow
**Probability:** M | **Impact:** M | **Residual:** L

A project with many large upstream dependencies could produce context that exceeds a model's context window, causing a `400 Bad Request` from Together AI.

**Mitigations:**
- `ContextAssembler` enforces a hard character budget before constructing the message list: `(context_window_tokens - 4096) × 4` chars. It never constructs a request that would exceed this limit.
- Truncation is deterministic: first 8,000 + last 2,000 chars per dep output, divided equally if even that would exceed the budget. The model always receives a coherent partial context rather than a hard error.
- The `400 Bad Request` case is handled in the error matrix: it raises `ModelGatewayError` immediately (no retry), which surfaces the error to the user with the task name. This is a code bug (budget calculation failed), not a transient failure.

#### Risk 6 -- Disk Space Exhaustion
**Probability:** L | **Impact:** M | **Residual:** L

Large projects (50+ modules, extensive documentation tasks) could produce workspace output that fills the user's disk, causing mid-generation failures.

**Mitigations:**
- `WorkspaceError` is caught at every file write. The error surfaces immediately with a clear message pointing to the workspace path.
- Task `output_content` is stored in SQLite (typically <500 KB per task) and also written to disk. The SQLite copy is the canonical source for context injection; disk files are the output artifacts.
- Users may pass `prod-factory init --workspace-path <dir>` to direct workspace storage to a larger disk. This is stored in the project record and respected by all subsequent commands. The path is displayed in `prod-factory status` for easy reference.
- A pre-generation disk space check warns the user if available space on the workspace volume is less than `estimated_tasks * 2MB` (conservative estimate).

#### Risk 7 -- Python Version Incompatibility on User Machines
**Probability:** M | **Impact:** L | **Residual:** L

Some users may have Python 3.10 or 3.11 and attempt to install the tool, encountering syntax errors or missing stdlib features (`tomllib` is 3.11+, `asyncio` improvements are 3.12+).

**Mitigations:**
- `pyproject.toml` declares `requires-python = ">=3.12"`. pip enforces this at install time with a clear error: `Requires Python >=3.12`.
- The quickstart documentation prominently states the Python 3.12 requirement in the first setup step.
- `pipx install prod-factory` respects `requires-python` and will also fail clearly on incompatible Python versions.

#### Risk 8 -- Together AI Service Outage
**Probability:** L | **Impact:** H | **Residual:** M

Together AI experiences a full or partial service outage during a multi-hour generation run.

**Mitigations:**
- The pause/resume system allows a generation run to be paused when an outage is detected, and resumed when service is restored -- no work is lost.
- Crash recovery means an unexpected process exit (e.g. user kills the CLI on outage) is automatically recovered on the next `generate` invocation.
- `ModelGateway.ping()` at startup detects a complete outage before any generation begins. Partial outages (specific models unavailable) are handled by the fallback tier system.
- The JSONL event log provides a full audit trail of what was completed before the outage, allowing manual inspection of which tasks remain if the user needs to assess project state.
- Residual risk: an outage that outlasts all retry windows on all model tiers will leave tasks in `FAILED` state. The user is prompted for manual action (retry, skip, abort). This is the intended degradation path.

---

### Definition of Done (Project-Level)

The `prod-factory` v1.0.0 project is done when all of the following are true simultaneously:

- [ ] All 6 phases of this implementation plan are executed and verified
- [ ] All 7 sprint done-definitions are satisfied
- [ ] All 7 go-live criteria are met
- [ ] The deployment checklist is fully checked
- [ ] No open P0 or P1 issues in GitHub Issues
- [ ] The implementation plan document itself is reviewed by at least one engineer not involved in writing it, and any discrepancies between the plan and the implementation are resolved
