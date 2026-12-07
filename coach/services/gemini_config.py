import os
from django.conf import settings
from google import genai
from google.genai import types


def get_gemini_api_key() -> str:
    """Resolve the server-side Gemini API key from Django settings or environment."""
    api_key = (
        getattr(settings, "GEMINI_API_KEY", "")
        or os.environ.get("GEMINI_API_KEY", "")
        or os.environ.get("GOOGLE_API_KEY", "")
    ).strip()

    if not api_key or api_key == "MY_GEMINI_API_KEY":
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in your environment "
            "or .env file (or in Settings > Secrets) to enable AI features."
        )

    # Keep GOOGLE_API_KEY synchronized for Google ADK runner calls
    os.environ.setdefault("GEMINI_API_KEY", api_key)
    os.environ.setdefault("GOOGLE_API_KEY", api_key)
    return api_key


def get_gemini_model() -> str:
    """Return the configured Gemini model identifier."""
    return (
        getattr(settings, "GEMINI_MODEL", "")
        or os.environ.get("GEMINI_MODEL", "")
        or "gemini-4-hydrogen"
    ).strip()


def get_genai_client() -> genai.Client:
    """Instantiate a server-side Google GenAI client."""
    return genai.Client(
        api_key=get_gemini_api_key(),
        http_options=types.HttpOptions(headers={"User-Agent": "aistudio-build"}),
    )
