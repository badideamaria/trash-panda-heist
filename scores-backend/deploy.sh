#!/bin/bash
# Creates or updates the Top 10 backend in Maria's own AWS account. Safe to run again.
# Prints the address the game talks to. The signing secret stays inside the Lambda and never goes in git.
set -euo pipefail

export AWS_PROFILE=family-maria
export AWS_REGION=us-east-2
export AWS_PAGER=""

NAME=trash-panda-heist-scores
TAGS_KV="Key=project,Value=trash-panda-heist Key=owner,Value=Maria"
ORIGINS="https://badideamaria.github.io,http://localhost:8774"
HERE="$(cd "$(dirname "$0")" && pwd)"
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
TABLE_ARN="arn:aws:dynamodb:$AWS_REGION:$ACCOUNT:table/$NAME"
LOG_GROUP="/aws/lambda/$NAME"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

echo "== table"
if ! aws dynamodb describe-table --table-name "$NAME" >/dev/null 2>&1; then
  # The throughput cap means a flood gets slowed down instead of turning into a bill.
  aws dynamodb create-table --table-name "$NAME" \
    --attribute-definitions AttributeName=pk,AttributeType=S AttributeName=sk,AttributeType=S \
    --key-schema AttributeName=pk,KeyType=HASH AttributeName=sk,KeyType=RANGE \
    --billing-mode PAY_PER_REQUEST \
    --on-demand-throughput MaxReadRequestUnits=100,MaxWriteRequestUnits=50 \
    --tags $TAGS_KV >/dev/null
  aws dynamodb wait table-exists --table-name "$NAME"
fi
aws dynamodb update-time-to-live --table-name "$NAME" \
  --time-to-live-specification Enabled=true,AttributeName=expires >/dev/null 2>&1 || true

echo "== log group, kept 7 days"
aws logs create-log-group --log-group-name "$LOG_GROUP" --tags project=trash-panda-heist,owner=Maria 2>/dev/null || true
aws logs put-retention-policy --log-group-name "$LOG_GROUP" --retention-in-days 7

echo "== role, allowed to touch only this table and its own logs"
ROLE="$NAME-role"
if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" --tags $TAGS_KV \
    --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  NEW_ROLE=1
fi
cat > "$WORK/policy.json" <<EOF
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["dynamodb:Query","dynamodb:PutItem","dynamodb:UpdateItem","dynamodb:DeleteItem"],"Resource":"$TABLE_ARN"},
 {"Effect":"Allow","Action":["logs:CreateLogStream","logs:PutLogEvents"],"Resource":"arn:aws:logs:$AWS_REGION:$ACCOUNT:log-group:$LOG_GROUP:*"}
]}
EOF
aws iam put-role-policy --role-name "$ROLE" --policy-name "$NAME" --policy-document "file://$WORK/policy.json"
ROLE_ARN="arn:aws:iam::$ACCOUNT:role/$ROLE"

echo "== function"
(cd "$HERE" && zip -q "$WORK/code.zip" handler.py)
EXISTING_SECRET=$(aws lambda get-function-configuration --function-name "$NAME" --query 'Environment.Variables.RUN_SECRET' --output text 2>/dev/null || true)
ORIGINS="$ORIGINS" EXISTING_SECRET="$EXISTING_SECRET" NAME="$NAME" python3 - > "$WORK/env.json" <<'PY'
import json, os, secrets
s = os.environ.get("EXISTING_SECRET", "")
if not s or s == "None":
    s = secrets.token_hex(32)
print(json.dumps({"Variables": {"TABLE_NAME": os.environ["NAME"], "ALLOWED_ORIGINS": os.environ["ORIGINS"], "RUN_SECRET": s}}))
PY
chmod 600 "$WORK/env.json"
if aws lambda get-function --function-name "$NAME" >/dev/null 2>&1; then
  aws lambda update-function-code --function-name "$NAME" --zip-file "fileb://$WORK/code.zip" >/dev/null
  aws lambda wait function-updated --function-name "$NAME"
  aws lambda update-function-configuration --function-name "$NAME" --environment "file://$WORK/env.json" >/dev/null
else
  # A brand-new role takes a few seconds to become usable.
  if [ "${NEW_ROLE:-0}" = 1 ]; then echo "   waiting for the new role"; sleep 12; fi
  aws lambda create-function --function-name "$NAME" --runtime python3.12 --architectures arm64 \
    --handler handler.lambda_handler --role "$ROLE_ARN" --zip-file "fileb://$WORK/code.zip" \
    --timeout 5 --memory-size 128 --environment "file://$WORK/env.json" \
    --tags project=trash-panda-heist,owner=Maria >/dev/null
fi
aws lambda wait function-updated --function-name "$NAME"
# At most this many running at once, so a flood can't run up a bill.
aws lambda put-function-concurrency --function-name "$NAME" --reserved-concurrent-executions 5 >/dev/null

echo "== public address"
ORIGINS_JSON=$(ORIGINS="$ORIGINS" python3 -c 'import json,os; print(json.dumps(os.environ["ORIGINS"].split(",")))')
CORS="{\"AllowOrigins\":$ORIGINS_JSON,\"AllowMethods\":[\"GET\",\"POST\"],\"AllowHeaders\":[\"content-type\"],\"MaxAge\":300}"
if aws lambda get-function-url-config --function-name "$NAME" >/dev/null 2>&1; then
  aws lambda update-function-url-config --function-name "$NAME" --auth-type NONE --cors "$CORS" >/dev/null
else
  aws lambda create-function-url-config --function-name "$NAME" --auth-type NONE --cors "$CORS" >/dev/null
fi
aws lambda add-permission --function-name "$NAME" --statement-id PublicUrl \
  --action lambda:InvokeFunctionUrl --principal '*' --function-url-auth-type NONE >/dev/null 2>&1 || true
aws lambda add-permission --function-name "$NAME" --statement-id PublicUrlInvoke \
  --action lambda:InvokeFunction --principal '*' --invoked-via-function-url >/dev/null 2>&1 || true
aws lambda get-function-url-config --function-name "$NAME" --query FunctionUrl --output text
