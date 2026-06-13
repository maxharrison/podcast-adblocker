import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Generator

from .models import AdvertSegment, EpisodeMetadata, FeedMetadata


class EpisodeStatus(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class EpisodeTracker:
    def __init__(self, db_path: str | Path = "podcast-adblocker.db"):
        self.db_path = Path(db_path)
        self._init_db()

    @contextmanager
    def _conn(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS podcasts (
                    feed_guid    TEXT PRIMARY KEY,
                    title        TEXT,
                    description  TEXT,
                    language     TEXT,
                    image_url    TEXT,
                    author       TEXT,
                    link         TEXT,
                    category     TEXT,
                    explicit     TEXT,
                    feed_url     TEXT NOT NULL,
                    created_at   TEXT NOT NULL,
                    updated_at   TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS episodes (
                    feed_guid                  TEXT NOT NULL,
                    episode_guid               TEXT NOT NULL,
                    podcast_title              TEXT,
                    title                      TEXT,
                    description                TEXT,
                    publish_date               TEXT,
                    link                       TEXT,
                    image_url                  TEXT,
                    explicit                   TEXT,
                    status                     TEXT NOT NULL,
                    started_at                 TEXT NOT NULL,
                    updated_at                 TEXT NOT NULL,
                    completed_at               TEXT,
                    failed_at                  TEXT,
                    episode_url                TEXT,
                    error_message              TEXT,
                    ad_count                   INTEGER,
                    ads_removed_seconds        REAL,
                    original_duration_seconds  REAL,
                    final_duration_seconds     REAL,
                    ad_segments                TEXT,
                    PRIMARY KEY (feed_guid, episode_guid)
                );

                CREATE INDEX IF NOT EXISTS idx_episodes_status
                    ON episodes (status);
                CREATE INDEX IF NOT EXISTS idx_episodes_updated
                    ON episodes (updated_at DESC);
            """)

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def register_podcast(self, feed_metadata: FeedMetadata, feed_url: str) -> None:
        now = self._now()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO podcasts
                    (feed_guid, title, description, language, image_url,
                     author, link, category, explicit, feed_url, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (feed_guid) DO UPDATE SET
                    title=excluded.title, description=excluded.description,
                    language=excluded.language, image_url=excluded.image_url,
                    author=excluded.author, link=excluded.link,
                    category=excluded.category, explicit=excluded.explicit,
                    feed_url=excluded.feed_url, updated_at=excluded.updated_at
                """,
                (
                    feed_metadata.guid,
                    feed_metadata.title,
                    feed_metadata.description,
                    feed_metadata.language,
                    feed_metadata.image_url,
                    feed_metadata.author,
                    feed_metadata.link,
                    feed_metadata.category,
                    feed_metadata.explicit,
                    feed_url,
                    now,
                    now,
                ),
            )

    def start_episode_processing(
        self, feed_metadata: FeedMetadata, episode_metadata: EpisodeMetadata
    ) -> None:
        now = self._now()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO episodes
                    (feed_guid, episode_guid, podcast_title, title, description,
                     publish_date, link, image_url, explicit, status, started_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    feed_metadata.guid,
                    episode_metadata.guid,
                    feed_metadata.title,
                    episode_metadata.title,
                    episode_metadata.description,
                    episode_metadata.publish_date,
                    episode_metadata.link,
                    episode_metadata.image_url,
                    episode_metadata.explicit,
                    EpisodeStatus.PROCESSING.value,
                    now,
                    now,
                ),
            )

    def complete_episode_processing(
        self,
        feed_metadata: FeedMetadata,
        episode_metadata: EpisodeMetadata,
        episode_url: str,
        ad_segments: list[AdvertSegment],
        original_duration_seconds: float,
        final_duration_seconds: float,
    ) -> None:
        now = self._now()
        ads_removed = sum(s.end_seconds - s.start_seconds for s in ad_segments)
        ad_segments_json = json.dumps(
            [
                {
                    "start_seconds": s.start_seconds,
                    "end_seconds": s.end_seconds,
                    "description": s.description,
                }
                for s in ad_segments
            ]
        )
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE episodes
                SET status=?, episode_url=?, ad_count=?, ads_removed_seconds=?,
                    original_duration_seconds=?, final_duration_seconds=?,
                    ad_segments=?, completed_at=?, updated_at=?
                WHERE feed_guid=? AND episode_guid=?
                """,
                (
                    EpisodeStatus.COMPLETED.value,
                    episode_url,
                    len(ad_segments),
                    ads_removed,
                    original_duration_seconds,
                    final_duration_seconds,
                    ad_segments_json,
                    now,
                    now,
                    feed_metadata.guid,
                    episode_metadata.guid,
                ),
            )

    def fail_episode_processing(
        self,
        feed_metadata: FeedMetadata,
        episode_metadata: EpisodeMetadata,
        error_message: str,
    ) -> None:
        now = self._now()
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE episodes
                SET status=?, error_message=?, failed_at=?, updated_at=?
                WHERE feed_guid=? AND episode_guid=?
                """,
                (
                    EpisodeStatus.FAILED.value,
                    error_message,
                    now,
                    now,
                    feed_metadata.guid,
                    episode_metadata.guid,
                ),
            )

    def get_podcasts(self) -> list[dict]:  # type: ignore[type-arg]
        with self._conn() as conn:
            return [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM podcasts ORDER BY updated_at DESC"
                ).fetchall()
            ]

    def get_episodes(
        self,
        status: str | None = None,
        feed_guid: str | None = None,
        limit: int = 50,
    ) -> list[dict]:  # type: ignore[type-arg]
        query = "SELECT * FROM episodes WHERE 1=1"
        params: list[str | int] = []
        if status:
            query += " AND status=?"
            params.append(status)
        if feed_guid:
            query += " AND feed_guid=?"
            params.append(feed_guid)
        query += " ORDER BY updated_at DESC LIMIT ?"
        params.append(limit)
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def get_episode(self, feed_guid: str, episode_guid: str) -> dict | None:  # type: ignore[type-arg]
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM episodes WHERE feed_guid=? AND episode_guid=?",
                (feed_guid, episode_guid),
            ).fetchone()
            return dict(row) if row else None

    def get_stats(self) -> dict:  # type: ignore[type-arg]
        with self._conn() as conn:
            total_podcasts = conn.execute("SELECT COUNT(*) FROM podcasts").fetchone()[0]
            by_status = {
                r[0]: r[1]
                for r in conn.execute(
                    "SELECT status, COUNT(*) FROM episodes GROUP BY status"
                ).fetchall()
            }
            agg = conn.execute(
                """SELECT COALESCE(SUM(ad_count), 0), COALESCE(SUM(ads_removed_seconds), 0)
                   FROM episodes WHERE status='completed'"""
            ).fetchone()
        return {
            "total_podcasts": total_podcasts,
            "total_episodes": sum(by_status.values()),
            "completed_episodes": by_status.get("completed", 0),
            "failed_episodes": by_status.get("failed", 0),
            "processing_episodes": by_status.get("processing", 0),
            "total_ads_removed": agg[0],
            "total_ads_removed_seconds": float(agg[1]),
        }
