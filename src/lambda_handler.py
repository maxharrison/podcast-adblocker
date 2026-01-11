import asyncio
import json
from .main import main


def lambda_handler(event, context):
    """
    AWS Lambda handler for processing a single podcast.

    Expected event format (EventBridge-compatible):
    {
        "podcast_url": "https://example.com/podcast-feed.xml"
    }

    Returns:
    {
        "statusCode": 200,
        "body": JSON string with episode URL and podcast metadata
    }
    """
    try:
        # Extract and validate podcast URL
        podcast_url = event.get("podcast_url")

        if not podcast_url:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Missing required field: podcast_url"}),
            }

        if not isinstance(podcast_url, str) or not podcast_url.startswith("http"):
            return {
                "statusCode": 400,
                "body": json.dumps(
                    {"error": "Invalid podcast_url: must be a valid HTTP(S) URL"}
                ),
            }

        # Process the single podcast
        episode_url = asyncio.run(main(podcast_url))

        return {
            "statusCode": 200,
            "body": json.dumps(
                {
                    "message": "Podcast processed successfully",
                    "episode_url": episode_url,
                    "podcast_url": podcast_url,
                }
            ),
        }
    except Exception as e:
        print(
            f"Error processing podcast {event.get('podcast_url', 'unknown')}: {str(e)}"
        )
        return {
            "statusCode": 500,
            "body": json.dumps(
                {"error": str(e), "podcast_url": event.get("podcast_url")}
            ),
        }
