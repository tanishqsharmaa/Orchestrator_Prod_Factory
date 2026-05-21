# prod-factory — Developer Makefile
#
# Usage:
#   make lint         — run ruff check on the full codebase
#   make type-check   — run mypy --strict on prod_factory/
#   make test         — run the pytest suite
#   make test-cov     — run tests with HTML coverage report
#   make fmt          — auto-format with ruff
#   make pre-commit   — run all pre-commit hooks against all files
#   make clean        — remove build artefacts and caches
#   make release      — build sdist + wheel (requires clean git state)
#
# Windows: install GNU Make via `winget install GnuWin32.Make`
# or run individual commands directly (they're all single-line).

.PHONY: lint type-check test test-cov fmt pre-commit clean release install

# ── Install ────────────────────────────────────────────────────────────────────

install:
	pip install -e ".[dev,test]"

# ── Lint & Format ──────────────────────────────────────────────────────────────

lint:
	ruff check prod_factory/ tests/ alembic/

fmt:
	ruff check --fix prod_factory/ tests/
	ruff format prod_factory/ tests/

# ── Type check ─────────────────────────────────────────────────────────────────

type-check:
	mypy --strict prod_factory/

# ── Tests ──────────────────────────────────────────────────────────────────────

test:
	pytest -x -q

test-cov:
	pytest --cov=prod_factory --cov-report=term-missing --cov-report=html -q
	@echo "Coverage report: htmlcov/index.html"

# ── Pre-commit ─────────────────────────────────────────────────────────────────

pre-commit:
	pre-commit run --all-files

# ── Clean ──────────────────────────────────────────────────────────────────────

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	rm -rf dist/ build/ .coverage

# ── Release ────────────────────────────────────────────────────────────────────

release: lint type-check test
	@echo "Building distribution..."
	pip install --quiet build
	python -m build
	@echo "Artefacts in dist/ — upload with: twine upload dist/*"
