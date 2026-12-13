"""Gemini adapter; model and credentials are supplied through configuration."""
from google import genai
from google.genai import types
from config.settings import get_settings

def generate(system: str, prompt: str) -> str:
    settings = get_settings()
    if not settings.google_api_key or not settings.gemini_model:
        raise RuntimeError("AI provider is not configured.")
    client = genai.Client(api_key=settings.google_api_key.get_secret_value(),
                          http_options=types.HttpOptions(timeout=20000))
    response = client.models.generate_content(
        model=settings.gemini_model, contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system, temperature=0)
    )
    if not response.text:
        raise RuntimeError("AI provider returned no text.")
    return response.text.strip()
