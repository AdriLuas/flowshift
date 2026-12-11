#!/bin/bash
# Run FlowShift (stdlib only, Python 3.10+).
#   ./run.sh
# then open http://localhost:8002
cd "$(dirname "$0")"
exec python3 app.py
