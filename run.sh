#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m pip install pytest pyyaml
python -m pytest -q
