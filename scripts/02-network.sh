#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
bash "$ROOT/scripts/apply.sh" base
group="principalSet://agents.global.org-$ORGANIZATION_ID.system.id.goog/attribute.platformContainer/aiplatform/projects/$PROJECT_NUMBER"
for member in "$group" "serviceAccount:$PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
   "serviceAccount:service-$PROJECT_NUMBER@gcp-sa-aiplatform-re.iam.gserviceaccount.com"; do
  gcloud beta iap web add-iam-policy-binding --resource-type=agent-registry --region="$REGION" \
    --project="$PROJECT_ID" --member="$member" --role=roles/iap.egressor --quiet --format=none
done
python3 "$ROOT/scripts/register_platform.py"
for attachment in gateway-egress-na gateway-egress-services-na; do
  mode=$(gcloud compute network-attachments describe "$attachment" --region="$REGION" \
    --project="$PROJECT_ID" --format='value(connectionPreference)')
  [[ "$mode" == ACCEPT_AUTOMATIC ]] || exit 3
  printf '%s %s\n' "$attachment" "$mode"
done
