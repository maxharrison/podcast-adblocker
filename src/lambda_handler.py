"""
AWS Lambda handler for the Podcast Adblocker.

This handler serves both HTTP requests (via Function URL) and direct invocations.
HTTP requests are routed through the FastAPI app using Mangum.
"""

from mangum import Mangum

from .api import app

# Create Mangum handler for Lambda Function URL
mangum_handler = Mangum(app, lifespan="off")


def lambda_handler(event, context):
    """
    AWS Lambda handler that routes requests appropriately.

    For HTTP requests (from Function URL or API Gateway):
        Routes to FastAPI app via Mangum

    For direct invocations:
        - action: "process_all" - Process all subscribed podcasts (EventBridge hourly)
        - podcast_url: "<url>" - Process a single podcast (legacy support)
    """
    # Check if this is an HTTP request (Function URL or API Gateway)
    # These have specific keys that identify them as HTTP events
    if "requestContext" in event and (
        "http" in event.get("requestContext", {})  # Function URL format
        or "httpMethod" in event.get("requestContext", {})  # API Gateway format
    ):
        return mangum_handler(event, context)

    # Handle "process_all" action from EventBridge
    if event.get("action") == "process_all":
        return _process_all_podcasts()

    # Legacy support: direct invocation with podcast_url
    if "podcast_url" in event:
        return _process_single_podcast(event.get("podcast_url"))

    # Unknown event format
    return {
        "statusCode": 400,
        "body": '{"error": "Unknown event format. Use HTTP requests, action: process_all, or provide podcast_url."}',
    }


def _process_all_podcasts():
    """Process all subscribed podcasts from DynamoDB."""
    import asyncio
    import json

    from .api import DynamoDBClient
    from .main import main as process_podcast

    try:
        db = DynamoDBClient()

        # Get all subscriptions (feed URLs)
        subscriptions = db.get_all_subscriptions()

        # Also get already-registered podcasts (they have feed_url stored)
        podcasts = db.get_all_podcasts()

        # Combine unique feed URLs
        feed_urls: set[str] = set()
        for sub in subscriptions:
            if sub.get("feed_url"):
                feed_urls.add(sub["feed_url"])
        for podcast in podcasts:
            if podcast.get("feed_url"):
                feed_urls.add(podcast["feed_url"])

        if not feed_urls:
            return {
                "statusCode": 200,
                "body": json.dumps(
                    {
                        "message": "No podcasts to process",
                        "processed": 0,
                        "succeeded": 0,
                        "failed": 0,
                    }
                ),
            }

        results = []
        succeeded = 0
        failed = 0

        # Process each podcast sequentially
        for feed_url in feed_urls:
            try:
                print(f"Processing podcast: {feed_url}")
                episode_url = asyncio.run(process_podcast(feed_url))
                results.append(
                    {
                        "feed_url": feed_url,
                        "status": "success",
                        "episode_url": episode_url,
                    }
                )
                succeeded += 1
            except Exception as e:
                print(f"Error processing {feed_url}: {e}")
                results.append(
                    {
                        "feed_url": feed_url,
                        "status": "error",
                        "error": str(e),
                    }
                )
                failed += 1

        return {
            "statusCode": 200,
            "body": json.dumps(
                {
                    "message": f"Processed {len(feed_urls)} podcasts",
                    "processed": len(feed_urls),
                    "succeeded": succeeded,
                    "failed": failed,
                    "results": results,
                }
            ),
        }

    except Exception as e:
        print(f"Error in process_all: {e}")
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)}),
        }


def _process_single_podcast(podcast_url):
    """Process a single podcast by URL (legacy support)."""
    import asyncio
    import json

    from .main import main

    try:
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
        print(f"Error processing podcast {podcast_url}: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e), "podcast_url": podcast_url}),
        }
