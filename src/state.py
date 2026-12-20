from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .models import ArticleRecord, Manifest, utc_now_iso


@dataclass
class DeltaResult:
    added: list[str]
    updated: list[str]
    skipped: list[str]


def load_manifest(path: Path) -> Manifest:
    if not path.exists():
        return Manifest(version=1, baseline_timestamp=utc_now_iso(), last_run_at=None, store_name=None, articles={})
    data = json.loads(path.read_text(encoding="utf-8"))
    manifest = Manifest.from_dict(data)
    if not manifest.baseline_timestamp:
        manifest.baseline_timestamp = utc_now_iso()
    return manifest


def save_manifest(path: Path, manifest: Manifest) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest.last_run_at = utc_now_iso()
    path.write_text(json.dumps(manifest.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def classify_article(
    manifest: Manifest,
    article_id: int,
    content_hash: str,
    updated_at: str,
) -> str:
    """Classify an article as added/updated/skipped.

    Uses content hash as the primary signal. Articles that were seen but never
    successfully uploaded are treated as updated so uploads can be retried.
    """
    key = str(article_id)
    existing = manifest.articles.get(key)
    if existing is None:
        return "added"
    if existing.content_hash != content_hash:
        return "updated"
    if not existing.last_uploaded_at:
        return "updated"
    # Content is identical and was uploaded before; metadata-only changes do not trigger re-upload.
    _ = updated_at
    return "skipped"


def upsert_record(
    manifest: Manifest,
    *,
    article_id: int,
    slug: str,
    url: str,
    title: str,
    updated_at: str,
    content_hash: str,
    local_path: str,
    remote_resource_name: str | None = None,
    mark_uploaded: bool = False,
) -> ArticleRecord:
    key = str(article_id)
    now = utc_now_iso()
    existing = manifest.articles.get(key)
    record = ArticleRecord(
        article_id=article_id,
        slug=slug,
        url=url,
        title=title,
        updated_at=updated_at,
        content_hash=content_hash,
        local_path=local_path,
        remote_resource_name=remote_resource_name if remote_resource_name is not None else (existing.remote_resource_name if existing else None),
        last_seen_at=now,
        last_uploaded_at=now if mark_uploaded else (existing.last_uploaded_at if existing else None),
    )
    manifest.articles[key] = record
    return record


def mark_uploaded(manifest: Manifest, article_id: int, remote_resource_name: str | None = None) -> None:
    key = str(article_id)
    record = manifest.articles.get(key)
    if not record:
        return
    record.last_uploaded_at = utc_now_iso()
    if remote_resource_name:
        record.remote_resource_name = remote_resource_name
