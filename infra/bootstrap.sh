#!/bin/bash
# One-time account setup and provisioning, run from AWS CloudShell:
#   bash bootstrap.sh you@example.com
# Creates the Terraform state bucket, the GitHub OIDC provider and cost budgets,
# then applies the Terraform for CloudSentry and TurnaroundOS.
set -euo pipefail
EMAIL="$1"
REGION=us-east-2
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
BUCKET="tfstate-$ACCOUNT-$REGION"

aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null || aws s3api create-bucket --bucket "$BUCKET" \
  --region "$REGION" --create-bucket-configuration LocationConstraint="$REGION" >/dev/null
aws s3api put-bucket-versioning --bucket "$BUCKET" --versioning-configuration Status=Enabled
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

aws iam get-open-id-connect-provider --open-id-connect-provider-arn \
  "arn:aws:iam::$ACCOUNT:oidc-provider/token.actions.githubusercontent.com" >/dev/null 2>&1 ||
  aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com \
    --client-id-list sts.amazonaws.com --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 >/dev/null

budget() { # name, limit, include credits, threshold, threshold type
  aws budgets describe-budget --account-id "$ACCOUNT" --budget-name "$1" >/dev/null 2>&1 && return 0
  aws budgets create-budget --account-id "$ACCOUNT" \
    --budget "{\"BudgetName\":\"$1\",\"BudgetLimit\":{\"Amount\":\"$2\",\"Unit\":\"USD\"},\"TimeUnit\":\"MONTHLY\",\"BudgetType\":\"COST\",\"CostTypes\":{\"IncludeCredit\":$3}}" \
    --notifications-with-subscribers "[{\"Notification\":{\"NotificationType\":\"ACTUAL\",\"ComparisonOperator\":\"GREATER_THAN\",\"Threshold\":$4,\"ThresholdType\":\"$5\"},\"Subscribers\":[{\"SubscriptionType\":\"EMAIL\",\"Address\":\"$EMAIL\"}]}]"
}
budget monthly-credit-burn 30 false 100 PERCENTAGE || echo "BUDGET FAILED monthly-credit-burn"
budget real-money-charges 1 true 0.01 ABSOLUTE_VALUE || echo "BUDGET FAILED real-money-charges"

mkdir -p /tmp/tf /tmp/src
[ -x /tmp/tf/terraform ] || { curl -fsSL -o /tmp/tf/tf.zip https://releases.hashicorp.com/terraform/1.10.5/terraform_1.10.5_linux_amd64.zip && unzip -oq /tmp/tf/tf.zip -d /tmp/tf; }
export TF_PLUGIN_CACHE_DIR=/tmp/tf/plugins
mkdir -p "$TF_PLUGIN_CACHE_DIR"

for app in cloudsentry turnaroundos; do
  rm -rf "/tmp/src/$app"
  git clone -q "https://github.com/ashwinmohan710/$app.git" "/tmp/src/$app"
  cd "/tmp/src/$app/infra/terraform"
  export TF_DATA_DIR="/tmp/tf/data-$app"
  /tmp/tf/terraform init -input=false -no-color -backend-config="bucket=$BUCKET" \
    -backend-config="key=$app/terraform.tfstate" -backend-config="region=$REGION" >/dev/null
  /tmp/tf/terraform apply -input=false -auto-approve -no-color | grep -E 'Error|error|Apply complete|=|with |on ' | grep -vE '^\s+[+~]' | tail -30
  echo "== $app outputs"
  /tmp/tf/terraform output -no-color
  [ "$app" = turnaroundos ] && aws s3 ls | grep turnaroundos-events
done
echo BOOTSTRAP-DONE
