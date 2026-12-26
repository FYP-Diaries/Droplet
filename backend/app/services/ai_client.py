"""One way to talk to any AI model (Modules V and VIII).

Every model Droplet uses speaks the OpenAI chat API: Groq and Gemini for the
AI Agent step, and Ollama for the System Onboarding SLM. So switching models
is a change of address, key and model name in backend/.env, not of code.

Models, in the order they're tried (D-28):
  agent    Groq openai/gpt-oss-20b, then Gemini Flash-Lite if Groq fails
  slm      Ollama qwen3.5:2b now, droplet-slm once it's trained (D-30)
"""

import json
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict


class AISettings(BaseSettings):
    """Read from the same backend/.env as core/config.py."""

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash-lite"
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    AGENT_TIMEOUT_SECONDS: float = 30

    SLM_BASE_URL: str = "http://localhost:11434/v1"  # Ollama
    SLM_MODEL: str = "qwen3.5:2b"
    SLM_API_KEY: str = ""
    SLM_TIMEOUT_SECONDS: float = 60

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


ai_settings = AISettings()


class AIError(Exception):
    """A model couldn't answer. `message` is safe to show a non-technical user."""

    def __init__(self, category: str, message: str):
        super().__init__(message)
        self.category = category  # "ai", "rate_limit", "network" or "timeout"
        self.message = message


@dataclass(frozen=True)
class Model:
    name: str  # for messages and logs: "Groq", "Gemini", "Ollama"
    base_url: str
    api_key: str
    model: str
    timeout: float


def agent_models() -> list[Model]:
    """The AI Agent's models, best first. Only those with a key are used."""
    s = ai_settings
    models = [
        Model("Groq", s.GROQ_BASE_URL, s.GROQ_API_KEY, s.GROQ_MODEL, s.AGENT_TIMEOUT_SECONDS),
        Model("Gemini", s.GEMINI_BASE_URL, s.GEMINI_API_KEY, s.GEMINI_MODEL, s.AGENT_TIMEOUT_SECONDS),
    ]
    return [m for m in models if m.api_key]


def slm_model() -> Model:
    s = ai_settings
    return Model("Ollama", s.SLM_BASE_URL, s.SLM_API_KEY, s.SLM_MODEL, s.SLM_TIMEOUT_SECONDS)


def complete(
    model: Model,
    messages: list[dict[str, str]],
    *,
    max_tokens: int = 400,
    temperature: float = 0.2,
    json_schema: dict[str, Any] | None = None,
) -> str:
    """Sends a chat and returns the reply text (JSON text when json_schema is given)."""
    body: dict[str, Any] = {"model": model.model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
    if json_schema is not None:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": json_schema, "strict": True}}
    headers = {"Authorization": f"Bearer {model.api_key or 'not-needed'}"}
    try:
        with httpx.Client(timeout=model.timeout) as client:
            res = client.post(f"{model.base_url.rstrip('/')}/chat/completions", headers=headers, json=body)
    except httpx.TimeoutException as exc:
        raise AIError("timeout", "The AI model took too long to answer.") from exc
    except httpx.HTTPError as exc:
        raise AIError("network", "The AI model can't be reached right now.") from exc
    if res.status_code == 429:
        raise AIError("rate_limit", "The AI model is busy. Try again in a minute.")
    if res.status_code >= 400:
        raise AIError("ai", "The AI model couldn't answer this request.")
    try:
        return res.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise AIError("ai", "The AI model sent back an answer Droplet couldn't read.") from exc


def parse_json(raw: str) -> Any:
    """The JSON in a reply, or None. Tolerates a ```json fence around it."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[4:] if text.lower().startswith("json") else text
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None