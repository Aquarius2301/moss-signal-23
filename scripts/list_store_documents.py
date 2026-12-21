from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="List documents in a Gemini File Search store (useful to see which articles were uploaded)."
    )
    parser.add_argument(
        "--store-name",
        default="",
        help="Gemini File Search store name. If omitted, uses GEMINI_FILE_SEARCH_STORE_NAME or state manifest.",
    )
    parser.add_argument(
        "--state-path",
        default="data/state/manifest.json",
        help="Manifest path used as fallback source for store_name (default: data/state/manifest.json).",
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to env file (default: .env).",
    )
    parser.add_argument(
        "--filter",
        default="",
        help="Only show documents whose display name contains this text (case-insensitive).",
    )
    parser.add_argument(
        "--name-only",
        action="store_true",
        help="Print only document display names (one per line).",
    )
    return parser.parse_args(argv)


def resolve_store_name(args: argparse.Namespace) -> str:
    store_name = (args.store_name or "").strip()
    if store_name:
        return store_name

    env_store = (os.getenv("GEMINI_FILE_SEARCH_STORE_NAME") or "").strip()
    if env_store:
        return env_store

    state_path = Path(args.state_path)
    if not state_path.is_absolute():
        state_path = Path.cwd() / state_path
    if state_path.exists():
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Failed to read manifest: {state_path}: {exc}") from exc
        manifest_store = str(data.get("store_name") or "").strip()
        if manifest_store:
            return manifest_store

    raise ValueError(
        "No store name provided. Use --store-name, set GEMINI_FILE_SEARCH_STORE_NAME, "
        "or ensure state manifest contains store_name."
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    if args.env_file:
        load_dotenv(args.env_file, override=False)

    try:
        store_name = resolve_store_name(args)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY") or "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY (or API_KEY) is required.", file=sys.stderr)
        return 2

    client = genai.Client(api_key=api_key)
    try:
        docs = list(client.file_search_stores.documents.list(parent=store_name))
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: Failed to list documents for '{store_name}': {exc}", file=sys.stderr)
        return 1

    needle = (args.filter or "").strip().lower()
    if needle:
        docs = [d for d in docs if needle in (getattr(d, "display_name", "") or "").lower()]

    if args.name_only:
        for doc in docs:
            display_name = getattr(doc, "display_name", "") or ""
            if display_name:
                print(display_name)
        return 0

    print(f"STORE={store_name}")
    print(f"COUNT={len(docs)}")
    for doc in docs:
        name = getattr(doc, "name", "")
        display_name = getattr(doc, "display_name", "")
        mime_type = getattr(doc, "mime_type", "")
        state = getattr(doc, "state", "")
        print(f"- display_name={display_name} | name={name} | mime_type={mime_type} | state={state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
