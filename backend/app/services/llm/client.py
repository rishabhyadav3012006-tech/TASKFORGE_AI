"""Unified LLM client supporting OpenAI, Anthropic, Gemini, and deterministic local fallback."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings, get_settings


@dataclass
class LLMResponse:
    """Normalized response from an LLM provider."""

    content: str
    parsed_json: dict[str, Any] | None
    provider: str
    model: str
    used_fallback: bool = False
    error: str | None = None


class LLMClient:
    """Provider-agnostic LLM client with structured JSON output support."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def resolve_provider(self) -> str:
        """Determine which provider to use based on configuration and available keys."""
        configured = self.settings.llm_provider.lower().strip()
        if configured == "local":
            return "local"
        if configured == "openai" and self.settings.openai_api_key:
            return "openai"
        if configured == "anthropic" and self.settings.anthropic_api_key:
            return "anthropic"
        if configured == "gemini" and self.settings.gemini_api_key:
            return "gemini"
        if configured == "auto":
            if self.settings.openai_api_key:
                return "openai"
            if self.settings.anthropic_api_key:
                return "anthropic"
            if self.settings.gemini_api_key:
                return "gemini"
        return "local"

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
        seed: int | None = None,
    ) -> LLMResponse:
        """Call the active LLM provider expecting a JSON object response."""
        provider = self.resolve_provider()
        temp = self.settings.llm_temperature if temperature is None else temperature
        effective_seed = self.settings.llm_seed if seed is None else seed

        if provider == "local":
            return LLMResponse(
                content="",
                parsed_json=None,
                provider="local",
                model="deterministic-ast-v1",
                used_fallback=True,
            )

        try:
            if provider == "openai":
                raw = self._call_openai(system_prompt, user_prompt, temp, effective_seed)
            elif provider == "anthropic":
                raw = self._call_anthropic(system_prompt, user_prompt, temp)
            elif provider == "gemini":
                raw = self._call_gemini(system_prompt, user_prompt, temp, effective_seed)
            else:
                return LLMResponse(
                    content="",
                    parsed_json=None,
                    provider="local",
                    model="deterministic-ast-v1",
                    used_fallback=True,
                )

            parsed = self._extract_json(raw)
            return LLMResponse(
                content=raw,
                parsed_json=parsed,
                provider=provider,
                model=self.settings.llm_model,
                used_fallback=parsed is None,
                error=None if parsed is not None else "Invalid JSON returned by LLM",
            )
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            return LLMResponse(
                content="",
                parsed_json=None,
                provider=provider,
                model=self.settings.llm_model,
                used_fallback=True,
                error=str(exc),
            )

    def _call_openai(
        self, system_prompt: str, user_prompt: str, temperature: float, seed: int
    ) -> str:
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {self.settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.settings.llm_model,
                "temperature": temperature,
                "seed": seed,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=45.0,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def _call_anthropic(
        self, system_prompt: str, user_prompt: str, temperature: float
    ) -> str:
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.settings.anthropic_api_key or "",
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": self.settings.llm_model,
                "max_tokens": 2048,
                "temperature": temperature,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            },
            timeout=45.0,
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]

    def _call_gemini(
        self, system_prompt: str, user_prompt: str, temperature: float, seed: int
    ) -> str:
        model = self.settings.llm_model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        resp = httpx.post(
            url,
            params={"key": self.settings.gemini_api_key or ""},
            json={
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "seed": seed,
                    "responseMimeType": "application/json",
                },
            },
            timeout=45.0,
        )
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]

    def _extract_json(self, raw: str) -> dict[str, Any] | None:
        text = raw.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()
        try:
            loaded = json.loads(text)
            return loaded if isinstance(loaded, dict) else None
        except json.JSONDecodeError:
            return None
