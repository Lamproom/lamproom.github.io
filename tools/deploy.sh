#!/usr/bin/env bash
# Rebuild the site from the app repos, commit docs/ when it changed, and push.
# GitHub Pages serves docs/ from main, so the push is the deploy.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run -q tools/build.py
python3 -I tools/check.py
python3 -I tools/link.py --check
if [[ -n "$(git status --porcelain -- docs)" ]]; then
  git add docs
  git commit -q -m "docs: rebuild from the app repos"
  echo "committed the rebuild"
fi
git push -q origin main
echo "pushed; Pages serves it in a minute or two"
