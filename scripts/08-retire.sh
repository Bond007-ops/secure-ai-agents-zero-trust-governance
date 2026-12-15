#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
python3 "$ROOT/scripts/retire.py" "$@"
