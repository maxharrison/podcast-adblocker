import pytest
from unittest.mock import AsyncMock, MagicMock
from src.main import PodcastProcessor
from src.models import FeedMetadata, EpisodeMetadata, WordTimestamp, AdvertSegment


@pytest.fixture
def feed_metadata():
    return FeedMetadata(
        title="Test Podcast",
        description="A test podcast for unit tests",
        language="en",
        image_url="https://example.com/podcast-image.jpg",
        author="Test Author",
        guid="abc123feed",
        link="https://example.com/podcast",
        category="Technology",
        explicit="no",
    )


@pytest.fixture
def episode_metadata():
    return EpisodeMetadata(
        title="Episode 1: Testing",
        guid="ep001",
        publish_date="Mon, 01 Jan 2024 12:00:00 GMT",
        description="First test episode",
        link="https://example.com/episode/1",
        image_url="https://example.com/episode1.jpg",
        explicit="no",
    )


@pytest.mark.asyncio
class TestPodcastProcessor:
    async def test_process_podcast_skips_duplicate(
        self, feed_metadata, episode_metadata
    ):
        """Test that process_podcast exits early for duplicate episodes."""
        mock_downloader = AsyncMock()
        mock_feed_exporter = AsyncMock()

        # Setup: episode metadata returned
        mock_downloader.get_latest_episode_metadata.return_value = (
            feed_metadata,
            episode_metadata,
            "https://example.com/audio.mp3",
        )

        # Setup: episode already exists in S3
        mock_feed_exporter.check_episode_exists.return_value = True
        mock_feed_exporter.public_url = "https://cdn.example.com"

        processor = PodcastProcessor(
            mock_downloader,
            transcriber=None,  # Should not be called
            advert_detector=None,  # Should not be called
            audio_editor=None,  # Should not be called
            feed_exporter=mock_feed_exporter,
        )

        episode_url = await processor.process_podcast("https://example.com/rss")

        # Verify metadata was fetched
        mock_downloader.get_latest_episode_metadata.assert_called_once_with(
            "https://example.com/rss"
        )

        # Verify duplicate check was performed
        mock_feed_exporter.check_episode_exists.assert_called_once_with(
            feed_metadata, episode_metadata
        )

        # Verify early exit: audio NOT downloaded
        mock_downloader.download_audio.assert_not_called()

        # Verify early exit: export NOT called (episode already exists)
        mock_feed_exporter.export.assert_not_called()

        # Verify correct URL returned
        assert episode_url == "https://cdn.example.com/abc123feed/ep001.ogg"

    async def test_process_podcast_processes_new_episode(
        self, feed_metadata, episode_metadata
    ):
        """Test that process_podcast continues full pipeline for new episodes."""
        # Setup all mocks for full pipeline
        mock_downloader = AsyncMock()
        mock_transcriber = AsyncMock()
        mock_detector = AsyncMock()
        mock_editor = AsyncMock()
        mock_exporter = AsyncMock()

        # Episode does NOT exist
        mock_exporter.check_episode_exists = AsyncMock(return_value=False)
        mock_exporter.public_url = "https://cdn.example.com"

        # Mock full pipeline - use AsyncMock for async methods
        mock_downloader.get_latest_episode_metadata = AsyncMock(
            return_value=(
                feed_metadata,
                episode_metadata,
                "https://example.com/audio.mp3",
            )
        )
        mock_downloader.download_audio = AsyncMock(
            return_value=(b"fake_audio_data", 10.5)
        )
        mock_transcriber.transcribe = AsyncMock(
            return_value=[
                WordTimestamp(word="test", start=0.0, end=1.0),
                WordTimestamp(word="audio", start=1.0, end=2.0),
            ]
        )
        mock_detector.detect_advert_segments = AsyncMock(
            return_value=[
                AdvertSegment(
                    start_seconds=5.0, end_seconds=10.0, description="Ad break"
                )
            ]
        )
        # audio_editor methods are NOT async - use regular mock
        # Create a mock AudioSegment with length (duration in ms)
        mock_audio_segment = MagicMock()
        mock_audio_segment.__len__ = MagicMock(return_value=60000)  # 60 seconds
        mock_editor.load_audio = MagicMock(return_value=mock_audio_segment)
        mock_editor.extract_segments = MagicMock(return_value=[b"ad_clip_audio_data"])
        mock_editor.remove_segments = MagicMock(return_value=b"cleaned_audio_data")
        mock_exporter.export = AsyncMock(
            return_value="https://cdn.example.com/abc123feed/ep001.ogg"
        )
        mock_exporter.upload_ad_clips = AsyncMock(
            return_value=["https://cdn.example.com/abc123feed/ads/ep001-0.ogg"]
        )

        processor = PodcastProcessor(
            mock_downloader,
            mock_transcriber,
            mock_detector,
            mock_editor,
            mock_exporter,
        )

        episode_url = await processor.process_podcast("https://example.com/rss")

        # Verify metadata was fetched
        mock_downloader.get_latest_episode_metadata.assert_called_once_with(
            "https://example.com/rss"
        )

        # Verify duplicate check was performed
        mock_exporter.check_episode_exists.assert_called_once_with(
            feed_metadata, episode_metadata
        )

        # Verify full pipeline executed
        mock_downloader.download_audio.assert_called_once_with(
            "https://example.com/audio.mp3"
        )
        mock_transcriber.transcribe.assert_called_once_with(b"fake_audio_data")
        mock_detector.detect_advert_segments.assert_called_once()
        mock_editor.remove_segments.assert_called_once()
        mock_exporter.export.assert_called_once_with(
            b"cleaned_audio_data", feed_metadata, episode_metadata
        )

        assert episode_url == "https://cdn.example.com/abc123feed/ep001.ogg"
