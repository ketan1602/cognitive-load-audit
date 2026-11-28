"""The live model: any OpenAI-compatible chat API, configured only from the environment."""

from __future__ import annotations

import os
from pathlib import Path

import truststore
from dotenv import load_dotenv

REQUIRED = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL")


def load_env() -> None:
    """Read .env from the working directory and trust the operating system's certificate store."""
    load_dotenv(Path.cwd() / ".env")
    truststore.inject_into_ssl()


def missing() -> list[str]:
    return [name for name in REQUIRED if not os.environ.get(name, "").strip()]


def require() -> None:
    """Stop before any run if the model is not configured. There is no fallback and no stub."""
    if absent := missing():
        raise SystemExit(f"{', '.join(absent)} must be set in .env (see .env.example)")


def model_name() -> str:
    return os.environ["LLM_MODEL"].strip()


def make_client():
    from openai import AsyncOpenAI

    return AsyncOpenAI(
        api_key=os.environ["LLM_API_KEY"].strip(), base_url=os.environ["LLM_BASE_URL"].strip()
    )
