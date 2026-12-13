import logging
import time
from dataclasses import dataclass

import httpx

from support.service import DeskError

logger = logging.getLogger(__name__)


@dataclass
class Completion:
    content: str
    tool_calls: list[dict]
    tokens: int
    latency_ms: int


class LLMClient:
    """Small OpenAI-compatible adapter. One outbound request, no hidden retries."""
    def __init__(self, settings):
        self.settings = settings
        self.client = httpx.Client(timeout=httpx.Timeout(30, connect=8),
                                   headers={"Authorization": f"Bearer {settings.api_key}"})

    def complete(self, messages, tools) -> Completion:
        if not self.settings.api_key:
            raise DeskError("Chat is not configured yet. You can create and manage tickets using the ticket queue.")
        started = time.monotonic()
        try:
            response = self.client.post(f"{self.settings.base_url}/chat/completions", json={
                "model": self.settings.model, "messages": messages, "tools": tools,
                "tool_choice": "auto", "parallel_tool_calls": False,
                "temperature": 0.1, "max_completion_tokens": 700,
            })
            if response.status_code == 429:
                raise DeskError("The AI provider is temporarily at its quota. Please wait and try again, or use the ticket queue.")
            response.raise_for_status()
            data = response.json()
            message = data["choices"][0]["message"]
            if not isinstance(message, dict):
                raise ValueError("Invalid message")
            calls = message.get("tool_calls") or []
            if not isinstance(calls, list):
                raise ValueError("Invalid tool calls")
            for call in calls:
                if not isinstance(call, dict) or not isinstance(call.get("function"), dict):
                    raise ValueError("Invalid tool call")
                if not isinstance(call["function"].get("arguments"), str):
                    raise ValueError("Invalid tool arguments")
            if message.get("content") is not None and not isinstance(message["content"], str):
                raise ValueError("Invalid content")
            result = Completion(content=message.get("content") or "",
                                tool_calls=calls,
                                tokens=int(data.get("usage", {}).get("total_tokens", 0)),
                                latency_ms=int((time.monotonic() - started) * 1000))
            logger.info("llm_complete model=%s tokens=%d latency_ms=%d",
                        self.settings.model, result.tokens, result.latency_ms)
            return result
        except httpx.TimeoutException:
            raise DeskError("The AI request timed out. No ticket operation was performed. Please try again.") from None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            logger.warning("llm_request_failed")
            raise DeskError("The AI service is unavailable or returned an invalid response. Please use the ticket queue or try again.") from None
