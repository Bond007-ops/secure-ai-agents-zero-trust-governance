#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
python3 "$ROOT/scripts/access.py"
bash "$ROOT/scripts/apply.sh" access
python3 "$ROOT/scripts/check_policies.py" access
