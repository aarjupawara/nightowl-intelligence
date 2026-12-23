"""Optional grounded LLM explainer adapter (strictly optional — zero API key required)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


def detect_llm_provider() -> tuple[str | None, str | None]:
    """Check environment variables for an optional LLM provider key (never logs or exposes key)."""
    if os.environ.get("OPENAI_API_KEY"):
        return "openai", os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini", os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    return None, None


def is_llm_active() -> bool:
    provider, _ = detect_llm_provider()
    return provider is not None


def explain_with_optional_llm(
    question: str,
    grounded_facts: str,
    timeout_seconds: float = 8.0,
) -> tuple[str | None, str]:
    """Optionally polish wording using an external LLM while keeping facts strictly read-only.

    Returns (explanation_or_None, status_label). Always fails gracefully to None.
    """
    provider, model = detect_llm_provider()
    if provider is None:
        return None, "deterministic_fallback_no_api_key"

    sys_msg = (
        "You are NightOwl Intelligence's concise executive analyst explainer. "
        "Explain ONLY the verified facts provided below in 2–4 crisp sentences. "
        "NEVER invent numbers, change any number, override definitions, or make causal claims not stated in the facts."
    )
    user_msg = f"Question: {question}\n\nVerified Facts:\n{grounded_facts}"

    try:
        if provider == "openai":
            key = os.environ["OPENAI_API_KEY"]
            body = json.dumps(
                {
                    "model": model,
                    "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
                    "temperature": 0.1,
                    "max_tokens": 220,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = str(data["choices"][0]["message"]["content"]).strip()
            return (text if text else None), f"llm_openai_{model}"

        if provider == "gemini":
            key = os.environ["GEMINI_API_KEY"]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            body = json.dumps(
                {
                    "contents": [{"parts": [{"text": f"{sys_msg}\n\n{user_msg}"}]}],
                    "generationConfig": {"temperature": 0.1, "maxOutputTokens": 220},
                }
            ).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = str(data["candidates"][0]["content"]["parts"][0]["text"]).strip()
            return (text if text else None), f"llm_gemini_{model}"
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, json.JSONDecodeError):
        return None, "deterministic_fallback_llm_error"

    return None, "deterministic_fallback_unknown_provider"
