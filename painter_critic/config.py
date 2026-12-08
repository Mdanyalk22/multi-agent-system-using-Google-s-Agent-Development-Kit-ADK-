"""Configuration: environment, model, constants."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

MODEL_ID = os.getenv("LEHMUS_MODEL_ID", "jwwqblcgkizlhxjjbkcp")
API_BASE = os.getenv("LEHMUS_API_BASE", "https://api.lehmus-ai.oulu.fi/v1")
API_KEY = os.getenv("LEHMUS_API_KEY", "")

MAX_ROUNDS = int(os.getenv("MAX_ROUNDS", "30"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", str(ROOT / "output")))

DEFAULT_SUBJECT = (
    "A cozy countryside scene at sunset: a small house with a red triangular roof, "
    "a brown door and two light-yellow windows, standing on a rolling green hill; "
    "a tree with a brown trunk and a round green crown to the right of the house; "
    "an orange-yellow sun low in the sky; a sky that fades from orange near the "
    "horizon to blue at the top; and two or three small white clouds."
)


def build_model():
    """Lehmus Gemma 4 31B through ADK's LiteLLM integration (OpenAI-compatible API)."""
    from google.adk.models.lite_llm import LiteLlm

    if not API_BASE or not API_KEY:
        raise RuntimeError(
            "LEHMUS_API_KEY must be set (copy .env.example to .env)."
        )
    # num_retries / timeout are passed through to litellm: survive short network/VPN hiccups.
    return LiteLlm(model=f"openai/{MODEL_ID}", api_base=API_BASE, api_key=API_KEY,
                   num_retries=5, timeout=180)
