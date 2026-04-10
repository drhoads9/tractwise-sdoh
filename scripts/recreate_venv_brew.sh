#!/usr/bin/env bash
# Recreate .venv using Homebrew Python 3.12 / 3.11 (OpenSSL-linked). Run from repo root.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SELECTED=""
if command -v brew >/dev/null 2>&1; then
  for formula in python@3.12 python@3.11 python@3.10; do
    PFX="$(brew --prefix "${formula}" 2>/dev/null)" || continue
    if [[ -x "${PFX}/bin/python3" ]]; then
      SELECTED="${PFX}/bin/python3"
      break
    fi
  done
fi

if [[ -z "${SELECTED}" ]]; then
  echo "No Homebrew Python found. Install one of: brew install python@3.12" >&2
  exit 1
fi

echo "Using: $(${SELECTED} -V 2>&1)" >&2
rm -rf .venv
"${SELECTED}" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install -U pip setuptools wheel
pip install -e ".[analysis]"
python -c "import ssl; print('ssl.OPENSSL_VERSION:', ssl.OPENSSL_VERSION)"
