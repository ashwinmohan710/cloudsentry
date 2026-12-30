#!/bin/bash
# Runs on the EC2 host, sent by the Deploy workflow through Systems Manager.
set -euo pipefail
REPO="$1"
SHA="$2"
REGION="$3"

cloud-init status --wait >/dev/null
mkdir -p /opt/cloudsentry
cd /opt/cloudsentry
curl -fsSL "https://raw.githubusercontent.com/$REPO/$SHA/deploy/compose.aws.yml" -o compose.yml

ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REGISTRY="$ACCOUNT.dkr.ecr.$REGION.amazonaws.com"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY"

# The database password is generated once on the host and never leaves it.
[ -f db_password ] || (umask 077; head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n' > db_password)
DB_PASSWORD=$(cat db_password)

umask 077
cat > .env <<ENV
IMAGE=$REGISTRY/cloudsentry:$SHA
AWS_REGION=$REGION
DB_PASSWORD=$DB_PASSWORD
ALERT_TOPIC_ARN=arn:aws:sns:$REGION:$ACCOUNT:cloudsentry-alerts
CHAOS_ENABLED=false
ENV

docker compose pull --quiet
docker compose up -d --wait --wait-timeout 300 --remove-orphans
docker image prune -af
docker compose ps
free -m
