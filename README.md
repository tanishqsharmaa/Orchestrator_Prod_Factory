# prod-factory

> AI-driven software generation engine — orchestrates specialized LLM agents to produce production-ready codebases.

## Development Setup

### Prerequisites

- Python 3.12+
- Git

### Install

```bash
# Clone the repository
git clone https://github.com/prod-factory/prod-factory.git
cd prod-factory

# Install in editable mode with all dev and test dependencies
pip install -e ".[dev,test]"

# Verify installation
prod-factory --help
```

### Database Setup

```bash
# Apply all database migrations
alembic upgrade head
```

### Running Checks

```bash
# Lint
make lint

# Type check
make type-check

# Tests
make test

# Tests with coverage
make test-cov
```

### Pre-commit Hooks

```bash
pre-commit install
```

## Project Structure

```
prod_factory/
├── cli/            # Typer CLI commands and Rich output renderers
├── orchestrator/   # Pipeline engine, DAG scheduler, state machine, retry controller
├── agents/         # Agent harness, prompt templates, context assembler
├── gateway/        # Model gateway, router, rate limiter, model registry
├── verification/   # Python/JS verifiers, sandbox executor
├── persistence/    # SQLAlchemy ORM models, repositories, event logger
├── config/         # AppSettings (pydantic-settings), ConfigManager
├── domain/         # Pydantic domain models shared across layers
└── exceptions.py   # Custom exception hierarchy
```

## Contributing

See [CHANGELOG.md](CHANGELOG.md) for version history and [docs/](docs/) for full documentation.

## License

MIT
