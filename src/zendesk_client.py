from __future__ import annotations

import time
from typing import Any

import requests

from .logging_utils import get_logger
from .models import Article

logger = get_logger(__name__)


class ZendeskClient:
    def __init__(self, base_api_url: str, timeout_seconds: int = 30, max_retries: int = 3):
        self.base_api_url = base_api_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "optibot-mini-clone/1.0"})

    def _get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout_seconds)
                if response.status_code == 429 or 500 <= response.status_code < 600:
                    raise requests.HTTPError(
                        f"Retryable HTTP {response.status_code}: {response.text[:200]}",
                        response=response,
                    )
                response.raise_for_status()
                return response.json()
            except (requests.RequestException, ValueError) as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    break
                sleep_seconds = min(2 ** (attempt - 1), 8)
                logger.warning(
                    "Request failed, retrying",
                    extra={"url": url, "attempt": attempt, "sleep_seconds": sleep_seconds, "error": str(exc)},
                )
                time.sleep(sleep_seconds)
        assert last_error is not None
        raise last_error

    def fetch_articles(self, min_articles: int = 30) -> list[Article]:
        """Fetch published articles from Zendesk Help Center.

        Uses pagination and stops when we have at least min_articles.
        """
        articles: list[Article] = []
        seen_ids: set[int] = set()
        url = f"{self.base_api_url}/articles.json"
        params: dict[str, Any] | None = {"per_page": 100}

        while url and len(articles) < min_articles:
            payload = self._get_json(url, params=params)
            batch = payload.get("articles", [])
            if not batch:
                break

            for item in batch:
                if not isinstance(item, dict):
                    continue
                article_id = int(item.get("id"))
                if article_id in seen_ids:
                    continue
                # Keep only non-draft published content.
                if item.get("draft") is True:
                    continue
                body_html = item.get("body") or ""
                title = (item.get("title") or "").strip() or f"article-{article_id}"
                html_url = (item.get("html_url") or "").strip()
                slug = self._make_slug(item.get("name") or title, article_id)
                article = Article(
                    article_id=article_id,
                    title=title,
                    slug=slug,
                    html_url=html_url,
                    body_html=body_html,
                    updated_at=str(item.get("updated_at") or item.get("edited_at") or ""),
                    locale=str(item.get("locale") or "en-us"),
                )
                articles.append(article)
                seen_ids.add(article_id)

            next_page = payload.get("next_page")
            url = next_page if isinstance(next_page, str) and next_page else ""
            params = None  # next_page already contains query params

            logger.info(
                "Fetched articles page",
                extra={"total_so_far": len(articles), "next_page": bool(url)},
            )

        if len(articles) < min_articles:
            raise RuntimeError(
                f"Expected at least {min_articles} articles, but fetched only {len(articles)}"
            )

        # Deterministic order for stable runs/logs.
        articles.sort(key=lambda a: a.article_id)
        return articles

    @staticmethod
    def _make_slug(name: str, article_id: int) -> str:
        # Zendesk article 'name' is usually URL-friendly; keep it safe for filenames.
        value = (name or "").strip().lower()
        cleaned = []
        for ch in value:
            if ch.isalnum() or ch in {"-", "_"}:
                cleaned.append(ch)
            elif ch.isspace():
                cleaned.append("-")
        slug = "".join(cleaned).strip("-")
        while "--" in slug:
            slug = slug.replace("--", "-")
        if not slug:
            slug = f"article-{article_id}"
        return slug[:120]
