#!/usr/bin/env bash
set -euo pipefail
set +x
: "${PROJECT_ID:?Choose an isolated development project}"
: "${REGION:?Set the region}"
[[ "$PROJECT_ID" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ && "$REGION" =~ ^[a-z]+-[a-z]+[0-9]+$ ]] || exit 2
[[ "$(gcloud config get-value project 2>/dev/null)" == "$PROJECT_ID" ]] || { echo "Select the intended project in gcloud." >&2; exit 2; }
[[ -n "$(gcloud auth list --filter=status:ACTIVE --format='value(account)')" ]] || exit 2
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
ORGANIZATION_ID=$(gcloud projects get-ancestors "$PROJECT_ID" --format=json | jq -er '.[] | select(.type=="organization") | .id')
[[ "$PROJECT_NUMBER" =~ ^[0-9]+$ && "$ORGANIZATION_ID" =~ ^[0-9]+$ ]] || exit 2
export PROJECT_NUMBER ORGANIZATION_ID GOOGLE_CLOUD_PROJECT="$PROJECT_ID" LOCATION="$REGION"
export AGENT_NAME=hello-world-agent TOOL_NAME=agents-everywhere-sample-tool
export GOOGLE_BILLING_PROJECT="$PROJECT_ID" USER_PROJECT_OVERRIDE=true
export ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
