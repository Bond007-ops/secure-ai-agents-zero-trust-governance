#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
cd "$ROOT"
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
git archive HEAD:agents/hello_agent | tar -x -C "$build"
python3 "$ROOT/scripts/gateway_trust.py" "$build"
(
  cd "$build"
  git init --quiet
  git add app __init__.py pyproject.toml requirements.txt uv.lock agents-cli-manifest.yaml Dockerfile .dockerignore .gcloudignore
  # This separate, disposable index is used by Agents CLI for packaging only.
  git add --force gateway-trust/*.crt
  agents-cli deploy --project="$PROJECT_ID" --region="$REGION" --agent-identity --no-confirm-project
)
python3 "$ROOT/scripts/registry.py" agent
