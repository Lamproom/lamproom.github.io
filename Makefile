.PHONY: build help check deploy

# Render docs/ from the app repos in ~/Sites.
build:
	uv run -q tools/build.py

# Recapture every app's --help from the installed binaries (after a release).
help:
	python3 -I tools/help.py

# The gate the pre-push hook runs: build, then every key documented, every
# link resolving, every README carrying the docs line, docs/ committed.
check: build
	python3 -I tools/check.py
	python3 -I tools/link.py --check
	python3 -I tools/committed.py

# Rebuild, commit docs/ if it changed, push; GitHub Pages serves docs/ on main.
deploy:
	tools/deploy.sh
