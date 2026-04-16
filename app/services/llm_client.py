"""
LLM client abstraction.
Supports: Ollama (local) and Google Gemini (cloud).
Provider and model are resolved at call time from settings.
"""
from __future__ import annotations

import json
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class OllamaClient:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.7) -> str:
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature},
        }
        with httpx.Client(timeout=300) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json().get("response", "").strip()

    def list_models(self) -> list[str]:
        try:
            with httpx.Client(timeout=10) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                return [m["name"] for m in resp.json().get("models", [])]
        except Exception as exc:
            logger.warning("Cannot list Ollama models: %s", exc)
            return []


class GeminiClient:
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.2) -> str:
        from google import genai
        from google.genai import types as genai_types
        import os
        os.environ["GOOGLE_API_KEY"] = self.api_key
        client = genai.Client()
        resp = client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=2048,
            ),
        )
        return (resp.text or "").strip()

    def list_models(self) -> list[str]:
        return [
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
        ]


def get_llm_client(settings: dict[str, str], role: str = "default") -> OllamaClient | GeminiClient:
    """
    Build the right client based on settings.
    role: 'question_gen' | 'evaluator' | 'default'
    If role-specific model is set, it overrides the global model.
    """
    provider = settings.get("llm_provider", "ollama")

    if provider == "google":
        base_model = settings.get("google_model", "gemini-2.0-flash")
        role_model = settings.get(f"{role}_model", "").strip()
        model = role_model or base_model
        return GeminiClient(
            api_key=settings.get("google_api_key", ""),
            model=model,
        )
    else:
        base_model = settings.get("ollama_model", "llama3.2")
        role_model = settings.get(f"{role}_model", "").strip()
        model = role_model or base_model
        return OllamaClient(
            base_url=settings.get("ollama_base_url", "http://localhost:11434"),
            model=model,
        )
