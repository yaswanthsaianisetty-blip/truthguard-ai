
"""AI Service supporting OpenRouter AI and NVIDIA NIM Chat Completions APIs."""

import json
import os
import re
from typing import Any, Optional

import requests

from config import Config


# ---------------------------------------------------------
# OUTPUT TOKEN CONFIGURATION
# ---------------------------------------------------------

def get_default_max_tokens() -> int:
    """Get the default AI output-token limit from environment."""

    try:
        value = int(os.getenv("AI_MAX_OUTPUT_TOKENS", "8192"))
        return max(512, min(value, 16384))
    except (TypeError, ValueError):
        return 8192


DEFAULT_MAX_TOKENS = get_default_max_tokens()


# ---------------------------------------------------------
# CUSTOM AI ERROR
# ---------------------------------------------------------

class AIServiceError(Exception):
    """Raised when AI API calls fail or return invalid results."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


# ---------------------------------------------------------
# JSON RESPONSE PARSER
# ---------------------------------------------------------

def _extract_json_from_text(raw_text: str) -> Any:
    """
    Extract JSON from model output.

    Supports:
    - Normal JSON
    - Markdown JSON code fences
    - <think>...</think> blocks
    - Extra text surrounding JSON
    """

    if not isinstance(raw_text, str) or not raw_text.strip():
        raise AIServiceError(
            "AI model returned an empty response.",
            502,
        )

    cleaned = re.sub(
        r"<think>.*?</think>",
        "",
        raw_text,
        flags=re.DOTALL | re.IGNORECASE,
    ).strip()

    fence_match = re.search(
        r"```(?:json)?\s*([\s\S]*?)```",
        cleaned,
        flags=re.IGNORECASE,
    )

    if fence_match:
        cleaned = fence_match.group(1).strip()

    # Try parsing the complete response.
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Try extracting an outer JSON object or array.
    obj_start = cleaned.find("{")
    arr_start = cleaned.find("[")

    candidates = [
        position
        for position in (obj_start, arr_start)
        if position != -1
    ]

    if candidates:
        start = min(candidates)
        opening = cleaned[start]

        closing = "}" if opening == "{" else "]"
        end = cleaned.rfind(closing)

        if end > start:
            extracted = cleaned[start:end + 1]

            try:
                return json.loads(extracted)
            except json.JSONDecodeError:
                pass

    raise AIServiceError(
        "AI model returned text, but it could not be parsed "
        "as valid JSON. Check the AI prompt and response format.",
        502,
    )


# ---------------------------------------------------------
# AI SERVICE
# ---------------------------------------------------------

class NemotronAIService:
    """
    OpenAI-compatible API client.

    Supported providers:

    OpenRouter:
    https://openrouter.ai/api/v1/chat/completions

    NVIDIA NIM:
    https://integrate.api.nvidia.com/v1/chat/completions
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        provider: Optional[str] = None,
    ):

        (
            cfg_provider,
            cfg_key,
            cfg_base,
            cfg_model,
        ) = Config.get_ai_config()

        self.provider = (
            provider or cfg_provider
        ).strip().lower()

        if base_url and "openrouter.ai" in base_url.lower():
            self.provider = "openrouter"

        elif base_url and "nvidia.com" in base_url.lower():
            self.provider = "nvidia"

        self.api_key = (
            api_key if api_key is not None else cfg_key
        ).strip()

        self.base_url = (
            base_url or cfg_base
        ).strip().rstrip("/")

        self.model = (
            model or cfg_model
        ).strip()

        self.timeout = (
            timeout or Config.REQUEST_TIMEOUT_SECONDS
        )

        self.max_tokens = DEFAULT_MAX_TOKENS

        # Optional OpenRouter reasoning effort.
        # Leave empty unless the selected model supports it.
        self.reasoning_effort = os.getenv(
            "OPENROUTER_REASONING_EFFORT", ""
        ).strip().lower()

    # -----------------------------------------------------
    # API KEY VALIDATION
    # -----------------------------------------------------

    def _is_placeholder_key(self) -> bool:

        if not self.api_key:
            return True

        placeholders = {
            "your_api_key",
            "change_me",
            "replace_me",
            "your_openrouter_api_key",
        }

        if self.api_key.lower() in placeholders:
            return True

        if self.provider == "openrouter":
            return self.api_key.startswith("sk-or-v1-your-")

        if self.provider == "nvidia":
            return self.api_key.startswith("nvapi-your-")

        return False

    # -----------------------------------------------------
    # RESPONSE CONTENT EXTRACTION
    # -----------------------------------------------------

    @staticmethod
    def _extract_content(message: dict) -> str:

        if not isinstance(message, dict):
            return ""

        content = message.get("content")

        # Standard string response.
        if isinstance(content, str):
            return content.strip()

        # Block-based response.
        if isinstance(content, list):

            text_parts = []

            for item in content:

                if not isinstance(item, dict):
                    continue

                if item.get("type") in {
                    "text",
                    "output_text",
                }:

                    value = item.get("text", "")

                    if isinstance(value, str) and value.strip():
                        text_parts.append(value.strip())

            return "\n".join(text_parts)

        return ""

    # -----------------------------------------------------
    # CHAT COMPLETION
    # -----------------------------------------------------

    def chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Send a chat completion request.

        Uses AI_MAX_OUTPUT_TOKENS when max_tokens is not
        explicitly supplied by the calling service.
        """

        # Validate credentials.
        if self._is_placeholder_key():

            env_var = (
                "OPENROUTER_API_KEY"
                if self.provider == "openrouter"
                else "NVIDIA_API_KEY"
            )

            raise AIServiceError(
                f"{env_var} is not configured correctly "
                "in the backend environment.",
                503,
            )

        if not self.base_url or not self.model:
            raise AIServiceError(
                "AI provider base URL or model is missing.",
                503,
            )

        try:
            output_limit = int(
                max_tokens if max_tokens is not None
                else self.max_tokens
            )
        except (TypeError, ValueError):
            output_limit = self.max_tokens

        output_limit = max(512, min(output_limit, 16384))

        endpoint = f"{self.base_url}/chat/completions"

        # -------------------------------------------------
        # HEADERS
        # -------------------------------------------------

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if self.provider == "openrouter":

            headers["HTTP-Referer"] = (
                Config.OPENROUTER_SITE_URL
            )

            headers["X-Title"] = (
                Config.OPENROUTER_APP_NAME
            )

        # -------------------------------------------------
        # REQUEST PAYLOAD
        # -------------------------------------------------

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
            "temperature": temperature,
            "max_tokens": output_limit,
            "stream": False,
        }

        # Only send reasoning effort if explicitly configured.
        # The model must support the selected effort.
        if (
            self.provider == "openrouter"
            and self.reasoning_effort in {
                "low",
                "medium",
                "high",
                "minimal",
                "none",
            }
        ):
            payload["reasoning"] = {
                "effort": self.reasoning_effort
            }

        provider_label = (
            "OpenRouter AI"
            if self.provider == "openrouter"
            else "NVIDIA API"
        )

        # -------------------------------------------------
        # SEND REQUEST
        # -------------------------------------------------

        try:

            response = requests.post(
                endpoint,
                json=payload,
                headers=headers,
                timeout=float(self.timeout),
            )

        except requests.exceptions.Timeout as exc:

            raise AIServiceError(
                f"{provider_label} request timed out. "
                "Please try again.",
                504,
            ) from exc

        except requests.exceptions.ConnectionError as exc:

            raise AIServiceError(
                f"Could not connect to {provider_label}. "
                "Check your API endpoint and network connection.",
                502,
            ) from exc

        except requests.exceptions.RequestException as exc:

            raise AIServiceError(
                f"{provider_label} request failed: {exc}",
                502,
            ) from exc

        # -------------------------------------------------
        # HTTP ERROR HANDLING
        # -------------------------------------------------

        if response.status_code in {401, 403}:

            key_name = (
                "OPENROUTER_API_KEY"
                if self.provider == "openrouter"
                else "NVIDIA_API_KEY"
            )

            raise AIServiceError(
                f"{provider_label} authentication failed. "
                f"Check {key_name}.",
                401,
            )

        if response.status_code == 402:

            raise AIServiceError(
                f"{provider_label} reports insufficient credits "
                "or an unavailable paid model.",
                402,
            )

        if response.status_code == 429:

            raise AIServiceError(
                f"{provider_label} rate limit exceeded. "
                "Please wait and retry.",
                429,
            )

        if response.status_code == 404:

            raise AIServiceError(
                f"Model '{self.model}' or API endpoint was not found. "
                "Check your model ID and provider configuration.",
                502,
            )

        if response.status_code == 400:

            raise AIServiceError(
                f"{provider_label} rejected the request: "
                f"{response.text[:300]}",
                400,
            )

        if response.status_code >= 400:

            raise AIServiceError(
                f"{provider_label} returned HTTP "
                f"{response.status_code}: "
                f"{response.text[:300]}",
                502,
            )

        # -------------------------------------------------
        # PARSE API RESPONSE
        # -------------------------------------------------

        try:
            data = response.json()

        except ValueError as exc:

            raise AIServiceError(
                f"{provider_label} returned invalid JSON.",
                502,
            ) from exc

        if not isinstance(data, dict):
            raise AIServiceError(
                f"{provider_label} returned an unexpected response.",
                502,
            )

        # Provider-level error.
        api_error = data.get("error")

        if api_error:

            if isinstance(api_error, dict):
                error_message = api_error.get(
                    "message", "Unknown provider error"
                )
            else:
                error_message = str(api_error)

            raise AIServiceError(
                f"{provider_label} generation error: "
                f"{error_message}",
                502,
            )

        # -------------------------------------------------
        # EXTRACT COMPLETION
        # -------------------------------------------------

        choices = data.get("choices") or []

        if not choices:

            raise AIServiceError(
                f"{provider_label} returned no completion choices.",
                502,
            )

        choice = choices[0]

        choice_error = choice.get("error")

        if choice_error:
            raise AIServiceError(
                f"{provider_label} completion error: "
                f"{choice_error}",
                502,
            )

        message = choice.get("message") or {}

        content = self._extract_content(message)

        # Successful response.
        if content:
            return content

        # -------------------------------------------------
        # EMPTY RESPONSE DIAGNOSTICS
        # -------------------------------------------------

        finish_reason = choice.get(
            "finish_reason", "unknown"
        )

        usage = data.get("usage") or {}

        completion_tokens = usage.get(
            "completion_tokens", "unknown"
        )

        completion_details = usage.get(
            "completion_tokens_details"
        ) or {}

        reasoning_tokens = completion_details.get(
            "reasoning_tokens", "unknown"
        )

        request_id = data.get("id", "unknown")

        actual_model = data.get("model", self.model)

        if finish_reason == "length":

            detail = (
                "The model exhausted its output-token budget "
                "before producing a final answer. Increase the "
                "token limit, reduce reasoning effort if supported, "
                "or shorten the prompt."
            )

        elif finish_reason == "tool_calls":

            detail = (
                "The model attempted a tool call instead of "
                "returning a text response."
            )

        elif finish_reason == "content_filter":

            detail = (
                "The provider stopped generation because "
                "of a content filter."
            )

        else:

            detail = (
                "The provider returned no usable final text."
            )

        raise AIServiceError(
            f"{provider_label}: {detail} "
            f"Model={actual_model}, "
            f"finish_reason={finish_reason}, "
            f"completion_tokens={completion_tokens}, "
            f"reasoning_tokens={reasoning_tokens}, "
            f"requested_max_tokens={output_limit}, "
            f"request_id={request_id}.",
            502,
        )

    # -----------------------------------------------------
    # JSON COMPLETION
    # -----------------------------------------------------

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.15,
        max_tokens: Optional[int] = None,
    ) -> Any:
        """
        Generate and parse a JSON response.

        Uses the configured output-token limit unless
        the caller explicitly supplies max_tokens.
        """

        raw_response = self.chat_completion(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        return _extract_json_from_text(raw_response)
