from __future__ import annotations

import argparse
import os
import sys

from dotenv import load_dotenv
from google import genai


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="List Gemini File Search stores for the configured API key.")
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to env file (default: .env).",
    )
    parser.add_argument(
        "--name-only",
        action="store_true",
        help="Print only store names (one per line).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    if args.env_file:
        load_dotenv(args.env_file, override=False)

    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY") or "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY (or API_KEY) is required.", file=sys.stderr)
        return 2

    client = genai.Client(api_key=api_key)
    try:
        stores = list(client.file_search_stores.list())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: Failed to list stores: {exc}", file=sys.stderr)
        return 1

    if args.name_only:
        for store in stores:
            name = getattr(store, "name", "")
            if name:
                print(name)
        return 0

    print(f"COUNT={len(stores)}")
    for store in stores:
        name = getattr(store, "name", "")
        display_name = getattr(store, "display_name", "")
        create_time = getattr(store, "create_time", "")
        print(f"- name={name} | display_name={display_name} | create_time={create_time}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
