#!/bin/bash
# Usage: ./scripts/publish2pypi.sh <pypi|testpypi>
# Builds the PyPI description from index.ipynb, uploads, then restores readme.ipynb as the README source.
set -euo pipefail

# Portable in-place edit: `sed -i.bak` works with both GNU sed (Linux) and BSD sed (macOS)
set_readme_nb() {
  sed -i.bak "s/readme_nb = '$1'/readme_nb = '$2'/" pyproject.toml
  rm -f pyproject.toml.bak
}

restore() {
  set_readme_nb index.ipynb readme.ipynb
  nbdev-readme
}

set_readme_nb readme.ipynb index.ipynb
trap restore EXIT
nbdev-readme
nbdev-pypi --repository "$1"
