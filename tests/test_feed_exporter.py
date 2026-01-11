import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import xml.etree.ElementTree as ET
from io import BytesIO
from pydub.generators import Sine
from src.feed_exporter import S3FeedExporter
from src.models import FeedMetadata, EpisodeMetadata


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


@pytest.fixture
def audio_bytes():
    """Generate 5 seconds of audio in Opus format."""
    audio = Sine(440).to_audio_segment(duration=5000)
    buffer = BytesIO()
    audio.export(buffer, format="ogg", codec="libopus")
    return buffer.getvalue()


@pytest.fixture
def exporter():
    return S3FeedExporter(
        endpoint_url="https://s3.example.com",
        access_key_id="test_key",
        secret_access_key="test_secret",
        bucket_name="test-bucket",
        public_url="https://cdn.example.com",
        region="us-east-1",
    )


class TestS3FeedExporter:
    @pytest.mark.asyncio
    async def test_export_creates_new_feed(
        self, exporter, feed_metadata, episode_metadata, audio_bytes
    ):
        """Test creating a new feed when none exists."""
        mock_s3 = AsyncMock()
        mock_s3.exceptions.NoSuchKey = type("NoSuchKey", (Exception,), {})
        mock_s3.get_object.side_effect = mock_s3.exceptions.NoSuchKey()

        with patch("aioboto3.Session") as mock_session:
            mock_session.return_value.client.return_value.__aenter__.return_value = (
                mock_s3
            )

            episode_url = await exporter.export(
                audio_bytes, feed_metadata, episode_metadata
            )

            assert episode_url == "https://cdn.example.com/abc123feed/ep001.ogg"

            assert mock_s3.put_object.call_count == 2

            audio_upload = mock_s3.put_object.call_args_list[0]
            assert audio_upload[1]["Key"] == "abc123feed/ep001.ogg"
            assert audio_upload[1]["ContentType"] == "audio/ogg"
            assert audio_upload[1]["Bucket"] == "test-bucket"

            feed_upload = mock_s3.put_object.call_args_list[1]
            assert feed_upload[1]["Key"] == "abc123feed/feed.xml"
            assert feed_upload[1]["ContentType"] == "application/rss+xml"

            xml_content = feed_upload[1]["Body"].decode("utf-8")
            assert "Test Podcast - Adblocked" in xml_content
            assert "Episode 1: Testing" in xml_content
            assert "ep001-podcast-adblocker" in xml_content
            assert "abc123feed-podcast-adblocker" in xml_content

    @pytest.mark.asyncio
    async def test_export_updates_existing_feed(
        self, exporter, feed_metadata, episode_metadata, audio_bytes
    ):
        """Test adding episode to existing feed."""
        existing_feed_xml = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Podcast - Adblocked</title>
    <item>
      <title>Old Episode</title>
      <guid>old-ep-podcast-adblocker</guid>
    </item>
  </channel>
</rss>"""

        mock_s3 = AsyncMock()
        mock_s3.exceptions.NoSuchKey = type("NoSuchKey", (Exception,), {})

        mock_body = MagicMock()
        mock_body.read = AsyncMock(return_value=existing_feed_xml.encode("utf-8"))

        mock_response = {"Body": mock_body}
        mock_s3.get_object.return_value = mock_response

        with patch("aioboto3.Session") as mock_session:
            mock_session.return_value.client.return_value.__aenter__.return_value = (
                mock_s3
            )

            episode_url = await exporter.export(
                audio_bytes, feed_metadata, episode_metadata
            )

            assert episode_url == "https://cdn.example.com/abc123feed/ep001.ogg"

            feed_upload = mock_s3.put_object.call_args_list[1]
            xml_content = feed_upload[1]["Body"].decode("utf-8")

            assert "Old Episode" in xml_content
            assert "Episode 1: Testing" in xml_content

            root = ET.fromstring(xml_content)
            items = root.findall(".//item")
            assert len(items) == 2

            first_item_title_elem = items[0].find("title")
            assert first_item_title_elem is not None
            assert first_item_title_elem.text == "Episode 1: Testing"

    @pytest.mark.asyncio
    async def test_export_skips_duplicate_episode(
        self, exporter, feed_metadata, episode_metadata, audio_bytes
    ):
        """Test that duplicate episodes are not added."""
        existing_feed_xml = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Podcast - Adblocked</title>
    <item>
      <title>Episode 1: Testing</title>
      <guid>ep001-podcast-adblocker</guid>
    </item>
  </channel>
</rss>"""

        mock_s3 = AsyncMock()
        mock_s3.exceptions.NoSuchKey = type("NoSuchKey", (Exception,), {})

        mock_body = MagicMock()
        mock_body.read = AsyncMock(return_value=existing_feed_xml.encode("utf-8"))

        mock_response = {"Body": mock_body}
        mock_s3.get_object.return_value = mock_response

        with patch("aioboto3.Session") as mock_session:
            mock_session.return_value.client.return_value.__aenter__.return_value = (
                mock_s3
            )

            episode_url = await exporter.export(
                audio_bytes, feed_metadata, episode_metadata
            )

            assert episode_url == "https://cdn.example.com/abc123feed/ep001.ogg"

            assert mock_s3.put_object.call_count == 1
            audio_upload = mock_s3.put_object.call_args_list[0]
            assert audio_upload[1]["Key"] == "abc123feed/ep001.ogg"

    def test_calculate_audio_duration(self, exporter):
        """Test duration calculation from audio bytes."""
        audio = Sine(440).to_audio_segment(duration=7500)
        buffer = BytesIO()
        audio.export(buffer, format="ogg", codec="libopus")
        audio_bytes = buffer.getvalue()

        duration = exporter._calculate_audio_duration(audio_bytes)

        assert duration == 7

    def test_create_new_feed_structure(self, exporter, feed_metadata):
        """Test RSS feed creation with correct structure."""
        feed_url = "https://cdn.example.com/abc123feed/feed.xml"
        root = exporter._create_new_feed(feed_metadata, feed_url)

        assert root.tag == "rss"
        assert root.get("version") == "2.0"

        channel = root.find("channel")
        assert channel is not None

        title = channel.find("title")
        assert title.text == "Test Podcast - Adblocked"

        description = channel.find("description")
        assert description.text == "A test podcast for unit tests"

        podcast_guid = channel.find("{https://podcastindex.org/namespace/1.0}guid")
        assert podcast_guid.text == "abc123feed-podcast-adblocker"

        locked = channel.find("{https://podcastindex.org/namespace/1.0}locked")
        assert locked.text == "true"

    def test_add_episode_to_feed(self, exporter, episode_metadata):
        """Test adding episode to feed."""
        root = ET.Element("rss")
        channel = ET.SubElement(root, "channel")

        exporter._add_episode_to_feed(
            root,
            episode_metadata,
            "https://cdn.example.com/abc123feed/ep001.ogg",
            1234567,
            300,
        )

        item = channel.find("item")
        assert item is not None

        title = item.find("title")
        assert title is not None
        assert title.text == "Episode 1: Testing"

        guid = item.find("guid")
        assert guid is not None
        assert guid.text == "ep001-podcast-adblocker"

        duration = item.find("{http://www.itunes.com/dtds/podcast-1.0.dtd}duration")
        assert duration is not None
        assert duration.text == "300"

        # Verify enclosure element is present with correct attributes
        enclosure = item.find("enclosure")
        assert enclosure is not None
        assert enclosure.get("url") == "https://cdn.example.com/abc123feed/ep001.ogg"
        assert enclosure.get("length") == "1234567"
        assert enclosure.get("type") == "audio/ogg"

    def test_episode_exists(self, exporter):
        """Test episode existence detection."""
        root = ET.Element("rss")
        channel = ET.SubElement(root, "channel")

        item1 = ET.SubElement(channel, "item")
        guid1 = ET.SubElement(item1, "guid")
        guid1.text = "ep001-podcast-adblocker"

        item2 = ET.SubElement(channel, "item")
        guid2 = ET.SubElement(item2, "guid")
        guid2.text = "ep002-podcast-adblocker"

        assert exporter._episode_exists(root, "ep001-podcast-adblocker") is True
        assert exporter._episode_exists(root, "ep002-podcast-adblocker") is True
        assert exporter._episode_exists(root, "ep003-podcast-adblocker") is False

    def test_feed_to_xml(self, exporter, feed_metadata):
        """Test XML generation from ElementTree."""
        feed_url = "https://cdn.example.com/test/feed.xml"
        root = exporter._create_new_feed(feed_metadata, feed_url)

        xml_string = exporter._feed_to_xml(root)

        assert xml_string.startswith('<?xml version="1.0" encoding="UTF-8"?>')
        assert "<rss" in xml_string
        assert "Test Podcast - Adblocked" in xml_string
        assert "abc123feed-podcast-adblocker" in xml_string

        parsed = ET.fromstring(xml_string)
        assert parsed.tag == "rss"

    @pytest.mark.asyncio
    async def test_check_episode_exists_when_feed_not_exists(
        self, exporter, feed_metadata, episode_metadata
    ):
        """Test check returns False when feed doesn't exist in S3."""
        mock_s3 = AsyncMock()
        mock_s3.exceptions.NoSuchKey = type("NoSuchKey", (Exception,), {})
        mock_s3.get_object.side_effect = mock_s3.exceptions.NoSuchKey()

        with patch("aioboto3.Session") as mock_session:
            mock_session.return_value.client.return_value.__aenter__.return_value = (
                mock_s3
            )

            exists = await exporter.check_episode_exists(
                feed_metadata, episode_metadata
            )

            assert exists is False
            mock_s3.get_object.assert_called_once()
            call_args = mock_s3.get_object.call_args
            assert call_args[1]["Key"] == "abc123feed/feed.xml"

    @pytest.mark.asyncio
    async def test_check_episode_exists_when_episode_exists(
        self, exporter, feed_metadata, episode_metadata
    ):
        """Test check returns True when episode exists in S3 feed."""
        existing_feed_xml = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Podcast - Adblocked</title>
    <item>
      <title>Episode 1: Testing</title>
      <guid>ep001-podcast-adblocker</guid>
    </item>
  </channel>
</rss>"""

        mock_s3 = AsyncMock()
        mock_s3.exceptions.NoSuchKey = type("NoSuchKey", (Exception,), {})

        mock_body = MagicMock()
        mock_body.read = AsyncMock(return_value=existing_feed_xml.encode("utf-8"))

        mock_response = {"Body": mock_body}
        mock_s3.get_object.return_value = mock_response

        with patch("aioboto3.Session") as mock_session:
            mock_session.return_value.client.return_value.__aenter__.return_value = (
                mock_s3
            )

            exists = await exporter.check_episode_exists(
                feed_metadata, episode_metadata
            )

            assert exists is True
            mock_s3.get_object.assert_called_once()

    @pytest.mark.asyncio
    async def test_check_episode_exists_when_different_episode(
        self, exporter, feed_metadata, episode_metadata
    ):
        """Test check returns False when different episode exists in S3 feed."""
        existing_feed_xml = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Podcast - Adblocked</title>
    <item>
      <title>Episode 2: Different</title>
      <guid>ep002-podcast-adblocker</guid>
    </item>
  </channel>
</rss>"""

        mock_s3 = AsyncMock()
        mock_s3.exceptions.NoSuchKey = type("NoSuchKey", (Exception,), {})

        mock_body = MagicMock()
        mock_body.read = AsyncMock(return_value=existing_feed_xml.encode("utf-8"))

        mock_response = {"Body": mock_body}
        mock_s3.get_object.return_value = mock_response

        with patch("aioboto3.Session") as mock_session:
            mock_session.return_value.client.return_value.__aenter__.return_value = (
                mock_s3
            )

            exists = await exporter.check_episode_exists(
                feed_metadata, episode_metadata
            )

            assert exists is False
            mock_s3.get_object.assert_called_once()
