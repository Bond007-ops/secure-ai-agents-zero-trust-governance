#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
cd "$ROOT/mcp-servers/sample-tool"
# This educational setup routes an intentionally unauthenticated demo origin
# through a governed egress path. Do not put customer data behind this origin.
gcloud run deploy "$TOOL_NAME" --project="$PROJECT_ID" --region="$REGION" --source=. \
  --memory=4Gi --cpu=1 --min-instances=1 --max-instances=10 --concurrency=8 \
  --allow-unauthenticated --no-cpu-throttling --port=8080 --quiet \
  --service-account="$PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --update-env-vars=AGENT_VERSION=0.1.0
python3 "$ROOT/scripts/registry.py" tool
