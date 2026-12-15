#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
bash "$ROOT/scripts/apply.sh" content
python3 "$ROOT/scripts/check_policies.py" content
