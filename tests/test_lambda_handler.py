from unittest.mock import AsyncMock, patch
import json
from src.lambda_handler import lambda_handler


class TestLambdaHandler:
    def test_lambda_handler_success(self):
        """Test successful podcast processing with podcast_url."""
        event = {"podcast_url": "https://example.com/feed.xml"}

        with patch("src.lambda_handler._process_single_podcast") as mock_process:
            mock_process.return_value = {
                "statusCode": 200,
                "body": json.dumps(
                    {
                        "message": "Podcast processed successfully",
                        "episode_url": "https://cdn.example.com/feed123/ep001.ogg",
                        "podcast_url": "https://example.com/feed.xml",
                    }
                ),
            }

            response = lambda_handler(event, None)

            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["message"] == "Podcast processed successfully"
            assert body["episode_url"] == "https://cdn.example.com/feed123/ep001.ogg"
            assert body["podcast_url"] == "https://example.com/feed.xml"
            mock_process.assert_called_once_with("https://example.com/feed.xml")

    def test_lambda_handler_missing_url(self):
        """Test error handling when no recognized event format is provided."""
        event = {}

        response = lambda_handler(event, None)

        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert "Unknown event format" in body["error"]

    def test_lambda_handler_invalid_url_format_not_string(self):
        """Test error handling when podcast_url is not a string."""
        event = {"podcast_url": 123}

        response = lambda_handler(event, None)

        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert "Invalid podcast_url" in body["error"]

    def test_lambda_handler_invalid_url_format_not_http(self):
        """Test error handling when podcast_url doesn't start with http."""
        event = {"podcast_url": "ftp://example.com/feed.xml"}

        response = lambda_handler(event, None)

        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert "Invalid podcast_url" in body["error"]

    def test_lambda_handler_processing_error(self):
        """Test error handling when processing fails."""
        event = {"podcast_url": "https://example.com/feed.xml"}

        with patch("src.main.main", new_callable=AsyncMock) as mock_main:
            mock_main.side_effect = Exception("Processing failed")

            response = lambda_handler(event, None)

            assert response["statusCode"] == 500
            body = json.loads(response["body"])
            assert "Processing failed" in body["error"]
            assert body["podcast_url"] == "https://example.com/feed.xml"

    def test_event_structure_eventbridge_compatible(self):
        """Test that the event structure is EventBridge-compatible."""
        # EventBridge events can be simple JSON objects
        event = {"podcast_url": "https://feeds.example.com/podcast.xml"}

        with patch("src.main.main", new_callable=AsyncMock) as mock_main:
            mock_main.return_value = "https://cdn.example.com/ep.ogg"

            response = lambda_handler(event, None)

            # Should process successfully
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["podcast_url"] == "https://feeds.example.com/podcast.xml"

    def test_lambda_handler_https_url(self):
        """Test that HTTPS URLs are accepted."""
        event = {"podcast_url": "https://secure.example.com/feed.xml"}

        with patch("src.main.main", new_callable=AsyncMock) as mock_main:
            mock_main.return_value = "https://cdn.example.com/ep.ogg"

            response = lambda_handler(event, None)

            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["podcast_url"] == "https://secure.example.com/feed.xml"

    def test_lambda_handler_http_url(self):
        """Test that HTTP URLs are accepted."""
        event = {"podcast_url": "http://example.com/feed.xml"}

        with patch("src.main.main", new_callable=AsyncMock) as mock_main:
            mock_main.return_value = "https://cdn.example.com/ep.ogg"

            response = lambda_handler(event, None)

            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["podcast_url"] == "http://example.com/feed.xml"

    def test_lambda_handler_process_all_action(self):
        """Test the process_all action from EventBridge."""
        event = {"action": "process_all"}

        with patch("src.lambda_handler._process_all_podcasts") as mock_process:
            mock_process.return_value = {
                "statusCode": 200,
                "body": json.dumps(
                    {
                        "message": "Processed 2 podcasts",
                        "processed": 2,
                        "succeeded": 2,
                        "failed": 0,
                    }
                ),
            }

            response = lambda_handler(event, None)

            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["message"] == "Processed 2 podcasts"
            mock_process.assert_called_once()

    def test_lambda_handler_http_request_routes_to_mangum(self):
        """Test that HTTP requests are routed to Mangum handler."""
        # Function URL event format
        event = {
            "requestContext": {
                "http": {
                    "method": "GET",
                    "path": "/health",
                }
            },
            "rawPath": "/health",
        }

        with patch("src.lambda_handler.mangum_handler") as mock_mangum:
            mock_mangum.return_value = {
                "statusCode": 200,
                "body": '{"status": "healthy"}',
            }

            response = lambda_handler(event, None)

            mock_mangum.assert_called_once_with(event, None)
            assert response["statusCode"] == 200
