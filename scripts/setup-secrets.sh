#!/bin/bash
set -e

REGION=${1:-eu-west-2}

echo "Setting up AWS Secrets Manager secret"
echo "Region: $REGION"
echo ""

# Check if .env file exists
if [ ! -f .env ]; then
    echo "Error: .env file not found in current directory"
    echo "Please create a .env file with your credentials first"
    exit 1
fi

# Load .env
echo "Loading credentials from .env file..."
set -a
source .env
set +a

# Validate required environment variables
REQUIRED_VARS=(
    "CLOUDFLARE_ACCOUNT_ID"
    "CLOUDFLARE_API_TOKEN"
    "OPENAI_API_KEY"
    "S3_ENDPOINT"
    "S3_ACCESS_KEY_ID"
    "S3_SECRET_ACCESS_KEY"
)

for var in "${REQUIRED_VARS[@]}"; do
    if [ -z "${!var}" ]; then
        echo "Error: Required environment variable $var is not set in .env"
        exit 1
    fi
done

# Validate S3_BUCKET_NAME and S3_PUBLIC_URL are set
if [ -z "$S3_BUCKET_NAME" ]; then
    echo "Error: S3_BUCKET_NAME is not set in .env"
    exit 1
fi

if [ -z "$S3_PUBLIC_URL" ]; then
    echo "Error: S3_PUBLIC_URL is not set in .env"
    exit 1
fi

# Generate API_KEY if not set
if [ -z "$API_KEY" ]; then
    echo "API_KEY not set in .env, generating a random one..."
    API_KEY=$(openssl rand -hex 32)
    echo "Generated API_KEY: $API_KEY"
    echo ""
    echo "Add this to your .env file:"
    echo "API_KEY=$API_KEY"
    echo ""
fi

# Create JSON secret
echo "Creating secrets JSON..."
SECRET_JSON=$(cat <<EOF
{
  "CLOUDFLARE_ACCOUNT_ID": "$CLOUDFLARE_ACCOUNT_ID",
  "CLOUDFLARE_API_TOKEN": "$CLOUDFLARE_API_TOKEN",
  "OPENAI_API_KEY": "$OPENAI_API_KEY",
  "OPENAI_BASE_URL": "${OPENAI_BASE_URL:-}",
  "S3_ENDPOINT": "$S3_ENDPOINT",
  "S3_ACCESS_KEY_ID": "$S3_ACCESS_KEY_ID",
  "S3_SECRET_ACCESS_KEY": "$S3_SECRET_ACCESS_KEY",
  "S3_BUCKET_NAME": "$S3_BUCKET_NAME",
  "S3_PUBLIC_URL": "$S3_PUBLIC_URL",
  "API_KEY": "$API_KEY"
}
EOF
)

# Create or update secret
SECRET_NAME="podcast-adblocker"
echo "Processing secret: $SECRET_NAME"

if aws secretsmanager describe-secret --secret-id "$SECRET_NAME" --region "$REGION" >/dev/null 2>&1; then
    echo "Secret exists, updating..."
    aws secretsmanager update-secret \
        --secret-id "$SECRET_NAME" \
        --secret-string "$SECRET_JSON" \
        --region "$REGION" >/dev/null
    echo "✓ Secret updated successfully"
else
    echo "Creating new secret..."
    aws secretsmanager create-secret \
        --name "$SECRET_NAME" \
        --description "Credentials for Podcast Adblocker" \
        --secret-string "$SECRET_JSON" \
        --region "$REGION" >/dev/null
    echo "✓ Secret created successfully"
fi

# Get secret ARN
SECRET_ARN=$(aws secretsmanager describe-secret --secret-id "$SECRET_NAME" --region "$REGION" --query ARN --output text)

echo ""
echo "============================================"
echo "Secret ARN: $SECRET_ARN"
echo "============================================"
echo ""
echo "Next steps:"
echo "1. Update samconfig.toml parameter_overrides with:"
echo "   parameter_overrides = \"SecretsArn=$SECRET_ARN\""
echo ""
echo "2. Deploy the SAM stack:"
echo "   mise run sam:deploy"
echo ""
