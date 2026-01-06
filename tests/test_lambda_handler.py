import pytest
from unittest.mock import AsyncMock, patch
import json
from src.lambda_handler import lambda_handler


class TestLambdaHandler:
    def test_lambda_handler_success(self):
        """Test successful podcast processing."""
        event = {"podcast_url": "https://example.com/feed.xml"}

        with patch("src.lambda_handler.main", new_callable=AsyncMock) as mock_main:
            mock_main.return_value = "https://cdn.example.com/feed123/ep001.ogg"

            response = lambda_handler(event, None)

            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["message"] == "Podcast processed successfully"
            assert body["episode_url"] == "https://cdn.example.com/feed123/ep001.ogg"
            assert body["podcast_url"] == "https://example.com/feed.xml"
            mock_main.assert_called_once_with("https://example.com/feed.xml")

    def test_lambda_handler_missing_url(self):
        """Test error handling when podcast_url is missing."""
        event = {}

        response = lambda_handler(event, None)

        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert "Missing required field" in body["error"]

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

        with patch("src.lambda_handler.main", new_callable=AsyncMock) as mock_main:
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

        with patch("src.lambda_handler.main", new_callable=AsyncMock) as mock_main:
            mock_main.return_value = "https://cdn.example.com/ep.ogg"

            response = lambda_handler(event, None)

            # Should process successfully
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["podcast_url"] == "https://feeds.example.com/podcast.xml"

    def test_lambda_handler_https_url(self):
        """Test that HTTPS URLs are accepted."""
        event = {"podcast_url": "https://secure.example.com/feed.xml"}

        with patch("src.lambda_handler.main", new_callable=AsyncMock) as mock_main:
            mock_main.return_value = "https://cdn.example.com/ep.ogg"

            response = lambda_handler(event, None)

            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["podcast_url"] == "https://secure.example.com/feed.xml"

    def test_lambda_handler_http_url(self):
        """Test that HTTP URLs are accepted."""
        event = {"podcast_url": "http://example.com/feed.xml"}

        with patch("src.lambda_handler.main", new_callable=AsyncMock) as mock_main:
            mock_main.return_value = "https://cdn.example.com/ep.ogg"

            response = lambda_handler(event, None)

            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            assert body["podcast_url"] == "http://example.com/feed.xml"
