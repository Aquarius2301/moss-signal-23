from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import Config
from .converter import compute_content_hash, html_to_markdown, markdown_filename
from .gemini_store import GeminiStoreManager
from .logging_utils import get_logger
from .models import Article, Manifest, utc_now_iso
from .state import classify_article, load_manifest, save_manifest, upsert_record
from .zendesk_client import ZendeskClient

logger = get_logger(__name__)


def _relative_path(path: Path) -> str:
    """Return a stable repo-relative path when possible."""
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except Exception:
        return path.as_posix()


@dataclass
class RunSummary:
    scanned: int = 0
    added: int = 0
    updated: int = 0
    skipped: int = 0
    uploaded_files: int = 0
    failed_uploads: int = 0
    store_name: str | None = None

    def to_dict(self) -> dict[str, int | str | None]:
        return {
            "scanned": self.scanned,
            "added": self.added,
            "updated": self.updated,
            "skipped": self.skipped,
            "uploaded_files": self.uploaded_files,
            "failed_uploads": self.failed_uploads,
            "store_name": self.store_name,
        }


def run_pipeline(config: Config, *, upload: bool = True, dry_run: bool = False) -> RunSummary:
    """Run scrape -> convert -> delta detect -> upload pipeline.

    Args:
        config: Loaded configuration.
        upload: When False, skip Gemini upload (useful for local scrape/convert verification).
        dry_run: When True, do not write manifest or upload; still writes markdown files.
    """
    config.articles_dir.mkdir(parents=True, exist_ok=True)
    config.state_path.parent.mkdir(parents=True, exist_ok=True)

    manifest = load_manifest(config.state_path)
    summary = RunSummary(store_name=manifest.store_name)

    client = ZendeskClient(
        base_api_url=config.help_center_api_base,
        timeout_seconds=config.request_timeout_seconds,
        max_retries=config.max_retries,
    )
    articles = client.fetch_articles(min_articles=config.min_articles)
    summary.scanned = len(articles)
    logger.info("Fetched articles", extra={"count": len(articles)})

    store_manager: GeminiStoreManager | None = None
    store_name = manifest.store_name or config.gemini_file_search_store_name or None
    if upload:
        if not config.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required when upload is enabled")
        store_manager = GeminiStoreManager(api_key=config.gemini_api_key, store_name=store_name)
        store_name = store_manager.ensure_store(config.assistant_display_name)
        manifest.store_name = store_name
        summary.store_name = store_name

    for article in articles:
        status, upload_ok = _process_article(
            article=article,
            manifest=manifest,
            config=config,
            store_manager=store_manager,
            store_name=store_name,
            upload=upload,
            dry_run=dry_run,
        )
        if status == "added":
            summary.added += 1
        elif status == "updated":
            summary.updated += 1
        elif status == "skipped":
            summary.skipped += 1

        if upload_ok:
            summary.uploaded_files += 1
        if upload and status in {"added", "updated"} and not upload_ok:
            summary.failed_uploads += 1

    # Persist manifest only when not a dry run.
    if not dry_run:
        save_manifest(config.state_path, manifest)

    logger.info("Run summary", extra=summary.to_dict())
    if summary.failed_uploads > 0:
        raise RuntimeError(f"{summary.failed_uploads} article uploads failed")
    return summary


def _process_article(
    *,
    article: Article,
    manifest: Manifest,
    config: Config,
    store_manager: GeminiStoreManager | None,
    store_name: str | None,
    upload: bool,
    dry_run: bool,
) -> tuple[str, bool]:
    markdown = html_to_markdown(article, base_url=config.help_center_base_url)
    content_hash = compute_content_hash(markdown)
    status = classify_article(
        manifest=manifest,
        article_id=article.article_id,
        content_hash=content_hash,
        updated_at=article.updated_at,
    )

    filename = markdown_filename(article.slug)
    local_path = config.articles_dir / filename
    local_path.write_text(markdown, encoding="utf-8")

    record = upsert_record(
        manifest,
        article_id=article.article_id,
        slug=article.slug,
        url=article.html_url,
        title=article.title,
        updated_at=article.updated_at,
        content_hash=content_hash,
        local_path=_relative_path(local_path),
        remote_resource_name=None,
        mark_uploaded=False,
    )

    if status == "skipped":
        logger.info(
            "Article skipped (unchanged)",
            extra={"article_id": article.article_id, "slug": article.slug, "url": article.html_url},
        )
        return "skipped", False

    if not upload:
        logger.info(
            "Article processed without upload",
            extra={"article_id": article.article_id, "slug": article.slug, "status": status, "path": str(local_path)},
        )
        return status, False

    if store_manager is None or not store_name:
        raise RuntimeError("Gemini store manager is not initialized")

    try:
        result = store_manager.upload_markdown(
            store_name=store_name,
            file_path=local_path,
            display_name=f"{article.slug}.md",
        )
        remote_name = (
            result.get("document_name")
            or result.get("file_name")
            or result.get("name")
            or result.get("operation_name")
        )
        record.remote_resource_name = remote_name
        record.last_uploaded_at = utc_now_iso()
        logger.info(
            "Article uploaded",
            extra={
                "article_id": article.article_id,
                "slug": article.slug,
                "status": status,
                "store_name": store_name,
                "remote_resource_name": remote_name,
                "operation_name": result.get("operation_name"),
            },
        )
        return status, True
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Article upload failed",
            extra={
                "article_id": article.article_id,
                "slug": article.slug,
                "status": status,
                "error": str(exc),
            },
        )
        # Keep local markdown + hash in manifest so content can be retried on next run.
        record.last_uploaded_at = None
        return status, False
