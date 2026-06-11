from typing import Protocol
import xml.etree.ElementTree as ET
from io import BytesIO
from pydub import AudioSegment
import aioboto3
from .models import FeedMetadata, EpisodeMetadata


class FeedExporter(Protocol):
    """Protocol for exporting podcast episodes to storage and RSS."""

    async def export(
        self,
        audio_bytes: bytes,
        feed_metadata: FeedMetadata,
        episode_metadata: EpisodeMetadata,
    ) -> str:
        """
        Export episode and update RSS feed.

        Args:
            audio_bytes: Audio as bytes (Opus format)
            feed_metadata: Podcast feed metadata
            episode_metadata: Episode metadata

        Returns:
            Public URL of the uploaded episode
        """
        ...

    async def upload_ad_clips(
        self,
        clips: list[bytes],
        feed_guid: str,
        episode_guid: str,
    ) -> list[str]:
        """
        Upload ad clips to S3.

        Args:
            clips: List of audio clips as bytes (Opus format)
            feed_guid: Podcast feed GUID
            episode_guid: Episode GUID

        Returns:
            List of public URLs for the uploaded clips
        """
        ...


class S3FeedExporter(FeedExporter):
    """S3-based feed exporter for Cloudflare R2 or AWS S3."""

    def __init__(
        self,
        endpoint_url: str,
        access_key_id: str,
        secret_access_key: str,
        bucket_name: str,
        public_url: str,
        region: str = "auto",
    ):
        """
        Initialize S3 feed exporter.

        Args:
            endpoint_url: S3 endpoint URL (e.g., https://abc.r2.cloudflarestorage.com)
            access_key_id: S3 access key ID
            secret_access_key: S3 secret access key
            bucket_name: S3 bucket name
            public_url: Public URL for accessing uploaded files
            region: AWS region (default: "auto" for Cloudflare R2)
        """
        self.endpoint_url = endpoint_url
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.bucket_name = bucket_name
        self.public_url = public_url.rstrip("/")
        self.region = region

    async def export(
        self,
        audio_bytes: bytes,
        feed_metadata: FeedMetadata,
        episode_metadata: EpisodeMetadata,
    ) -> str:
        """
        Export cleaned episode and update RSS feed.

        Process:
        1. Upload audio file to S3
        2. Get or create RSS feed
        3. Add episode to feed (skip if already exists)
        4. Upload updated feed to S3

        Returns:
            Public URL of the uploaded episode
        """
        episode_key = f"{feed_metadata.guid}/{episode_metadata.guid}.ogg"
        episode_url = f"{self.public_url}/{episode_key}"

        session = aioboto3.Session()
        async with session.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            region_name=self.region,
        ) as s3:
            await self._upload_audio(s3, episode_key, audio_bytes)

            feed_key = f"{feed_metadata.guid}/feed.xml"
            feed_url = f"{self.public_url}/{feed_key}"

            existing_feed = await self._get_existing_feed(s3, feed_key)

            if existing_feed is None:
                feed_root = self._create_new_feed(feed_metadata, feed_url)
            else:
                feed_root = existing_feed

            modified_guid = f"{episode_metadata.guid}-podcast-adblocker"
            if self._episode_exists(feed_root, modified_guid):
                print(
                    f"Episode {modified_guid} already exists in feed, skipping update"
                )
                return episode_url

            duration_seconds = self._calculate_audio_duration(audio_bytes)
            audio_size_bytes = len(audio_bytes)

            self._add_episode_to_feed(
                feed_root,
                episode_metadata,
                episode_url,
                audio_size_bytes,
                duration_seconds,
            )

            xml_content = self._feed_to_xml(feed_root)
            await self._upload_feed(s3, feed_key, xml_content)

        print(f"Episode uploaded: {episode_url}")
        print(f"RSS feed updated: {feed_url}")

        return episode_url

    async def check_episode_exists(
        self, feed_metadata: FeedMetadata, episode_metadata: EpisodeMetadata
    ) -> bool:
        """
        Check if episode already exists in S3 feed WITHOUT uploading anything.

        Args:
            feed_metadata: Podcast feed metadata (contains feed_guid)
            episode_metadata: Episode metadata (contains episode_guid)

        Returns:
            True if episode exists, False otherwise
        """
        feed_key = f"{feed_metadata.guid}/feed.xml"

        session = aioboto3.Session()
        async with session.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            region_name=self.region,
        ) as s3:
            existing_feed = await self._get_existing_feed(s3, feed_key)

            if existing_feed is None:
                return False

            modified_guid = f"{episode_metadata.guid}-podcast-adblocker"
            return self._episode_exists(existing_feed, modified_guid)

    async def upload_ad_clips(
        self,
        clips: list[bytes],
        feed_guid: str,
        episode_guid: str,
    ) -> list[str]:
        """
        Upload ad clips to S3.

        Args:
            clips: List of audio clips as bytes (Opus format)
            feed_guid: Podcast feed GUID
            episode_guid: Episode GUID

        Returns:
            List of public URLs for the uploaded clips
        """
        if not clips:
            return []

        urls = []
        session = aioboto3.Session()
        async with session.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            region_name=self.region,
        ) as s3:
            for i, clip in enumerate(clips):
                key = f"{feed_guid}/ads/{episode_guid}-{i}.ogg"
                await s3.put_object(
                    Bucket=self.bucket_name,
                    Key=key,
                    Body=clip,
                    ContentType="audio/ogg",
                )
                url = f"{self.public_url}/{key}"
                urls.append(url)
                print(f"Uploaded ad clip {i + 1} to {url}")

        return urls

    async def _upload_audio(self, s3, key: str, audio_bytes: bytes) -> None:
        """Upload audio file to S3 using multipart upload for large files."""
        file_size = len(audio_bytes)

        # Use multipart upload for files > 5MB
        if file_size > 5 * 1024 * 1024:
            await self._multipart_upload(s3, key, audio_bytes)
        else:
            await s3.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=audio_bytes,
                ContentType="audio/ogg",
            )
        print(f"Uploaded audio to s3://{self.bucket_name}/{key}")

    async def _multipart_upload(self, s3, key: str, audio_bytes: bytes) -> None:
        """Upload large file using multipart upload."""
        # Initiate multipart upload
        response = await s3.create_multipart_upload(
            Bucket=self.bucket_name,
            Key=key,
            ContentType="audio/ogg",
        )
        upload_id = response["UploadId"]

        # Upload in 5MB chunks
        chunk_size = 5 * 1024 * 1024
        parts = []

        try:
            for i, offset in enumerate(range(0, len(audio_bytes), chunk_size), 1):
                chunk = audio_bytes[offset : offset + chunk_size]
                part_response = await s3.upload_part(
                    Bucket=self.bucket_name,
                    Key=key,
                    PartNumber=i,
                    UploadId=upload_id,
                    Body=chunk,
                )
                parts.append(
                    {
                        "PartNumber": i,
                        "ETag": part_response["ETag"],
                    }
                )
                print(f"  Uploaded part {i} ({len(chunk) / 1024 / 1024:.2f} MB)")

            # Complete multipart upload
            await s3.complete_multipart_upload(
                Bucket=self.bucket_name,
                Key=key,
                UploadId=upload_id,
                MultipartUpload={"Parts": parts},
            )
        except Exception as e:
            # Abort multipart upload on error
            await s3.abort_multipart_upload(
                Bucket=self.bucket_name,
                Key=key,
                UploadId=upload_id,
            )
            raise e

    async def _get_existing_feed(self, s3, feed_key: str) -> ET.Element | None:
        """
        Get existing RSS feed from S3.

        Returns:
            ElementTree root element if feed exists, None otherwise
        """
        try:
            response = await s3.get_object(Bucket=self.bucket_name, Key=feed_key)
            xml_content = await response["Body"].read()
            return ET.fromstring(xml_content.decode("utf-8"))
        except s3.exceptions.NoSuchKey:
            return None

    def _create_new_feed(
        self,
        feed_metadata: FeedMetadata,
        feed_url: str,
    ) -> ET.Element:
        """
        Create new RSS feed structure.

        Returns:
            ElementTree root element for RSS feed
        """
        rss = ET.Element(
            "rss",
            {
                "version": "2.0",
                "xmlns:itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
                "xmlns:atom": "http://www.w3.org/2005/Atom",
                "xmlns:podcast": "https://podcastindex.org/namespace/1.0",
            },
        )

        channel = ET.SubElement(rss, "channel")

        self._add_text_element(channel, "title", f"{feed_metadata.title} - Adblocked")
        self._add_text_element(channel, "description", feed_metadata.description)
        self._add_text_element(channel, "link", feed_metadata.link)
        self._add_text_element(channel, "language", feed_metadata.language)

        # Standard RSS image element (for RSS readers)
        image = ET.SubElement(channel, "image")
        self._add_text_element(image, "url", feed_metadata.image_url)
        self._add_text_element(image, "title", f"{feed_metadata.title} - Adblocked")
        self._add_text_element(image, "link", feed_metadata.link)

        self._add_text_element(
            channel,
            "{http://www.itunes.com/dtds/podcast-1.0.dtd}explicit",
            feed_metadata.explicit,
        )

        self._add_text_element(
            channel,
            "{http://www.itunes.com/dtds/podcast-1.0.dtd}author",
            feed_metadata.author,
        )

        self._add_text_element(
            channel,
            "{https://podcastindex.org/namespace/1.0}locked",
            "true",
        )

        self._add_text_element(
            channel,
            "{https://podcastindex.org/namespace/1.0}guid",
            f"{feed_metadata.guid}-podcast-adblocker",
        )

        print(f"Created new RSS feed for: {feed_metadata.title}")
        return rss

    def _add_episode_to_feed(
        self,
        feed_root: ET.Element,
        episode_metadata: EpisodeMetadata,
        episode_url: str,
        audio_size_bytes: int,
        duration_seconds: int,
    ) -> None:
        """Add episode item to RSS feed (inserts at top)."""
        channel = feed_root.find("channel")
        if channel is None:
            raise ValueError("Invalid RSS feed: missing channel element")

        item = ET.Element("item")

        self._add_text_element(item, "title", episode_metadata.title)

        modified_guid = f"{episode_metadata.guid}-podcast-adblocker"
        self._add_text_element(item, "guid", modified_guid)

        if episode_metadata.link:
            self._add_text_element(item, "link", episode_metadata.link)

        self._add_text_element(item, "pubDate", episode_metadata.publish_date)
        self._add_text_element(item, "description", episode_metadata.description)

        self._add_text_element(
            item,
            "{http://www.itunes.com/dtds/podcast-1.0.dtd}duration",
            str(duration_seconds),
        )

        # Add enclosure element with audio file URL
        enclosure = ET.SubElement(item, "enclosure")
        enclosure.set("url", episode_url)
        enclosure.set("length", str(audio_size_bytes))
        enclosure.set("type", "audio/ogg")

        if episode_metadata.explicit:
            self._add_text_element(
                item,
                "{http://www.itunes.com/dtds/podcast-1.0.dtd}explicit",
                episode_metadata.explicit,
            )

        channel.insert(0, item)
        print(f"Added episode to feed: {episode_metadata.title}")

    def _episode_exists(self, feed_root: ET.Element, modified_guid: str) -> bool:
        """Check if episode with given GUID already exists in feed."""
        channel = feed_root.find("channel")
        if channel is None:
            return False

        for item in channel.findall("item"):
            guid_elem = item.find("guid")
            if guid_elem is not None and guid_elem.text == modified_guid:
                return True

        return False

    def _feed_to_xml(self, root: ET.Element) -> str:
        """Convert ElementTree to formatted XML string."""
        ET.indent(root, space="  ")
        xml_declaration = '<?xml version="1.0" encoding="UTF-8"?>\n'
        return xml_declaration + ET.tostring(root, encoding="unicode")

    async def _upload_feed(self, s3, feed_key: str, xml_content: str) -> None:
        """Upload RSS feed XML to S3."""
        await s3.put_object(
            Bucket=self.bucket_name,
            Key=feed_key,
            Body=xml_content.encode("utf-8"),
            ContentType="application/rss+xml",
        )
        print(f"Uploaded RSS feed to s3://{self.bucket_name}/{feed_key}")

    def _calculate_audio_duration(self, audio_bytes: bytes) -> int:
        """Extract duration in seconds from audio file using pydub."""
        audio = AudioSegment.from_file(BytesIO(audio_bytes))
        return int(len(audio) / 1000)

    def _add_text_element(self, parent: ET.Element, tag: str, text: str) -> None:
        """Helper to add text element to parent."""
        elem = ET.SubElement(parent, tag)
        elem.text = text
