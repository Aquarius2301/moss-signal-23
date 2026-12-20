from pathlib import Path

from src.config import Config
from src.pipeline import run_pipeline


class FakeStoreManager:
    def __init__(self, api_key: str, store_name: str | None = None):
        self.api_key = api_key
        self.store_name = store_name
        self.uploaded: list[str] = []
        self.ensure_calls = 0

    def ensure_store(self, display_name: str) -> str:
        self.ensure_calls += 1
        self.store_name = self.store_name or "stores/fake-store"
        return self.store_name

    def upload_markdown(self, *, store_name: str, file_path: Path, display_name: str):
        self.uploaded.append(file_path.name)
        return {
            "store_name": store_name,
            "file_path": str(file_path),
            "display_name": display_name,
            "operation_name": f"operations/{file_path.stem}",
            "document_name": f"documents/{file_path.stem}",
        }


class FakeZendeskClient:
    def __init__(self, articles):
        self._articles = articles

    def fetch_articles(self, min_articles: int = 30):
        return list(self._articles)


def make_config(tmp_path: Path) -> Config:
    return Config(
        gemini_api_key="test-key",
        gemini_model="gemini-2.0-flash",
        gemini_file_search_store_name="",
        assistant_display_name="OptiBot Mini",
        help_center_base_url="https://support.optisigns.com",
        help_center_locale="en-us",
        min_articles=1,
        request_timeout_seconds=10,
        max_retries=2,
        log_level="INFO",
        articles_dir=tmp_path / "articles",
        state_path=tmp_path / "state" / "manifest.json",
    )


def make_article(article_id: int, slug: str, title: str, body: str, updated_at: str):
    from src.models import Article

    return Article(
        article_id=article_id,
        title=title,
        slug=slug,
        html_url=f"https://support.optisigns.com/hc/en-us/articles/{article_id}-{slug}",
        body_html=body,
        updated_at=updated_at,
    )


def test_pipeline_uploads_only_delta(monkeypatch, tmp_path: Path):
    articles = [
        make_article(1, "a", "A", "<p>Hello</p>", "2026-01-01T00:00:00Z"),
        make_article(2, "b", "B", "<p>World</p>", "2026-01-01T00:00:00Z"),
    ]
    fake_store = FakeStoreManager(api_key="test-key")

    monkeypatch.setattr("src.pipeline.ZendeskClient", lambda *args, **kwargs: FakeZendeskClient(articles))
    monkeypatch.setattr("src.pipeline.GeminiStoreManager", lambda **kwargs: fake_store)

    config = make_config(tmp_path)
    summary1 = run_pipeline(config, upload=True, dry_run=False)
    assert summary1.added == 2
    assert summary1.updated == 0
    assert summary1.skipped == 0
    assert summary1.uploaded_files == 2
    assert fake_store.uploaded == ["a.md", "b.md"]

    # Second run with identical content should skip and upload nothing.
    summary2 = run_pipeline(config, upload=True, dry_run=False)
    assert summary2.added == 0
    assert summary2.updated == 0
    assert summary2.skipped == 2
    assert summary2.uploaded_files == 0
    assert fake_store.uploaded == ["a.md", "b.md"]


def test_pipeline_retries_previously_unuploaded_article(monkeypatch, tmp_path: Path):
    articles = [make_article(1, "a", "A", "<p>Hello</p>", "2026-01-01T00:00:00Z")]

    monkeypatch.setattr("src.pipeline.ZendeskClient", lambda *args, **kwargs: FakeZendeskClient(articles))
    config = make_config(tmp_path)

    # First run: scrape only, no upload.
    summary1 = run_pipeline(config, upload=False, dry_run=False)
    assert summary1.added == 1
    assert summary1.uploaded_files == 0

    # Second run: upload enabled; article was seen but never uploaded, so it should be uploaded.
    fake_store = FakeStoreManager(api_key="test-key")
    monkeypatch.setattr("src.pipeline.GeminiStoreManager", lambda **kwargs: fake_store)
    summary2 = run_pipeline(config, upload=True, dry_run=False)
    assert summary2.updated == 1
    assert summary2.uploaded_files == 1
    assert fake_store.uploaded == ["a.md"]
