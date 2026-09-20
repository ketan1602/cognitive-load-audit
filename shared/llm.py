from __future__ import annotations

import os

_DEFAULT_MODEL = "openai/gpt-oss-120b"


def get_model() -> str:
    return os.environ.get("AIR_MODEL", _DEFAULT_MODEL)


def get_api_key() -> str:
    key = os.environ.get("AIREFINERY_API_KEY", "").strip()
    if not key:
        raise OSError(
            "AIREFINERY_API_KEY must be set (see .env.example). "
            "Model catalog: https://sdk.airefinery.accenture.com/distiller/model_catalog/"
        )
    return key


def strip_markdown(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) >= 2:
            inner = parts[1].strip()
            if inner.startswith("json"):
                inner = inner[4:].strip()
            return inner
    return text
