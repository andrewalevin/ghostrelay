#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

python -m pip install --upgrade build twine

rm -rf build dist *.egg-info

python -m build

python -m twine check dist/*

python -m twine upload dist/*