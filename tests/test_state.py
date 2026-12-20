from pathlib import Path

from src.models import ArticleRecord, Manifest
from src.state import classify_article, load_manifest, save_manifest, upsert_record


def test_classify_added_updated_skipped(tmp_path: Path):
    manifest = Manifest(version=1, baseline_timestamp="2026-01-01T00:00:00+00:00", articles={})
    assert classify_article(manifest, 1, "hash1", "2026-01-01T00:00:00Z") == "added"

    upsert_record(
        manifest,
        article_id=1,
        slug="a",
        url="https://example.com/a",
        title="A",
        updated_at="2026-01-01T00:00:00Z",
        content_hash="hash1",
        local_path="data/articles/a.md",
        mark_uploaded=True,
    )
    assert classify_article(manifest, 1, "hash1", "2026-01-02T00:00:00Z") == "skipped"
    assert classify_article(manifest, 1, "hash2", "2026-01-02T00:00:00Z") == "updated"


def test_manifest_round_trip(tmp_path: Path):
    path = tmp_path / "manifest.json"
    manifest = Manifest(version=1, baseline_timestamp="2026-01-01T00:00:00+00:00", store_name="stores/abc")
    upsert_record(
        manifest,
        article_id=10,
        slug="hello",
        url="https://example.com/hello",
        title="Hello",
        updated_at="2026-01-01T00:00:00Z",
        content_hash="h1",
        local_path="data/articles/hello.md",
        mark_uploaded=True,
    )
    save_manifest(path, manifest)

    loaded = load_manifest(path)
    assert loaded.store_name == "stores/abc"
    assert loaded.baseline_timestamp == "2026-01-01T00:00:00+00:00"
    assert "10" in loaded.articles
    record = loaded.articles["10"]
    assert isinstance(record, ArticleRecord)
    assert record.slug == "hello"
    assert record.content_hash == "h1"
    assert record.last_uploaded_at is not None
