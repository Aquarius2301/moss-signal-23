from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from google import genai

from .logging_utils import get_logger

logger = get_logger(__name__)


class GeminiStoreManager:
    """Manage Gemini File Search store and document uploads.

    Uses the google-genai SDK. This module performs real API calls when invoked.
    """

    def __init__(self, api_key: str, store_name: str | None = None):
        self.client = genai.Client(api_key=api_key)
        self.store_name = store_name

    def ensure_store(self, display_name: str) -> str:
        if self.store_name:
            # Validate the configured store exists; if not, create a new one.
            try:
                store = self.client.file_search_stores.get(name=self.store_name)
                name = getattr(store, "name", None) or self.store_name
                logger.info("Using existing Gemini file search store", extra={"store_name": name})
                self.store_name = name
                return name
            except Exception as exc:  # noqa: BLE001 - SDK raises provider-specific errors
                logger.warning(
                    "Configured store not found or inaccessible; creating a new store",
                    extra={"configured_store_name": self.store_name, "error": str(exc)},
                )

        store = self.client.file_search_stores.create(config={"display_name": display_name})
        name = getattr(store, "name", None)
        if not name:
            raise RuntimeError("Gemini did not return a file search store name")
        self.store_name = name
        logger.info("Created Gemini file search store", extra={"store_name": name, "display_name": display_name})
        return name

    def upload_markdown(self, *, store_name: str, file_path: Path, display_name: str) -> dict[str, Any]:
        """Upload a markdown file to the File Search store and wait for completion."""
        operation = self.client.file_search_stores.upload_to_file_search_store(
            file=str(file_path),
            file_search_store_name=store_name,
            config={
                "display_name": display_name,
                "mime_type": "text/markdown",
            },
        )

        operation = self._wait_for_operation(operation)
        result: dict[str, Any] = {
            "store_name": store_name,
            "file_path": str(file_path),
            "display_name": display_name,
            "done": bool(getattr(operation, "done", True)),
        }

        # Best-effort extraction of useful identifiers/metadata for logs and state.
        op_name = getattr(operation, "name", None)
        if op_name:
            result["operation_name"] = op_name
        response = getattr(operation, "response", None)
        if response is not None:
            for attr in ("name", "document_name", "file_name"):
                value = getattr(response, attr, None)
                if value:
                    result[attr] = value
            # Some SDK versions expose dict-like metadata.
            if hasattr(response, "to_dict"):
                try:
                    result["response"] = response.to_dict()
                except Exception:  # noqa: BLE001
                    pass
        return result

    def _wait_for_operation(self, operation: Any, timeout_seconds: int = 300, poll_seconds: float = 2.0) -> Any:
        """Poll long-running operation until done or timeout."""
        deadline = time.time() + timeout_seconds
        current = operation
        while not bool(getattr(current, "done", False)):
            if time.time() >= deadline:
                raise TimeoutError("Timed out waiting for Gemini file search upload operation")
            time.sleep(poll_seconds)
            op_name = getattr(current, "name", None)
            if not op_name:
                # Some operations may be returned as already-complete objects.
                break
            current = self.client.operations.get(current)
        error = getattr(current, "error", None)
        if error:
            raise RuntimeError(f"Gemini upload operation failed: {error}")
        return current
