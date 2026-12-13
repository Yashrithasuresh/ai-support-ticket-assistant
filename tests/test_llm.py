import httpx
import pytest

from support.config import Settings
from support.llm import LLMClient
from support.service import DeskError


@pytest.mark.parametrize("status,message", [(429, "quota"), (500, "unavailable"), (401, "unavailable")])
def test_errors_safe_and_not_retried(status, message):
    client = LLMClient(Settings("sqlite://", "secret-not-for-logs", "https://example.invalid/v1", "test", "development", "", 10, 2))
    requests = []
    def handle(request):
        requests.append(request)
        return httpx.Response(status, json={"error": "secret-not-for-logs"})
    client.client = httpx.Client(transport=httpx.MockTransport(handle))
    with pytest.raises(DeskError, match=message) as error:
        client.complete([], [])
    assert "secret-not-for-logs" not in str(error.value) and len(requests) == 1


def test_function_call_and_usage_parsing():
    client = LLMClient(Settings("sqlite://", "test", "https://example.invalid/v1", "test", "development", "", 10, 2))
    client.client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={
        "choices": [{"message": {"content": None, "tool_calls": [{"function": {"name": "list_tickets", "arguments": "{}"}}]}}],
        "usage": {"total_tokens": 50}})))
    result = client.complete([], [])
    assert result.tokens == 50 and result.tool_calls[0]["function"]["name"] == "list_tickets"
