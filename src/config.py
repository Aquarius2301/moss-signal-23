from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    gemini_api_key: str
    gemini_model: str
    gemini_file_search_store_name: str
    assistant_display_name: str
    help_center_base_url: str
    help_center_locale: str
    min_articles: int
    request_timeout_seconds: int
    max_retries: int
    log_level: str
    articles_dir: Path
    state_path: Path

    @property
    def help_center_api_base(self) -> str:
        base = self.help_center_base_url.rstrip("/")
        locale = self.help_center_locale.strip("/")
        return f"{base}/api/v2/help_center/{locale}"


def load_config(env_file: str | None = ".env") -> Config:
    """Load configuration from environment variables.

    Args:
        env_file: Optional .env file path. Existing process env vars take precedence.
    """
    if env_file:
        load_dotenv(env_file, override=False)

    root = Path.cwd()
    articles_dir = Path(os.getenv("ARTICLES_DIR", "data/articles"))
    state_path = Path(os.getenv("STATE_PATH", "data/state/manifest.json"))
    if not articles_dir.is_absolute():
        articles_dir = root / articles_dir
    if not state_path.is_absolute():
        state_path = root / state_path

    api_key = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("API_KEY", "").strip()

    return Config(
        gemini_api_key=api_key,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip(),
        gemini_file_search_store_name=os.getenv("GEMINI_FILE_SEARCH_STORE_NAME", "").strip(),
        assistant_display_name=os.getenv("ASSISTANT_DISPLAY_NAME", "OptiBot Mini").strip(),
        help_center_base_url=os.getenv("HELP_CENTER_BASE_URL", "https://support.optisigns.com").strip(),
        help_center_locale=os.getenv("HELP_CENTER_LOCALE", "en-us").strip(),
        min_articles=int(os.getenv("MIN_ARTICLES", "30")),
        request_timeout_seconds=int(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        max_retries=int(os.getenv("MAX_RETRIES", "3")),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        articles_dir=articles_dir,
        state_path=state_path,
    )


def validate_config(config: Config, require_gemini_key: bool = True) -> None:
    """Validate required configuration values."""
    errors: list[str] = []
    if require_gemini_key and not config.gemini_api_key:
        errors.append("GEMINI_API_KEY is required")
    if config.min_articles < 1:
        errors.append("MIN_ARTICLES must be >= 1")
    if config.request_timeout_seconds < 1:
        errors.append("REQUEST_TIMEOUT_SECONDS must be >= 1")
    if config.max_retries < 1:
        errors.append("MAX_RETRIES must be >= 1")
    if not config.help_center_base_url.startswith("http"):
        errors.append("HELP_CENTER_BASE_URL must be an HTTP(S) URL")
    if errors:
        raise ValueError("Invalid configuration: " + "; ".join(errors))
