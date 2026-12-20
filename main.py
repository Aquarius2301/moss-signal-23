from __future__ import annotations

import argparse
import sys

from src.config import load_config, validate_config
from src.logging_utils import get_logger, setup_logging
from src.pipeline import run_pipeline


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape OptiSigns support articles and sync to Gemini File Search store.")
    parser.add_argument("--skip-upload", action="store_true", help="Scrape/convert/detect delta only; do not upload to Gemini.")
    parser.add_argument("--dry-run", action="store_true", help="Do not persist manifest changes and do not upload.")
    parser.add_argument("--env-file", default=".env", help="Path to env file (default: .env).")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    config = load_config(env_file=args.env_file)
    setup_logging(config.log_level)
    logger = get_logger(__name__)

    upload = not args.skip_upload and not args.dry_run
    try:
        validate_config(config, require_gemini_key=upload)
        logger.info(
            "Starting run",
            extra={
                "upload": upload,
                "dry_run": args.dry_run,
                "help_center_api_base": config.help_center_api_base,
                "min_articles": config.min_articles,
                "articles_dir": str(config.articles_dir),
                "state_path": str(config.state_path),
            },
        )
        summary = run_pipeline(config, upload=upload, dry_run=args.dry_run)
        logger.info("Run completed", extra=summary.to_dict())
        return 0
    except Exception as exc:  # noqa: BLE001
        logger.error("Run failed", extra={"error": str(exc)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
