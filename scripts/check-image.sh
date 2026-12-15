#!/usr/bin/env bash
# Use a local tag and an isolated build context from the Git index.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive "$(git write-tree):agents/hello_agent" | tar -xf - -C "$tmp"
docker build -t governed-probe:local "$tmp"
docker run --rm --network none -e GOOGLE_CLOUD_PROJECT=test-project -e LOCATION=us-central1 \
  governed-probe:local python -c 'import os
assert os.geteuid() != 0
import app.main as m
assert m.root_agent.name == "hello_world_agent"
print("Non-root agent import passed.")'
