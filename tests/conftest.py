"""Pytest configuration and shared test helpers for ArchWise."""

import asyncio
import sys
from typing import Any, Optional

import pytest


def pytest_configure(config: Any) -> None:
    """Ensure Windows uses SelectorEventLoopPolicy for psycopg3 async tests."""
    if sys.platform.startswith("win"):
        selector_cls = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
        if selector_cls is not None:
            asyncio.set_event_loop_policy(selector_cls())


class FakeStructuredRunner:
    """Mimics `model.with_structured_output(schema)` for deterministic agent tests."""

    def __init__(self, handler: Any) -> None:
        self._handler = handler

    async def ainvoke(self, messages: Any) -> Any:
        result = self._handler(messages)
        if asyncio.iscoroutine(result):
            return await result
        return result


class FakeChatModel:
    """Minimal LangChain-compatible chat model stub for testing structured outputs & retries."""

    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.calls: int = 0

    def with_structured_output(self, schema: Any) -> FakeStructuredRunner:
        def wrapped(messages: Any) -> Any:
            self.calls += 1
            return self._handler(schema, messages, self.calls)

        return FakeStructuredRunner(wrapped)
