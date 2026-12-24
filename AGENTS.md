# lamproom.github.io

Source of the Lamproom docs site. `docs/` is generated: never edit it by hand.

- Wrong or missing text on a page: fix the app's own README or
  `packaging/examples` in its repo, push that, then `make deploy` here.
- New app: add it to `site.toml` (and its config source to `CONFIG_SRC` in
  `tools/check.py`), run `make help`, `python3 tools/link.py`, then `make deploy`.
- After a release is installed, `make help` then `make deploy`.
- `make check` fails on an undocumented config key: document the key in that
  app's README or example config. Add to `data/not-config.toml` only a struct
  that holds no user-written key, with the reason.
- Commits are atomic conventional commits on `main`; the pre-push hook runs
  `make check`.
