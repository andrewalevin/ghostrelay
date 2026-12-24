#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

rm -rf build dist *.egg-info

python -m pip install --upgrade build

python -m build

python -m pip install --force-reinstall dist/*.whl

echo "Build and installation completed."
