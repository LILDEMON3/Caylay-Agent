export UV_CACHE_DIR ?= $(CURDIR)/.uv-cache

.PHONY: lint
lint:
	uv run --locked ruff format --check orgmap
	uv run --locked ruff check orgmap
	uv run --locked mypy
	uv run --locked lint-imports
