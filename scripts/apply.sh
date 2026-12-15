#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
stage=${1:?Supply a deployment stage}
cd "$ROOT/terraform"
case "$stage" in
  base|access|content) ;;
  *) exit 2 ;;
esac
current=$(terraform output -raw phase 2>/dev/null || true)
case "$current:$stage" in
  :base|base:base|base:access|access:access|access:content|content:content) ;;
  *) echo "Refusing a skipped phase or policy downgrade" >&2; exit 3 ;;
esac
export TF_VAR_project_id="$PROJECT_ID" TF_VAR_project_number="$PROJECT_NUMBER"
export TF_VAR_organization_id="$ORGANIZATION_ID" TF_VAR_region="$REGION" TF_VAR_stage="$stage"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/plan"; rmdir "$tmp"' EXIT
terraform plan -lock-timeout=600s -input=false -out="$tmp/plan"
terraform show -json "$tmp/plan" | jq -e 'all(.resource_changes[]?; (.change.actions | index("delete")) == null)' >/dev/null || {
  echo "Unexpected resource deletion. Review the plan." >&2; exit 4
}
terraform apply -lock-timeout=600s -input=false "$tmp/plan"
