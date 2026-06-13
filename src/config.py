import os


def get_config() -> dict[str, str]:
    return {
        "OPENAI_API_KEY": os.environ["OPENAI_API_KEY"],
        "OPENAI_BASE_URL": os.environ.get("OPENAI_BASE_URL", ""),
        "LLM_MODEL": os.environ["LLM_MODEL"],
        "CF_ACCOUNT_ID": os.environ["CF_ACCOUNT_ID"],
        "CF_API_TOKEN": os.environ["CF_API_TOKEN"],
        "S3_ENDPOINT": os.environ["S3_ENDPOINT"],
        "S3_ACCESS_KEY_ID": os.environ["S3_ACCESS_KEY_ID"],
        "S3_SECRET_ACCESS_KEY": os.environ["S3_SECRET_ACCESS_KEY"],
        "S3_BUCKET_NAME": os.environ["S3_BUCKET_NAME"],
        "S3_PUBLIC_URL": os.environ["S3_PUBLIC_URL"],
    }
