import pytest

from src.config import Config, validate_config


def make_config(**overrides):
    base = dict(
        gemini_api_key="key",
        gemini_model="gemini-2.0-flash",
        gemini_file_search_store_name="",
        assistant_display_name="OptiBot",
        help_center_base_url="https://support.optisigns.com",
        help_center_locale="en-us",
        min_articles=30,
        request_timeout_seconds=30,
        max_retries=3,
        log_level="INFO",
        articles_dir=__import__("pathlib").Path("data/articles"),
        state_path=__import__("pathlib").Path("data/state/manifest.json"),
    )
    base.update(overrides)
    return Config(**base)


def test_validate_config_requires_key_when_upload_enabled():
    cfg = make_config(gemini_api_key="")
    with pytest.raises(ValueError):
        validate_config(cfg, require_gemini_key=True)
    validate_config(cfg, require_gemini_key=False)


def test_validate_config_rejects_bad_values():
    with pytest.raises(ValueError):
        validate_config(make_config(min_articles=0))
    with pytest.raises(ValueError):
        validate_config(make_config(help_center_base_url="ftp://x"))
