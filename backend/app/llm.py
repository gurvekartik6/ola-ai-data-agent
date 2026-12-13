"""Provider boundary: local model support; external service only for eligible deployments."""
import json
import httpx
from config.settings import get_settings

def generate(system:str,prompt:str,*,structured=False)->str:
    s=get_settings()
    if s.ai_provider=="ollama":
        if not s.local_model:
            raise RuntimeError("Local model is not configured.")
        body={"model":s.local_model,"messages":[{"role":"system","content":system},{"role":"user","content":prompt}],
              "stream":False,"options":{"temperature":0,"num_predict":2048}}
        if structured:
            body["format"]="json"
        # Fixed loopback endpoint: no arbitrary remote URLs or proxy routing.
        with httpx.Client(timeout=90,trust_env=False) as client:
            response=client.post("http://127.0.0.1:11434/api/chat",json=body)
            response.raise_for_status()
            text=response.json()["message"]["content"]
    elif s.ai_provider=="gemini":
        from google import genai
        from google.genai import types
        if not s.google_api_key or not s.gemini_model:
            raise RuntimeError("External AI provider is not configured.")
        with genai.Client(api_key=s.google_api_key.get_secret_value(),http_options=types.HttpOptions(timeout=30000)) as client:
            response=client.models.generate_content(model=s.gemini_model,contents=prompt,
                config=types.GenerateContentConfig(system_instruction=system,temperature=0,
                    response_mime_type="application/json" if structured else "text/plain",max_output_tokens=2048))
            text=response.text
    else:
        raise RuntimeError("Built-in analysis does not require a model.")
    if not isinstance(text,str) or not text.strip():
        raise RuntimeError("Provider returned no text.")
    return text.strip()
