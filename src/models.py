from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class Article:
    article_id: int
    title: str
    slug: str
    html_url: str
    body_html: str
    updated_at: str
    locale: str = "en-us"

    @property
    def url(self) -> str:
        return self.html_url


@dataclass
class ArticleRecord:
    article_id: int
    slug: str
    url: str
    title: str
    updated_at: str
    content_hash: str
    local_path: str
    remote_resource_name: str | None = None
    last_seen_at: str = ""
    last_uploaded_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ArticleRecord":
        return cls(
            article_id=int(data["article_id"]),
            slug=str(data["slug"]),
            url=str(data.get("url", "")),
            title=str(data.get("title", "")),
            updated_at=str(data.get("updated_at", "")),
            content_hash=str(data.get("content_hash", "")),
            local_path=str(data.get("local_path", "")),
            remote_resource_name=data.get("remote_resource_name"),
            last_seen_at=str(data.get("last_seen_at", "")),
            last_uploaded_at=data.get("last_uploaded_at"),
        )


@dataclass
class Manifest:
    version: int = 1
    baseline_timestamp: str = ""
    last_run_at: str | None = None
    store_name: str | None = None
    articles: dict[str, ArticleRecord] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "baseline_timestamp": self.baseline_timestamp,
            "last_run_at": self.last_run_at,
            "store_name": self.store_name,
            "articles": {k: v.to_dict() for k, v in self.articles.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Manifest":
        articles_raw = data.get("articles", {}) or {}
        articles = {
            str(article_id): ArticleRecord.from_dict(record)
            for article_id, record in articles_raw.items()
        }
        return cls(
            version=int(data.get("version", 1)),
            baseline_timestamp=str(data.get("baseline_timestamp", "")),
            last_run_at=data.get("last_run_at"),
            store_name=data.get("store_name"),
            articles=articles,
        )
