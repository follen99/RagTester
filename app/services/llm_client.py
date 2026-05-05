"""
LLM client abstraction.
Supports: Ollama (local) and Google Gemini (cloud).
Provider and model are resolved at call time from settings.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        now = time.monotonic()
        self._minute_start = now
        self._day_start = now
        self._minute_requests = 0
        self._day_requests = 0
        self._minute_tokens = 0

    def _reset_if_needed(self, now: float) -> None:
        if now - self._minute_start >= 60:
            self._minute_start = now
            self._minute_requests = 0
            self._minute_tokens = 0
        if now - self._day_start >= 86400:
            self._day_start = now
            self._day_requests = 0

    def consume(self, tpm_limit: int, rpm_limit: int, rpd_limit: int, tokens: int) -> None:
        if tpm_limit <= 0 and rpm_limit <= 0 and rpd_limit <= 0:
            return

        while True:
            wait_seconds = 0.0
            now = time.monotonic()
            with self._lock:
                self._reset_if_needed(now)

                if tpm_limit > 0 and self._minute_tokens + tokens > tpm_limit:
                    wait_seconds = max(wait_seconds, (self._minute_start + 60) - now)
                if rpm_limit > 0 and self._minute_requests + 1 > rpm_limit:
                    wait_seconds = max(wait_seconds, (self._minute_start + 60) - now)
                if rpd_limit > 0 and self._day_requests + 1 > rpd_limit:
                    wait_seconds = max(wait_seconds, (self._day_start + 86400) - now)

                if wait_seconds <= 0:
                    self._minute_requests += 1
                    self._day_requests += 1
                    self._minute_tokens += tokens
                    return

            time.sleep(wait_seconds)

    def add_output_tokens(self, tokens: int) -> None:
        if tokens <= 0:
            return
        now = time.monotonic()
        with self._lock:
            self._reset_if_needed(now)
            self._minute_tokens += tokens


_rate_limiter = RateLimiter()


def _estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 4)


def _get_rate_limits(settings: dict[str, str]) -> tuple[int, int, int]:
    def _to_int(value: Any) -> int:
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return 0

    tpm = _to_int(settings.get("llm_tpm", 0))
    rpm = _to_int(settings.get("llm_rpm", 0))
    rpd = _to_int(settings.get("llm_rpd", 0))
    return max(0, tpm), max(0, rpm), max(0, rpd)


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


def generate_with_limits(client: OllamaClient | GeminiClient, settings: dict[str, str], prompt: str, temperature: float) -> str:
    tpm, rpm, rpd = _get_rate_limits(settings)
    prompt_tokens = _estimate_tokens(prompt)
    _rate_limiter.consume(tpm, rpm, rpd, prompt_tokens)
    response = client.generate(prompt, temperature=temperature)
    _rate_limiter.add_output_tokens(_estimate_tokens(response))
    return response
