from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Delete a Gemini File Search store. Destructive operation; use with care."
    )
    parser.add_argument(
        "--store-name",
        default="",
        help="Gemini File Search store name (e.g. fileSearchStores/...). "
        "If omitted, uses GEMINI_FILE_SEARCH_STORE_NAME or state manifest.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Delete all File Search stores for the configured API key. Requires --yes.",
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
        "--force",
        action="store_true",
        help="Pass force=True to Gemini delete API (delete even if the store is not empty).",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Required confirmation flag. Without this flag, the script exits without deleting.",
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

    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY") or "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY (or API_KEY) is required.", file=sys.stderr)
        return 2

    client = genai.Client(api_key=api_key)
    config = types.DeleteFileSearchStoreConfig(force=bool(args.force))

    if args.all:
        try:
            stores = list(client.file_search_stores.list())
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR: Failed to list stores: {exc}", file=sys.stderr)
            return 1

        names = [str(getattr(store, "name", "") or "").strip() for store in stores]
        names = [name for name in names if name]
        if not names:
            print("No Gemini File Search stores found.")
            return 0

        if not args.yes:
            print("Refusing to delete without --yes confirmation.", file=sys.stderr)
            print(f"Target stores ({len(names)}):", file=sys.stderr)
            for name in names:
                print(f"- {name}", file=sys.stderr)
            print(
                "Re-run with: python scripts/delete_store.py --all --force --yes",
                file=sys.stderr,
            )
            return 2

        failed: list[str] = []
        for name in names:
            try:
                client.file_search_stores.delete(name=name, config=config)
                print(f"Deleted Gemini File Search store: {name}")
            except Exception as exc:  # noqa: BLE001
                print(f"ERROR: Failed to delete store '{name}': {exc}", file=sys.stderr)
                failed.append(name)

        if failed:
            print(f"ERROR: {len(failed)}/{len(names)} store deletions failed.", file=sys.stderr)
            return 1
        return 0

    try:
        store_name = resolve_store_name(args)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if not args.yes:
        print("Refusing to delete without --yes confirmation.", file=sys.stderr)
        print(f"Target store: {store_name}", file=sys.stderr)
        print(
            "Re-run with: python scripts/delete_store.py --store-name <name> --force --yes",
            file=sys.stderr,
        )
        return 2

    try:
        client.file_search_stores.delete(name=store_name, config=config)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: Failed to delete store '{store_name}': {exc}", file=sys.stderr)
        return 1

    print(f"Deleted Gemini File Search store: {store_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
