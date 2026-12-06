"""AI Service supporting OpenRouter AI and NVIDIA NIM Chat Completions REST APIs."""

import json
import re
from typing import Any, Optional

import requests

from config import Config


class AIServiceError(Exception):
    """Raised when AI API calls fail or return unparseable results."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _extract_json_from_text(raw_text: str) -> Any:
    """
    Parse JSON from model output, safely stripping <think>...</think> blocks
    and markdown code fences if present.
    """
    if not raw_text:
        raise AIServiceError("AI model returned an empty response.", 502)

    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()

    # Strip ```json ... ``` fences
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Fallback: locate outermost JSON object or array
    obj_start = cleaned.find("{")
    arr_start = cleaned.find("[")
    candidates = [i for i in (obj_start, arr_start) if i != -1]
    if candidates:
        start = min(candidates)
        open_char = cleaned[start]
        close_char = "}" if open_char == "{" else "]"
        end = cleaned.rfind(close_char)
        if end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass

    raise AIServiceError(
        "AI model response could not be parsed as valid JSON.", 502
    )


class NemotronAIService:
    """
    Client wrapper for OpenAI-compatible Chat Completions APIs:
    - OpenRouter AI: https://openrouter.ai/api/v1/chat/completions
    - NVIDIA NIM: https://integrate.api.nvidia.com/v1/chat/completions
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        provider: Optional[str] = None,
    ):
        cfg_provider, cfg_key, cfg_base, cfg_model = Config.get_ai_config()

        self.provider = (provider or cfg_provider).strip().lower()
        if base_url and "openrouter.ai" in base_url:
            self.provider = "openrouter"
        elif base_url and "nvidia.com" in base_url:
            self.provider = "nvidia"

        self.api_key = (api_key if api_key is not None else cfg_key).strip()
        self.base_url = (base_url or cfg_base).strip().rstrip("/")
        self.model = (model or cfg_model).strip()
        self.timeout = timeout or Config.REQUEST_TIMEOUT_SECONDS

    def _is_placeholder_key(self) -> bool:
        if not self.api_key:
            return True
        return self.api_key.startswith("sk-or-v1-your-") or self.api_key.startswith(
            "nvapi-your-"
        )

    def chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 2048,
    ) -> str:
        """Invoke the configured Chat Completions endpoint (OpenRouter or NVIDIA NIM)."""
        if self._is_placeholder_key():
            env_var = (
                "OPENROUTER_API_KEY"
                if self.provider == "openrouter"
                else "NVIDIA_API_KEY"
            )
            raise AIServiceError(
                f"{env_var} is not configured in backend environment variables.",
                503,
            )

        endpoint = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self.provider == "openrouter":
            headers["HTTP-Referer"] = Config.OPENROUTER_SITE_URL
            headers["X-Title"] = Config.OPENROUTER_APP_NAME

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "top_p": 0.9,
            "max_tokens": max_tokens,
            "stream": False,
        }

        provider_label = "OpenRouter AI" if self.provider == "openrouter" else "NVIDIA API"

        try:
            resp = requests.post(
                endpoint,
                json=payload,
                headers=headers,
                timeout=float(self.timeout),
            )
        except requests.exceptions.Timeout as exc:
            raise AIServiceError(
                f"{provider_label} request timed out. Please try again.",
                504,
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            raise AIServiceError(
                f"Could not connect to {provider_label} ({self.base_url}): {exc}",
                502,
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise AIServiceError(f"{provider_label} request failed: {exc}", 502) from exc

        if resp.status_code in {401, 403}:
            key_name = (
                "OPENROUTER_API_KEY"
                if self.provider == "openrouter"
                else "NVIDIA_API_KEY"
            )
            raise AIServiceError(
                f"{provider_label} authentication failed. Please check {key_name}.",
                401,
            )
        if resp.status_code == 402:
            raise AIServiceError(
                f"{provider_label} returned HTTP 402 (insufficient credits for model '{self.model}'). "
                "Try a free-tier model or add credits in OpenRouter.",
                402,
            )
        if resp.status_code == 429:
            raise AIServiceError(
                f"{provider_label} rate limit exceeded. Please wait and retry.",
                429,
            )
        if resp.status_code == 404:
            model_env = (
                "OPENROUTER_MODEL" if self.provider == "openrouter" else "NVIDIA_MODEL"
            )
            raise AIServiceError(
                f"Model '{self.model}' was not found on {provider_label} ({self.base_url}). "
                f"Update {model_env} in your .env file or select an active model ID.",
                502,
            )
        if resp.status_code == 400:
            detail = resp.text[:250]
            raise AIServiceError(
                f"{provider_label} rejected the request: {detail}",
                400,
            )
        if resp.status_code >= 400:
            detail = resp.text[:250]
            raise AIServiceError(
                f"{provider_label} error (HTTP {resp.status_code}): {detail}",
                502,
            )

        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise AIServiceError(
                f"{provider_label} returned no completion choices.", 502
            )

        message = choices[0].get("message") or {}
        content = message.get("content") or ""
        return content

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.15,
        max_tokens: int = 2500,
    ) -> Any:
        """Invoke the configured AI model and parse strict JSON output."""
        raw = self.chat_completion(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return _extract_json_from_text(raw)
