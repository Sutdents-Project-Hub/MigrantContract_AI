"""Private Vercel service behind the Next.js site gate.

The hosted site fixes the model, reasoning effort and timeout so the teacher
only supplies OPENAI_API_KEY. Without a key the cloud mode stays off; setting
MIGRANT_PROVIDER=disabled turns it off again without removing the key.
Cloud requests are not capped per day or serialised; the site password and
the teacher's OpenAI spending limit are the controls.
"""

import os

from app.main import create_app
from app.providers.openai import OpenAIProvider, ProviderConfig

HOSTED_MODEL = "gpt-6.2-sol"
HOSTED_REASONING_EFFORT = "medium"
HOSTED_TIMEOUT_SECONDS = 100


def hosted_config() -> ProviderConfig:
    has_key = bool(os.getenv("OPENAI_API_KEY", "").strip())
    disabled = os.getenv("MIGRANT_PROVIDER", "").strip().lower() == "disabled"
    return ProviderConfig(
        provider="openai" if has_key and not disabled else "disabled",
        model=HOSTED_MODEL,
        timeout_seconds=HOSTED_TIMEOUT_SECONDS,
        reasoning_effort=HOSTED_REASONING_EFFORT,
    )


app = create_app(OpenAIProvider(hosted_config()), hosted=True, cloud_limits=False)
