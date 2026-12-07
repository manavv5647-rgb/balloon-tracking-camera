#!/bin/sh
# One-time setup: makes a private Python environment in .venv and installs everything.
set -e
cd "$(dirname "$0")"

PY=""
for candidate in python3.12 python3.13 python3.11 /opt/homebrew/bin/python3.12; do
  if command -v "$candidate" >/dev/null 2>&1; then PY="$candidate"; break; fi
done
if [ -z "$PY" ]; then
  echo "Python 3.12 is needed. Install it with:  brew install python@3.12"
  exit 1
fi

echo "Using $($PY --version)"
"$PY" -m venv .venv
.venv/bin/pip install --upgrade pip --quiet
echo "Installing packages (this downloads about 1 GB the first time)..."
.venv/bin/pip install -r requirements.txt --quiet
echo
echo "Setup finished. Try the simulator with:  ./run.sh sim"
