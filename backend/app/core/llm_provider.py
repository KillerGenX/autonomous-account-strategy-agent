"""Dual-Mode LLM Client supporting Free Python Deterministic mode and Live BYOK (Gemini / OpenAI)."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.pii_guardrail import sanitize_pii


def _extract_json_block(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        try:
            return json.loads(fenced.group(1))
        except json.JSONDecodeError:
            pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return None


class LiveLLMClient:
    """Calls Gemini or OpenAI-compatible endpoints using user's BYOK credentials with PII redaction."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def resolve_provider(self, user_creds: dict[str, str] | None = None) -> tuple[str, str, str, str]:
        creds = user_creds or {}
        provider = creds.get("default_provider") or self.settings.llm_provider
        if provider == "gemini":
            api_key = creds.get("gemini_api_key") or self.settings.gemini_api_key
            model = creds.get("gemini_model") or self.settings.gemini_model
            return ("gemini", api_key, model, "")
        api_key = creds.get("openai_api_key") or self.settings.openai_api_key
        model = creds.get("openai_model") or self.settings.openai_model
        base_url = (creds.get("openai_base_url") or self.settings.openai_base_url).rstrip("/")
        return ("openai", api_key, model, base_url)

    def is_live_ready(self, user_creds: dict[str, str] | None = None) -> bool:
        _, api_key, _, _ = self.resolve_provider(user_creds)
        return bool(api_key)

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        user_creds: dict[str, str] | None = None,
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """Invoke BYOK LLM with pre-call PII redaction. Returns (parsed_json_or_none, meta)."""
        provider, api_key, model, base_url = self.resolve_provider(user_creds)
        if not api_key:
            return None, {"mode": "free_python", "reason": "No BYOK API key configured", "pii_redacted": 0}

        sanitized = sanitize_pii(user_prompt)
        meta: dict[str, Any] = {
            "provider": provider,
            "model": model,
            "pii_redacted": sanitized.total_redacted,
            "redacted_counts": sanitized.redacted_counts,
        }

        try:
            if provider == "gemini":
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent?key={api_key}"
                )
                payload = {
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": sanitized.sanitized_text}]}],
                    "generationConfig": {
                        "temperature": 0.3,
                        "responseMimeType": "application/json",
                    },
                }
                with httpx.Client(timeout=45.0) as client:
                    resp = client.post(url, json=payload)
                if resp.status_code != 200:
                    meta["error"] = f"Gemini HTTP {resp.status_code}"
                    return None, meta
                data = resp.json()
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                parsed = _extract_json_block(text)
                meta["mode"] = "live_byok" if parsed else "fallback_free_python"
                return parsed, meta

            # OpenAI / OpenRouter / compatible endpoint
            url = f"{base_url}/chat/completions"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": model,
                "temperature": 0.3,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": sanitized.sanitized_text},
                ],
            }
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                meta["error"] = f"OpenAI-compatible HTTP {resp.status_code}"
                return None, meta
            text = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            parsed = _extract_json_block(text)
            meta["mode"] = "live_byok" if parsed else "fallback_free_python"
            return parsed, meta
        except Exception as exc:
            meta["error"] = str(exc)
            meta["mode"] = "fallback_free_python"
            return None, meta
