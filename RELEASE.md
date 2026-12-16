# How to make a release

Use Python 3.11 or newer for all release steps (fastship needs it; the package itself still supports 3.9+).

## 1. Bump the version and update the release notes

Run the following. Use `<part>` = 0, 1, 2 for major, minor or patch depending on the release. For example if the version is 1.5.2 then the major version is 1, the minor version is 5, and the patch version is 2. Without `--part`, `ship-bump` bumps the patch version. See https://ship.fast.ai/api/config.html for more details.

```
ship-bump --part <part>
```

Then document the release notes in `CHANGELOG.md`.

## 2. Open a PR and merge it

Create a PR with the version bump and release notes, and merge it into `master` once it's approved.

## 3. Tag the release

Check out the merged `master` and run:

```
ship-gh --no-changelog --no-editor
```

It tags the commit as `X.Y.Z` (for example `0.6.0`, with no `v` prefix) and creates the entry on the [release page](https://github.com/thinkingmachines/geowrangler/releases), titled `vX.Y.Z`, with the latest `CHANGELOG.md` section as its notes.
- It needs a GitHub token with write access to the repository, read from `$FASTSHIP_TOKEN`, a `token` file in the repo root, or `$GITHUB_TOKEN`.
- `--no-changelog` keeps the hand-written `CHANGELOG.md`. fastship's generated changelog needs a `<!-- do not remove -->` marker, groups labelled issues under "Breaking Changes", "New Features" and "Bug Fixes", and is not used here.
- Don't use `ship-release`: it pushes release and version-bump commits straight to `master`, which branch protection blocks.

## 4. Publish to PyPI

You will need to have an API token for [PyPi](https://pypi.org/) (or [TestPyPi](https://test.pypi.org/)). Ask the current project owners for access. 

Set your `~/.pypirc` file as follows (or point `$PYPIRC` at another file, or set `UV_PUBLISH_TOKEN`).
```
[pypi]
username = __token__
password = <PyPI token>

[testpypi]
username = __token__
password = <TestPyPI token>
```
From the tagged commit, with a clean working tree, run the following to publish to PyPi (or TestPypi). 
The `<REPOSITORY>` value is either `pypi` or `testpypi`.
```
./scripts/publish2pypi.sh <REPOSITORY>
```
The script uses `notebooks/index.ipynb` for the PyPI description, then builds and uploads with `ship-pypi` (`uv build` and `uv publish`).
Each version can only be uploaded once, to PyPI and TestPyPI alike.

## 5. Check the release

Confirm the new version appears at https://pypi.org/project/geowrangler/.
