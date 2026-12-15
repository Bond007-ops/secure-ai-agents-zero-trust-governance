#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
python3 "$ROOT/scripts/safety.py" "${1:-both}"
