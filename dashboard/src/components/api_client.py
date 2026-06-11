import httpx
from typing import Any
from datetime import datetime, timedelta
import random


class MockAPIClient:
    """Mock API client for development - simulates real backend."""

    def __init__(self):
        self._generate_mock_data()

    def _generate_mock_data(self):
        """Generate realistic mock data."""
        self.podcasts = [
            {
                "id": "the-daily",
                "title": "The Daily",
                "artwork_url": "https://is1-ssl.mzstatic.com/image/thumb/Podcasts115/v4/1c/ac/04/1cac0421-4483-ff09-4f80-19710d9feda4/mza_12421371692158516891.jpeg/600x600bb.jpg",
                "feed_url": "https://feeds.simplecast.com/54nAGcIl",
                "episode_count": 12,
                "last_processed_at": (datetime.now() - timedelta(hours=2)).isoformat(),
                "last_status": "completed",
            },
            {
                "id": "darknet-diaries",
                "title": "Darknet Diaries",
                "artwork_url": "https://is1-ssl.mzstatic.com/image/thumb/Podcasts125/v4/85/9a/e6/859ae634-e7d1-1c49-bb95-6fce39fa59f8/mza_15aborwfulh4z_0842453949.png/600x600bb.jpg",
                "feed_url": "https://feeds.megaphone.fm/darknetdiaries",
                "episode_count": 8,
                "last_processed_at": (datetime.now() - timedelta(days=1)).isoformat(),
                "last_status": "completed",
            },
            {
                "id": "rest-is-politics",
                "title": "The Rest Is Politics",
                "artwork_url": "https://is1-ssl.mzstatic.com/image/thumb/Podcasts116/v4/c9/e3/d4/c9e3d4ee-807a-fa74-375a-ed77c6fc1c98/mza_16102262557498988498.jpg/600x600bb.jpg",
                "feed_url": "https://feeds.acast.com/public/shows/the-rest-is-politics",
                "episode_count": 5,
                "last_processed_at": (datetime.now() - timedelta(hours=6)).isoformat(),
                "last_status": "failed",
            },
        ]

        # Sample audio URLs (these are real public domain samples)
        sample_audio = "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3"

        self.episodes = []
        episode_titles = {
            "the-daily": [
                "The Sunday Read: 'The Kidnapping I Can't Escape'",
                "A Landmark satisfies satisfies satisfies Trump's Goals",
                "The Fight Overeli lilly's Weight Loss Drugs",
            ],
            "darknet-diaries": [
                "EP 142: Alethea",
                "EP 141: The Pig Butcher",
                "EP 140: Rat King",
            ],
            "rest-is-politics": [
                "Trump's First Week",
                "The State of British Politics",
                "What Happens Next?",
            ],
        }

        for podcast in self.podcasts:
            titles = episode_titles.get(podcast["id"], ["Episode 1", "Episode 2"])
            for i, title in enumerate(titles):
                days_ago = i + (0 if podcast["id"] == "the-daily" else 2)
                processed_at = datetime.now() - timedelta(
                    days=days_ago, hours=random.randint(0, 12)
                )

                # Most completed, some failed
                if podcast["last_status"] == "failed" and i == 0:
                    status = "failed"
                    error_msg = "Transcription service timeout after 240s"
                else:
                    status = "completed"
                    error_msg = None

                original_duration = random.randint(1200, 2400)  # 20-40 min
                ad_duration = random.randint(180, 360)  # 3-6 min of ads
                cleaned_duration = (
                    original_duration - ad_duration if status == "completed" else None
                )

                # Generate ad segments
                ad_segments = []
                if status == "completed":
                    segment_count = random.randint(3, 6)
                    current_pos = random.randint(30, 90)  # First ad after 30-90s

                    ad_descriptions = [
                        "Sponsor: Squarespace",
                        "Sponsor: Athletic Greens",
                        "Sponsor: BetterHelp",
                        "Sponsor: ExpressVPN",
                        "Mid-roll advertisement",
                        "Outro and credits",
                    ]

                    for j in range(segment_count):
                        seg_duration = random.randint(30, 90)
                        ad_segments.append(
                            {
                                "start_seconds": current_pos,
                                "end_seconds": current_pos + seg_duration,
                                "description": ad_descriptions[
                                    j % len(ad_descriptions)
                                ],
                                "audio_url": sample_audio,  # In real app, this would be extracted segment
                            }
                        )
                        current_pos += seg_duration + random.randint(
                            180, 420
                        )  # Gap between ads

                self.episodes.append(
                    {
                        "id": f"{podcast['id']}-ep-{i}",
                        "podcast_id": podcast["id"],
                        "podcast_title": podcast["title"],
                        "podcast_artwork_url": podcast["artwork_url"],
                        "title": title,
                        "status": status,
                        "original_audio_url": sample_audio,
                        "cleaned_audio_url": sample_audio
                        if status == "completed"
                        else None,
                        "ads_audio_url": sample_audio
                        if status == "completed"
                        else None,
                        "original_duration_seconds": original_duration,
                        "cleaned_duration_seconds": cleaned_duration,
                        "total_ad_duration_seconds": ad_duration
                        if status == "completed"
                        else 0,
                        "ad_segment_count": len(ad_segments),
                        "ad_segments": ad_segments,
                        "processed_at": processed_at.isoformat(),
                        "error_message": error_msg,
                    }
                )

        # Sort episodes by processed_at descending
        self.episodes.sort(key=lambda x: x["processed_at"], reverse=True)

    def get_stats(self) -> dict:
        """Get aggregate statistics."""
        completed = [e for e in self.episodes if e["status"] == "completed"]
        failed_today = [
            e
            for e in self.episodes
            if e["status"] == "failed"
            and datetime.fromisoformat(e["processed_at"])
            > datetime.now() - timedelta(days=1)
        ]

        return {
            "total_episodes": len(self.episodes),
            "total_ads_removed": sum(e["ad_segment_count"] for e in completed),
            "total_ad_time_seconds": sum(
                e["total_ad_duration_seconds"] for e in completed
            ),
            "failures_today": len(failed_today),
        }

    def list_podcasts(self) -> list[dict]:
        """List all subscribed podcasts."""
        return self.podcasts

    def list_episodes(
        self, podcast_id: str | None = None, status: str | None = None, limit: int = 20
    ) -> list[dict]:
        """List episodes with optional filters."""
        filtered = self.episodes

        if podcast_id:
            filtered = [e for e in filtered if e["podcast_id"] == podcast_id]
        if status:
            filtered = [e for e in filtered if e["status"] == status]

        return filtered[:limit]

    def get_episode(self, episode_id: str) -> dict | None:
        """Get episode details including ad segments."""
        for ep in self.episodes:
            if ep["id"] == episode_id:
                return ep
        return None

    def search_itunes(self, query: str) -> list[dict]:
        """Search iTunes for podcasts using the real iTunes Search API."""
        if not query:
            return []

        try:
            response = httpx.get(
                "https://itunes.apple.com/search",
                params={"term": query, "media": "podcast", "limit": 5},
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()

            results = []
            for item in data.get("results", []):
                results.append(
                    {
                        "id": str(item.get("collectionId", "")),
                        "title": item.get("collectionName", ""),
                        "artist": item.get("artistName", ""),
                        "artwork_url": item.get("artworkUrl100", ""),
                        "feed_url": item.get("feedUrl", ""),
                    }
                )
            return results
        except Exception:
            return []

    def add_podcast(self, feed_url: str) -> dict:
        """Add a new podcast subscription."""
        # In real implementation, this would:
        # 1. Validate the feed URL
        # 2. Fetch feed metadata
        # 3. Store in DynamoDB
        # 4. Trigger first processing
        return {
            "status": "added",
            "feed_url": feed_url,
            "message": "Podcast will be processed on next schedule",
        }

    def delete_podcast(self, podcast_id: str) -> dict:
        """Delete a podcast and all its episodes."""
        # Remove from mock data
        self.podcasts = [p for p in self.podcasts if p["id"] != podcast_id]
        self.episodes = [e for e in self.episodes if e["podcast_id"] != podcast_id]
        return {
            "status": "deleted",
            "feed_guid": podcast_id,
            "message": "Podcast and all episodes deleted successfully.",
        }


class DashboardAPIClient:
    """Real API client for production."""

    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.client = httpx.Client(timeout=30)

    def _request(self, method: str, path: str, **kwargs) -> Any:
        url = f"{self.base_url}{path}"
        params = kwargs.pop("params", {})
        params["api_key"] = self.api_key
        response = self.client.request(method, url, params=params, **kwargs)
        response.raise_for_status()
        return response.json()

    def get_stats(self) -> dict:
        stats = self._request("GET", "/stats")
        # Transform API response to match dashboard expectations
        return {
            "total_episodes": stats.get("total_episodes", 0),
            "total_ads_removed": stats.get("total_ads_removed", 0),
            "total_ad_time_seconds": stats.get("total_ads_removed_seconds", 0),
            "failures_today": stats.get("failed_episodes", 0),
        }

    def list_podcasts(self) -> list[dict]:
        response = self._request("GET", "/podcasts")
        podcasts = response.get("podcasts", [])
        # Transform API response to match dashboard expectations
        return [
            {
                "id": p.get("feed_guid"),
                "title": p.get("title"),
                "description": p.get("description"),
                "artwork_url": p.get("image_url", ""),
                "feed_url": p.get("feed_url"),
                "author": p.get("author"),
                "language": p.get("language"),
                "category": p.get("category"),
                "created_at": p.get("created_at"),
                "updated_at": p.get("updated_at"),
            }
            for p in podcasts
        ]

    def list_episodes(
        self, podcast_id: str | None = None, status: str | None = None, limit: int = 20
    ) -> list[dict]:
        params = {"limit": limit}
        if podcast_id:
            params["podcast_id"] = podcast_id
        if status:
            params["status"] = status
        response = self._request("GET", "/episodes", params=params)
        episodes = response.get("episodes", [])
        # Transform API response to match dashboard expectations
        return [
            {
                "id": f"{ep['feed_guid']}/{ep['episode_guid']}",
                "podcast_id": ep.get("feed_guid"),
                "podcast_title": ep.get("podcast_title"),
                "podcast_artwork_url": ep.get("image_url", ""),
                "title": ep.get("title"),
                "status": ep.get("status"),
                "cleaned_audio_url": ep.get("episode_url"),
                "original_duration_seconds": ep.get("original_duration_seconds"),
                "cleaned_duration_seconds": ep.get("final_duration_seconds"),
                "total_ad_duration_seconds": ep.get("ads_removed_seconds", 0),
                "ad_segment_count": ep.get("ad_count", 0),
                "processed_at": ep.get("completed_at") or ep.get("updated_at"),
                "error_message": ep.get("error_message"),
            }
            for ep in episodes
        ]

    def get_episode(self, episode_id: str) -> dict | None:
        # episode_id is "feed_guid/episode_guid"
        ep = self._request("GET", f"/episodes/{episode_id}")
        if not ep:
            return None
        # Transform API response to match dashboard expectations
        return {
            "id": f"{ep['feed_guid']}/{ep['episode_guid']}",
            "podcast_id": ep.get("feed_guid"),
            "podcast_title": ep.get("podcast_title"),
            "podcast_artwork_url": ep.get("image_url", ""),
            "title": ep.get("title"),
            "status": ep.get("status"),
            "cleaned_audio_url": ep.get("episode_url"),
            "original_duration_seconds": ep.get("original_duration_seconds"),
            "cleaned_duration_seconds": ep.get("final_duration_seconds"),
            "total_ad_duration_seconds": ep.get("ads_removed_seconds", 0),
            "ad_segment_count": ep.get("ad_count", 0),
            "ad_segments": ep.get("ad_segments", []),
            "processed_at": ep.get("completed_at") or ep.get("updated_at"),
            "error_message": ep.get("error_message"),
        }

    def search_itunes(self, query: str) -> list[dict]:
        """Search iTunes for podcasts using the real iTunes Search API."""
        if not query:
            return []

        try:
            response = self.client.get(
                "https://itunes.apple.com/search",
                params={"term": query, "media": "podcast", "limit": 5},
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()

            results = []
            for item in data.get("results", []):
                results.append(
                    {
                        "id": str(item.get("collectionId", "")),
                        "title": item.get("collectionName", ""),
                        "artist": item.get("artistName", ""),
                        "artwork_url": item.get("artworkUrl100", ""),
                        "feed_url": item.get("feedUrl", ""),
                    }
                )
            return results
        except Exception:
            return []

    def add_podcast(self, feed_url: str) -> dict:
        return self._request("POST", "/podcasts", json={"feed_url": feed_url})

    def delete_podcast(self, podcast_id: str) -> dict:
        """Delete a podcast and all its episodes."""
        return self._request("DELETE", f"/podcasts/{podcast_id}")

    def health_check(self) -> dict:
        return self._request("GET", "/health")
