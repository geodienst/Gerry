# Run from the repository root after activating .venv and running pnpm install.
# Every recipe is one command without shell tools, so it runs the same under
# cmd.exe and sh on Windows.

PY ?= python
export PYTHONUTF8 := 1

.PHONY: all download join metrics export house-2026 results-2026 test test-py test-js lint lint-py lint-js typecheck build serve check-site

all: download join metrics export house-2026 results-2026

download:
	$(PY) pipeline/01_download.py

join:
	$(PY) pipeline/02_join.py

metrics:
	$(PY) pipeline/03_metrics.py

export:
	$(PY) pipeline/04_export.py

# The House election of November 3, 2026 from one Wikipedia revision, added to results.json after export
house-2026:
	$(PY) pipeline/05_house_2026.py

# The House election of 2026 against the maps, from the seats won per state of house-2026
results-2026:
	$(PY) pipeline/06_results_2026.py

test: test-py test-js

test-py:
	$(PY) -m pytest

test-js:
	pnpm test

# ruff for the Python, eslint for the JavaScript, the compiler for the TypeScript
lint: lint-py lint-js typecheck

lint-py:
	$(PY) -m ruff check .

lint-js:
	pnpm lint

typecheck:
	pnpm typecheck

# Writes the static site to dist/
build:
	pnpm build

# Serves dist/ (run make build first) on http://127.0.0.1:8000/
serve:
	$(PY) -m http.server 8000 --bind 127.0.0.1 --directory dist

# Browser checks of dist/ in headless Edge or Chrome (run make build first)
check-site:
	node tools/check_site.mjs
