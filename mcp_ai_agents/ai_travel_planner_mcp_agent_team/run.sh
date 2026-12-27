#!/usr/bin/env bash
# One-command launcher: creates a project venv, installs deps, starts the app.
# Usage: ./run.sh
# Choose Demo or Full MCP + Ollama in the sidebar after the app opens.
set -euo pipefail
cd "$(dirname "$0")"

python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q --upgrade pip
pip install -r requirements.txt

export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
echo "Starting Trip Studio at http://localhost:8501"
exec streamlit run app.py --server.address 0.0.0.0 --server.port 8501
