#!/bin/bash
# Usage: ./scripts/publish2pypi.sh <pypi|testpypi>
# Builds the PyPI description from index.ipynb, builds and uploads with `ship-pypi` (uv build + uv publish),
# then restores readme.ipynb as the README source.
#
# Credentials: UV_PUBLISH_TOKEN if set, otherwise the password in the <pypi|testpypi> section of
# $PYPIRC (default ~/.pypirc).
set -euo pipefail

repo="${1:?Usage: $0 <pypi|testpypi>}"
case "$repo" in
  pypi) url="https://upload.pypi.org/legacy/" ;;
  testpypi) url="https://test.pypi.org/legacy/" ;;
  *) echo "Unknown repository: $repo (use pypi or testpypi)" >&2; exit 1 ;;
esac

if [ -z "${UV_PUBLISH_TOKEN:-}" ]; then
  UV_PUBLISH_TOKEN="$(python - "$repo" "${PYPIRC:-$HOME/.pypirc}" <<'EOF'
import configparser, sys
cp = configparser.ConfigParser()
cp.read(sys.argv[2], encoding="utf-8")
print(cp.get(sys.argv[1], "password", fallback="").strip())
EOF
)"
  if [ -z "$UV_PUBLISH_TOKEN" ]; then
    echo "No token: set UV_PUBLISH_TOKEN or add a [$repo] password to ${PYPIRC:-$HOME/.pypirc}" >&2
    exit 1
  fi
fi
export UV_PUBLISH_TOKEN UV_PUBLISH_URL="$url"

# Portable in-place edit: `sed -i.bak` works with both GNU sed (Linux) and BSD sed (macOS)
set_readme_nb() {
  sed -i.bak "s/readme-nb = '$1'/readme-nb = '$2'/" pyproject.toml
  rm -f pyproject.toml.bak
}

restore() {
  set_readme_nb index.ipynb readme.ipynb
  ship-readme
}

if ! grep -q "^readme-nb = 'readme.ipynb'" pyproject.toml; then
  echo "Expected readme-nb = 'readme.ipynb' in pyproject.toml; not publishing." >&2
  exit 1
fi
set_readme_nb readme.ipynb index.ipynb
trap restore EXIT
ship-readme
ship-pypi
