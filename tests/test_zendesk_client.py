import requests

from src.zendesk_client import ZendeskClient


class FakeResponse:
    def __init__(self, status_code, payload, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


def test_fetch_articles_retries_then_succeeds(monkeypatch):
    client = ZendeskClient(base_api_url="https://support.optisigns.com/api/v2/help_center/en-us", timeout_seconds=1, max_retries=3)
    calls = {"count": 0}

    def fake_get(url, params=None, timeout=None):
        calls["count"] += 1
        if calls["count"] == 1:
            return FakeResponse(500, {}, text="server error")
        return FakeResponse(
            200,
            {
                "articles": [
                    {
                        "id": i,
                        "name": f"article-{i}",
                        "title": f"Article {i}",
                        "html_url": f"https://support.optisigns.com/hc/en-us/articles/{i}-article-{i}",
                        "body": "<p>Hello</p>",
                        "updated_at": "2026-01-01T00:00:00Z",
                        "draft": False,
                    }
                    for i in range(1, 31)
                ],
                "next_page": None,
            },
        )

    monkeypatch.setattr(client.session, "get", fake_get)
    monkeypatch.setattr("src.zendesk_client.time.sleep", lambda *_: None)

    articles = client.fetch_articles(min_articles=30)
    assert len(articles) == 30
    assert calls["count"] == 2
