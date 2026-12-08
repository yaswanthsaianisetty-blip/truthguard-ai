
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
    """Read and validate the configured output-token limit."""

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
    - Extra text surrounding a JSON object or array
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

    # First try parsing the complete response.
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Find the first JSON object or array and extract
    # its matching closing bracket safely.
    start_positions = [
        position
        for position in (
            cleaned.find("{"),
            cleaned.find("["),
        )
        if position != -1
    ]

    if not start_positions:
        raise AIServiceError(
            "AI model returned text, but no JSON object or array "
            "could be found.",
            502,
        )

    start = min(start_positions)
    opening = cleaned[start]

    expected_closers = {
        "{": "}",
        "[": "]",
    }

    stack = []
    in_string = False
    escaped = False

    for index in range(start, len(cleaned)):
        char = cleaned[index]

        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False

            continue

        if char == '"':
            in_string = True
            continue

        if char in "{[":
            stack.append(expected_closers[char])

        elif char in "}]":
            if not stack or char != stack[-1]:
                break

            stack.pop()

            if not stack:
                extracted = cleaned[start:index + 1]

                try:
                    return json.loads(extracted)
                except json.JSONDecodeError:
                    break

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

        try:
            configured_timeout = int(
                timeout if timeout is not None
                else Config.REQUEST_TIMEOUT_SECONDS
            )
        except (TypeError, ValueError):
            configured_timeout = 45

        self.timeout = max(5, min(configured_timeout, 300))

        # Separate connection and response timeouts.
        self.connect_timeout = min(10, self.timeout)
        self.read_timeout = self.timeout

        self.max_tokens = DEFAULT_MAX_TOKENS

        # Optional OpenRouter reasoning effort.
        # Leave empty unless the selected model supports it.
        self.reasoning_effort = os.getenv(
            "OPENROUTER_REASONING_EFFORT",
            "",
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
        """Extract text from common OpenAI-compatible response formats."""

        if not isinstance(message, dict):
            return ""

        content = message.get("content")

        if isinstance(content, str):
            return content.strip()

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

        if not isinstance(system_prompt, str) or not system_prompt.strip():
            raise AIServiceError(
                "AI system prompt cannot be empty.",
                400,
            )

        if not isinstance(user_prompt, str) or not user_prompt.strip():
            raise AIServiceError(
                "AI user prompt cannot be empty.",
                400,
            )

        # Validate output-token limit.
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

        # Only send reasoning effort when explicitly configured.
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
                "effort": self.reasoning_effort,
            }

        provider_label = (
            "OpenRouter AI"
            if self.provider == "openrouter"
            else "NVIDIA API"
        )

        # -------------------------------------------------
        # SEND REQUEST
        # -------------------------------------------------

        response = None

        try:
            response = requests.post(
                endpoint,
                json=payload,
                headers=headers,
                timeout=(
                    self.connect_timeout,
                    self.read_timeout,
                ),
            )

        except requests.exceptions.Timeout as exc:
            raise AIServiceError(
                f"{provider_label} request timed out after "
                f"{self.timeout} seconds. Please try again.",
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
                f"{provider_label} request failed: "
                f"{type(exc).__name__}.",
                502,
            ) from exc

        try:
            return self._process_response(
                response=response,
                provider_label=provider_label,
                output_limit=output_limit,
            )

        finally:
            if response is not None:
                response.close()

    # -----------------------------------------------------
    # PROCESS API RESPONSE
    # -----------------------------------------------------

    def _process_response(
        self,
        response: requests.Response,
        provider_label: str,
        output_limit: int,
    ) -> str:

        status = response.status_code

        # -------------------------------------------------
        # HTTP ERROR HANDLING
        # -------------------------------------------------

        if status in {401, 403}:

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

        if status == 402:
            raise AIServiceError(
                f"{provider_label} reports insufficient credits "
                "or an unavailable paid model.",
                402,
            )

        if status == 408:
            raise AIServiceError(
                f"{provider_label} request timed out.",
                504,
            )

        if status == 429:
            raise AIServiceError(
                f"{provider_label} rate limit exceeded. "
                "Please wait and retry.",
                429,
            )

        if status == 404:
            raise AIServiceError(
                f"Model '{self.model}' or API endpoint was not found. "
                "Check your model ID and provider configuration.",
                502,
            )

        if status == 400:
            raise AIServiceError(
                f"{provider_label} rejected the request. "
                "Check the model ID, token limit, and request settings.",
                400,
            )

        if status >= 500:
            raise AIServiceError(
                f"{provider_label} is temporarily unavailable "
                f"(HTTP {status}). Please try again.",
                502,
            )

        if status >= 400:
            raise AIServiceError(
                f"{provider_label} returned HTTP {status}.",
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
                    "message",
                    "Unknown provider error",
                )
            else:
                error_message = str(api_error)

            raise AIServiceError(
                f"{provider_label} generation error: "
                f"{error_message[:300]}",
                502,
            )

        # -------------------------------------------------
        # EXTRACT COMPLETION
        # -------------------------------------------------

        choices = data.get("choices")

        if not isinstance(choices, list) or not choices:
            raise AIServiceError(
                f"{provider_label} returned no completion choices.",
                502,
            )

        choice = choices[0]

        if not isinstance(choice, dict):
            raise AIServiceError(
                f"{provider_label} returned an invalid completion.",
                502,
            )

        choice_error = choice.get("error")

        if choice_error:
            raise AIServiceError(
                f"{provider_label} completion error: "
                f"{str(choice_error)[:300]}",
                502,
            )

        message = choice.get("message") or {}

        content = self._extract_content(message)

        if content:
            return content

        # -------------------------------------------------
        # EMPTY RESPONSE DIAGNOSTICS
        # -------------------------------------------------

        finish_reason = choice.get(
            "finish_reason",
            "unknown",
        )

        usage = data.get("usage") or {}

        if not isinstance(usage, dict):
            usage = {}

        completion_tokens = usage.get(
            "completion_tokens",
            "unknown",
        )

        completion_details = usage.get(
            "completion_tokens_details"
        ) or {}

        if not isinstance(completion_details, dict):
            completion_details = {}

        reasoning_tokens = completion_details.get(
            "reasoning_tokens",
            "unknown",
        )

        request_id = data.get("id", "unknown")
        actual_model = data.get("model", self.model)

        if finish_reason == "length":
            detail = (
                "The model exhausted its output-token budget "
                "before producing a final answer. Increase the "
                "token limit if supported, reduce reasoning effort "
                "if supported, or shorten the prompt."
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
