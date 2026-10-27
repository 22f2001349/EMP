#!/bin/zsh
cd "$(dirname "$0")/.."
export PATH="$PWD/.local-tools/node/bin:$PATH"
source .venv/bin/activate
cd backend
python run.py
