from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
\u2022 Tone: helpful, factual, concise.
\u2022 Only answer using the uploaded docs.
\u2022 Max 5 bullet points; else link to the doc.
\u2022 Cite up to 3 \"Article URL:\" lines per reply."""


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ask OptiBot using Gemini File Search grounding (calls API directly)."
    )
    parser.add_argument(
        "question",
        nargs="?",
        default="How do I add a YouTube video?",
        help="Question to ask (default: assignment sanity-check question).",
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
        "--model",
        default="",
        help="Gemini model name (default: GEMINI_MODEL env or gemini-2.0-flash).",
    )
    parser.add_argument(
        "--api-version",
        default="",
        help="Gemini API version (optional, e.g. v1beta). Useful for some models/features.",
    )
    parser.add_argument(
        "--show-sources",
        action="store_true",
        help="Print grounding metadata/sources returned by the API (for debugging citations).",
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


def _to_dict(value: object) -> object:
    """Best-effort conversion of SDK objects to JSON-serializable data."""
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_to_dict(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _to_dict(v) for k, v in value.items()}
    if hasattr(value, "model_dump"):
        try:
            return value.model_dump(mode="json")
        except Exception:  # noqa: BLE001
            pass
    if hasattr(value, "to_dict"):
        try:
            return value.to_dict()
        except Exception:  # noqa: BLE001
            pass
    if hasattr(value, "__dict__"):
        try:
            return {k: _to_dict(v) for k, v in vars(value).items() if not k.startswith("_")}
        except Exception:  # noqa: BLE001
            pass
    return str(value)


def print_sources(response: object) -> None:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        print("\n[SOURCES] No candidates returned.")
        return

    grounding = getattr(candidates[0], "grounding_metadata", None)
    if grounding is None:
        print("\n[SOURCES] No grounding metadata returned (model may not have used File Search).")
        return

    data = _to_dict(grounding)
    print("\n[SOURCES] Grounding metadata:")
    print(json.dumps(data, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    if args.env_file:
        load_dotenv(args.env_file, override=False)

    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY") or "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY (or API_KEY) is required.", file=sys.stderr)
        return 2

    try:
        store_name = resolve_store_name(args)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    model = (args.model or os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()
    question = args.question.strip()
    if not question:
        print("ERROR: question must not be empty.", file=sys.stderr)
        return 2

    client_kwargs: dict[str, str] = {"api_key": api_key}
    if args.api_version.strip():
        client_kwargs["http_options"] = types.HttpOptions(api_version=args.api_version.strip())
    client = genai.Client(**client_kwargs)
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[
            types.Tool(
                file_search=types.FileSearch(file_search_store_names=[store_name])
            )
        ],
    )

    try:
        response = client.models.generate_content(
            model=model,
            contents=question,
            config=config,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: Gemini API call failed: {exc}", file=sys.stderr)
        return 1

    text = (getattr(response, "text", None) or "").strip()
    if not text:
        print("ERROR: Empty response from model.", file=sys.stderr)
        if args.show_sources:
            print_sources(response)
        return 1

    print(f"[store] {store_name}")
    print(f"[model] {model}")
    print(f"[question] {question}")
    print()
    print(text)

    if args.show_sources:
        print_sources(response)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
