#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
cd "$ROOT/agents/hello_agent"
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git init --quiet
  git add app __init__.py pyproject.toml requirements.txt uv.lock agents-cli-manifest.yaml Dockerfile
fi
agents-cli deploy --project="$PROJECT_ID" --region="$REGION" --agent-identity --no-confirm-project
python3 "$ROOT/scripts/registry.py" agent
