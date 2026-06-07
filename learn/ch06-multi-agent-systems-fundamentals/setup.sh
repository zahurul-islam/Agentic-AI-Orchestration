#!/usr/bin/env bash
# OrchestraKit · Chapter 6 — Multi Agent Systems Fundamentals — environment setup (Linux / macOS)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
#
# Creates an ISOLATED virtual environment (.venv) for THIS chapter and installs exactly the
# dependencies its practical task needs, from requirements.txt: the shared OrchestraKit package
# (editable, `-e ..`) plus this chapter's real framework and the test tools.
#
# Usage (from this chapter's folder):
#     ./setup.sh                       # create .venv and install everything
#     PYTHON=python3.12 ./setup.sh     # force a specific interpreter
#
# Then:
#     source .venv/bin/activate
#     pytest tests                       # test YOUR starter/ (red until you finish it)
#     ORK_TARGET=solution pytest tests   # run against the reference solution (green)
set -euo pipefail

CHAPTER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$CHAPTER_DIR"
CHAPTER_NAME="$(basename "$CHAPTER_DIR")"

# --- locate a suitable Python (OrchestraKit requires >= 3.12) ----------------------
PYTHON="${PYTHON:-}"
if [ -z "$PYTHON" ]; then
  for cand in python3.13 python3.12 python3 python; do
    if command -v "$cand" >/dev/null 2>&1; then PYTHON="$cand"; break; fi
  done
fi
if [ -z "${PYTHON:-}" ] || ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "ERROR: no Python interpreter found. Install Python 3.12+ and retry." >&2
  exit 1
fi

# --- enforce >= 3.12 ---------------------------------------------------------------
if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 12) else 1)'; then
  ver="$("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  echo "ERROR: $PYTHON is Python $ver, but this chapter needs Python 3.12 or newer." >&2
  echo "       Re-run with e.g.:  PYTHON=python3.12 ./setup.sh" >&2
  exit 1
fi

echo "==> $CHAPTER_NAME"
echo "==> Using $("$PYTHON" --version) ($PYTHON)"

# --- create (or reuse) the venv ----------------------------------------------------
if [ ! -d .venv ]; then
  echo "==> Creating virtual environment .venv"
  "$PYTHON" -m venv .venv
else
  echo "==> Reusing existing .venv"
fi
VENV_PY=".venv/bin/python"

# --- install dependencies ----------------------------------------------------------
echo "==> Upgrading pip"
"$VENV_PY" -m pip install --upgrade pip >/dev/null
echo "==> Installing chapter dependencies (requirements.txt)"
"$VENV_PY" -m pip install -r requirements.txt

echo ""
echo "Done. Next steps:"
echo "    source .venv/bin/activate"
echo "    pytest tests                       # test your starter/ (red -> green)"
echo "    ORK_TARGET=solution pytest tests   # run against the reference solution"
