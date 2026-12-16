# How to make a release

## Before you start

Run every release step from a development environment set up as described in [DEVELOPMENT.md](DEVELOPMENT.md), with **Python 3.11 or newer** and `pip install -e ".[dev]"`.

The release tooling (nbdev 3.3.38 or newer, the version the docs deploy uses) reads its settings from the `[tool.nbdev]` section of `pyproject.toml` and requires Python 3.11+. On older Python versions, pip quietly installs an older nbdev instead (on Python 3.9 that's nbdev 2), which can't read those settings, so the nbdev commands below won't work correctly.

## Bumping the version

Run the following. Use `<part>` = 0, 1, 2 for major, minor or patch depending on the release. For example if the version is 1.5.2 then the major version is 1, the minor version is 5, and the patch version is 2. See https://nbdev.fast.ai/api/release.html#bump-version for more details

```
nbdev-bump-version --part <part>
```

## Publishing

You will need to have an API token for [PyPi](https://pypi.org/) (or [TestPyPi](https://test.pypi.org/)). Ask the current project owners for access. 

Set your `~/.pypirc` file as follows.
```
[distutils]
index-servers =
    pypi
    testpypi

[pypi]
username = __token__
password = <PyPI token>

[testpypi]
username = __token__
password = <TestPyPI token>
```
Run the following to publish to PyPi (or TestPypi). 
The `<REPOSITORY>` value is either `pypi` or `testpypi`.
```
./scripts/publish2pypi.sh <REPOSITORY>
```

## Updating release notes and tagging a release

1. Document the release notes in `CHANGELOG.md`
2. Run `nbdev-release-git` to create entries for the [release page](https://github.com/thinkingmachines/geowrangler/tags). 
    - You'll need to create a GitHub personal access token for this if you haven't already. See the [nbdev.release docs](https://nbdev.fast.ai/api/release.html#overview), under the `Setup` section, for more details.

## Submitting

Create a PR with the version bump and release notes. The release's git tag is the bare version number, `X.Y.Z` (for example `0.6.0`), matching `__version__` in `geowrangler/__init__.py`. The GitHub release itself is titled `vX.Y.Z`. `X`, `Y`, and `Z` are the major, minor and patch version numbers respectively.
