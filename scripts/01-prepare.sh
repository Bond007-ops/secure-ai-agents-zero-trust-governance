#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
for tool in terraform python3 jq gcloud; do command -v "$tool" >/dev/null; done
gcloud services enable compute.googleapis.com run.googleapis.com artifactregistry.googleapis.com \
  cloudbuild.googleapis.com aiplatform.googleapis.com iap.googleapis.com networkservices.googleapis.com \
  networksecurity.googleapis.com agentregistry.googleapis.com iamcredentials.googleapis.com \
  modelarmor.googleapis.com dlp.googleapis.com logging.googleapis.com --project="$PROJECT_ID"
gcloud beta services identity create --service=aiplatform.googleapis.com --project="$PROJECT_ID" --quiet
python3 -m pip install --user google-agents-cli==0.6.1
python3 -c 'import importlib.metadata as m; assert m.version("google-agents-cli") == "0.6.1"'
terraform -chdir="$ROOT/terraform" init -input=false
terraform -chdir="$ROOT/terraform" validate
