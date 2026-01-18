import json
import os
from functools import lru_cache

import boto3
from botocore.exceptions import ClientError


def get_dynamodb_table_name() -> str:
    """Get the DynamoDB table name from environment variable."""
    table_name = os.environ.get("DYNAMODB_TABLE_NAME")
    if not table_name:
        raise ValueError("DYNAMODB_TABLE_NAME environment variable is required")
    return table_name


@lru_cache(maxsize=1)
def get_secrets() -> dict[str, str]:
    """
    Retrieve secrets from AWS Secrets Manager or environment variables.

    Uses LRU cache to avoid repeated API calls within the same Lambda execution.
    The cache is cleared between Lambda invocations (cold starts).

    Returns:
        Dictionary containing all required credentials and configuration

    Raises:
        RuntimeError: If secrets cannot be retrieved from Secrets Manager
    """
    secrets_arn = os.environ.get("SECRETS_ARN")

    # Fallback to direct environment variables for local development
    if not secrets_arn:
        print("SECRETS_ARN not set, using environment variables for local development")
        return {
            "CLOUDFLARE_ACCOUNT_ID": os.environ["CLOUDFLARE_ACCOUNT_ID"],
            "CLOUDFLARE_API_TOKEN": os.environ["CLOUDFLARE_API_TOKEN"],
            "OPENAI_API_KEY": os.environ["OPENAI_API_KEY"],
            "OPENAI_BASE_URL": os.environ.get("OPENAI_BASE_URL", ""),
            "S3_ENDPOINT": os.environ["S3_ENDPOINT"],
            "S3_ACCESS_KEY_ID": os.environ["S3_ACCESS_KEY_ID"],
            "S3_SECRET_ACCESS_KEY": os.environ["S3_SECRET_ACCESS_KEY"],
            "S3_BUCKET_NAME": os.environ["S3_BUCKET_NAME"],
            "S3_PUBLIC_URL": os.environ["S3_PUBLIC_URL"],
        }

    # Retrieve from Secrets Manager
    try:
        session = boto3.session.Session()  # type: ignore[attr-defined]
        client = session.client(service_name="secretsmanager")

        response = client.get_secret_value(SecretId=secrets_arn)
        secret_string = response["SecretString"]
        secrets = json.loads(secret_string)

        print(f"Successfully retrieved secrets from {secrets_arn}")
        return secrets

    except ClientError as e:
        error_code = e.response["Error"]["Code"]  # type: ignore[typeddict-item]
        if error_code == "DecryptionFailureException":
            raise RuntimeError(
                "Secrets Manager can't decrypt the secret using the provided KMS key"
            ) from e
        elif error_code == "InternalServiceErrorException":
            raise RuntimeError("An error occurred on the server side") from e
        elif error_code == "InvalidParameterException":
            raise RuntimeError("Invalid parameter in request") from e
        elif error_code == "InvalidRequestException":
            raise RuntimeError("Invalid request to Secrets Manager") from e
        elif error_code == "ResourceNotFoundException":
            raise RuntimeError(f"Secret not found: {secrets_arn}") from e
        else:
            raise RuntimeError(f"Failed to retrieve secrets: {e}") from e
