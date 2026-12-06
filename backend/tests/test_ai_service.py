"""Tests for OpenRouter AI and NVIDIA NIM Chat Completions service."""

from unittest.mock import MagicMock, patch

import pytest

from services.ai_service import AIServiceError, NemotronAIService, _extract_json_from_text


def test_extract_json_strips_think_and_fences():
    raw = """<think>Analyzing the claim carefully...</think>
```json
{"claims": [{"claim_text": "Earth orbits the Sun."}]}
```"""
    parsed = _extract_json_from_text(raw)
    assert parsed["claims"][0]["claim_text"] == "Earth orbits the Sun."


def test_openrouter_chat_completion_official_format():
    service = NemotronAIService(
        provider="openrouter",
        api_key="sk-or-v1-test-key",
        base_url="https://openrouter.ai/api/v1",
        model="nvidia/nemotron-3.5-lightning:free",
        timeout=10,
    )
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": '{"verdict": "SUPPORTED"}'}}]
    }

    with patch("services.ai_service.requests.post", return_value=mock_resp) as mock_post:
        out = service.chat_json("system", "user")
        assert out["verdict"] == "SUPPORTED"
        args, kwargs = mock_post.call_args
        assert args[0] == "https://openrouter.ai/api/v1/chat/completions"
        assert kwargs["headers"]["Authorization"] == "Bearer sk-or-v1-test-key"
        assert "HTTP-Referer" in kwargs["headers"]
        assert "X-Title" in kwargs["headers"]
        assert kwargs["json"]["model"] == "nvidia/nemotron-3.5-lightning:free"
        assert kwargs["json"]["stream"] is False


def test_nemotron_chat_completion_official_format():
    service = NemotronAIService(
        provider="nvidia",
        api_key="nvapi-test-key",
        base_url="https://integrate.api.nvidia.com/v1",
        model="nvidia/llama-3.3-nemotron-super-49b-v1.5",
        timeout=10,
    )
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": '{"verdict": "SUPPORTED"}'}}]
    }

    with patch("services.ai_service.requests.post", return_value=mock_resp) as mock_post:
        out = service.chat_json("system", "user")
        assert out["verdict"] == "SUPPORTED"
        args, kwargs = mock_post.call_args
        assert args[0] == "https://integrate.api.nvidia.com/v1/chat/completions"
        assert kwargs["headers"]["Authorization"] == "Bearer nvapi-test-key"
        assert kwargs["json"]["model"] == "nvidia/llama-3.3-nemotron-super-49b-v1.5"
        assert kwargs["json"]["stream"] is False


def test_openrouter_handles_401_and_402_gracefully():
    service = NemotronAIService(
        provider="openrouter",
        api_key="sk-or-v1-bad",
        base_url="https://openrouter.ai/api/v1",
        model="nvidia/nemotron-3.5-lightning:free",
    )
    mock_401 = MagicMock(status_code=401)
    with patch("services.ai_service.requests.post", return_value=mock_401):
        with pytest.raises(AIServiceError) as exc_info:
            service.chat_completion("sys", "usr")
        assert exc_info.value.status_code == 401
        assert "OPENROUTER_API_KEY" in str(exc_info.value)

    mock_402 = MagicMock(status_code=402)
    with patch("services.ai_service.requests.post", return_value=mock_402):
        with pytest.raises(AIServiceError) as exc_info:
            service.chat_completion("sys", "usr")
        assert exc_info.value.status_code == 402
