<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Lamproom/brand/main/headers/lamproom-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/Lamproom/brand/main/headers/lamproom-light.png">
    <img alt="Lamproom" src="https://raw.githubusercontent.com/Lamproom/brand/main/headers/lamproom-dark.png" width="100%">
  </picture>
</p>

The source of [lamproom.github.io](https://lamproom.github.io): one page per
Lamproom app with its setup, every command and every config key.

Nothing here is written by hand twice. Each app's page is its own README,
then its full `--help` and the files in its `packaging/examples`, so the
site says what the repos say. `make check` keeps that honest: it fails when
an app's code reads a config key its docs never name, when a link or image
on the site is broken, when a README lost its docs line, or when the
captured `--help` is from an older release than the one installed.

## Working on it

It builds on the machine that has every app repo checked out in `~/Sites`
and the suite installed from [pkgbuilds](https://github.com/Lamproom/pkgbuilds).

```sh
make build    # render docs/ from the app repos
make help     # recapture each app's --help, after installing a release
make check    # what the pre-push hook runs
make deploy   # rebuild, commit docs/ if it changed, push (Pages serves docs/ on main)
```

`site.toml` lists the pages. `data/not-config.toml` names the few structs
the config audit finds that hold no key a person writes, each with why.
`tools/link.py` puts the docs line under each README's hero.

Turn the hook on in a fresh clone with `git config core.hooksPath .githooks`.
Building needs [uv](https://docs.astral.sh/uv/), which fetches the Markdown
renderer (markdown-it-py) the first time.

## License

[MIT](LICENSE). The marks, colours and fonts come from
[Lamproom/brand](https://github.com/Lamproom/brand); the fonts are IBM Plex
under the SIL Open Font License.
