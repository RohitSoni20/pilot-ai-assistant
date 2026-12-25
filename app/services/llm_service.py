from __future__ import annotations

import asyncio
import random
from collections.abc import AsyncIterator

import tiktoken

from app.core.config import settings


def _encoding():
    try:
        return tiktoken.encoding_for_model("gpt-4o")
    except KeyError:
        return tiktoken.get_encoding("cl100k_base")


def count_text_tokens(text: str) -> int:
    return len(_encoding().encode(text))


def count_messages_tokens(messages: list[dict[str, str]]) -> int:
    # ChatML framing estimate for the configured gpt-4o family.
    encoding = _encoding()
    total = 3
    for message in messages:
        total += 3
        for key, value in message.items():
            total += len(encoding.encode(str(value)))
            if key == "name":
                total += 1
    return total


def _truncate(text: str, max_tokens: int) -> str:
    encoding = _encoding()
    return encoding.decode(encoding.encode(text)[:max_tokens])


def budget_messages(system_text: str, history: list[dict[str, str]], user_text: str, max_tokens: int | None = None) -> tuple[list[dict[str, str]], int]:
    cap = min(max_tokens or settings.max_input_tokens, 8000)
    user = _truncate(user_text, max(1, cap // 2))
    recent = list(history)
    messages = [{"role": "system", "content": system_text}, *recent, {"role": "user", "content": user}]
    while count_messages_tokens(messages) > cap and recent:
        recent = recent[1:]
        messages = [{"role": "system", "content": system_text}, *recent, {"role": "user", "content": user}]
    if count_messages_tokens(messages) > cap:
        base = [{"role": "system", "content": system_text}, {"role": "user", "content": ""}]
        available = max(0, cap - count_messages_tokens(base))
        user = _truncate(user, available)
        messages = [{"role": "system", "content": system_text}, {"role": "user", "content": user}]
    if count_messages_tokens(messages) > cap:
        system_tokens = max(0, count_text_tokens(system_text) - (count_messages_tokens(messages) - cap) - 4)
        system_text = _truncate(system_text, system_tokens)
        messages = [{"role": "system", "content": system_text}, {"role": "user", "content": user}]
    # In extremely small custom budgets, clip the final serialized contents as a last guard.
    while count_messages_tokens(messages) > cap and len(messages[0]["content"]) > 16:
        messages[0]["content"] = _truncate(messages[0]["content"], max(0, count_text_tokens(messages[0]["content"]) - 16))
    if count_messages_tokens(messages) > cap:
        messages[1]["content"] = _truncate(messages[1]["content"], max(0, count_text_tokens(messages[1]["content"]) - (count_messages_tokens(messages) - cap) - 4))
    return messages, count_messages_tokens(messages)


class LLMService:
    def __init__(self):
        self._client = None
        self._failure_count = 0
        self._open_until = 0.0

    def _azure_client(self):
        if self._client is not None:
            return self._client
        from openai import AsyncAzureOpenAI
        if settings.azure_openai_use_managed_identity:
            from azure.identity import DefaultAzureCredential, get_bearer_token_provider
            provider = get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")
            self._client = AsyncAzureOpenAI(
                azure_endpoint=settings.azure_openai_endpoint,
                azure_ad_token_provider=provider,
                api_version=settings.azure_openai_api_version,
                timeout=30,
            )
        elif settings.azure_openai_api_key:
            self._client = AsyncAzureOpenAI(
                azure_endpoint=settings.azure_openai_endpoint,
                api_key=settings.azure_openai_api_key,
                api_version=settings.azure_openai_api_version,
                timeout=30,
            )
        return self._client

    @staticmethod
    def _retryable(exc: Exception) -> bool:
        status_code = getattr(exc, "status_code", None)
        return status_code == 429 or isinstance(status_code, int) and 500 <= status_code < 600 or isinstance(exc, TimeoutError) or exc.__class__.__name__ == "APITimeoutError"

    async def stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        if not settings.azure_openai_endpoint or not settings.azure_openai_deployment:
            answer = self._mock_reply(messages)
            for piece in answer.split(" "):
                await asyncio.sleep(0.025)
                yield piece + " "
            return
        if asyncio.get_running_loop().time() < self._open_until:
            raise RuntimeError("Azure OpenAI circuit is open; retry later")
        client = self._azure_client()
        if client is None:
            raise RuntimeError("Azure OpenAI authentication is not configured")
        for attempt in range(3):
            try:
                stream = await client.chat.completions.create(
                    model=settings.azure_openai_deployment,
                    messages=messages,
                    stream=True,
                    max_tokens=1200,
                    temperature=0.2,
                )
                async for event in stream:
                    if event.choices and event.choices[0].delta.content:
                        yield event.choices[0].delta.content
                self._failure_count = 0
                return
            except Exception as exc:
                if not self._retryable(exc):
                    raise
                self._failure_count += 1
                if self._failure_count >= 3:
                    self._open_until = asyncio.get_running_loop().time() + 20
                if attempt == 2:
                    raise
                await asyncio.sleep((2 ** attempt) * 0.25 + random.random() * 0.1)

    @staticmethod
    def _mock_reply(messages: list[dict[str, str]]) -> str:
        context = next((item["content"] for item in messages if item["role"] == "system"), "")
        facts = [line.strip("- ") for line in context.splitlines() if line.startswith("- ")]
        if facts:
            return "Here’s what I found in the account context: " + "; ".join(facts[:3]) + " What would you like to do next?"
        return "I can help plan that. Tell me the outcome you want, any deadline, and who needs to be involved. I’ll turn it into clear next steps."

    async def close(self):
        if self._client is not None:
            await self._client.close()
            self._client = None


llm_service = LLMService()
