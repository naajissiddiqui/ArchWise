"""Shared LLM client factory, structured output invocation, and retry handling."""

import asyncio
import json
import logging
import re
from typing import Any, Callable, Optional, Type, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field, ValidationError

from app.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)
DomainT = TypeVar("DomainT", bound=BaseModel)


class MissingAPIKeyError(RuntimeError):
    """Raised when Gemini execution is requested without a configured GOOGLE_API_KEY."""


class AgentExecutionError(RuntimeError):
    """Raised when an AI agent fails after exhausting all retries."""


class KeyValueItem(BaseModel):
    """Gemini-schema-safe representation of a key-value mapping entry."""

    key: str = Field(..., description="Entry key or identifier.")
    value: str = Field(..., description="Entry value or description.")


def kv_list_to_dict(items: list[KeyValueItem]) -> dict[str, str]:
    """Convert a list of KeyValueItem entries into a dictionary."""
    return {item.key: item.value for item in items if item.key.strip()}


FALLBACK_GEMINI_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
)

_TRANSIENT_ERROR_TOKENS: tuple[str, ...] = (
    "503",
    "UNAVAILABLE",
    "429",
    "RESOURCE_EXHAUSTED",
    "404",
    "NOT_FOUND",
    "OVERLOADED",
    "500",
    "INTERNAL",
    "DEADLINE_EXCEEDED",
    "TIMED OUT",
    "TIMEOUT",
)


def _is_transient_llm_error(exc: Exception) -> bool:
    """Return True if an exception looks like a transient API capacity/availability error."""
    message = str(exc).upper()
    return any(token in message for token in _TRANSIENT_ERROR_TOKENS)


def format_user_facing_error(exc: Exception, *, agent_label: Optional[str] = None) -> str:
    """Translate raw LLM, network, or database exceptions into concise, readable messages."""
    prefix = f"{agent_label} could not complete: " if agent_label else ""

    if isinstance(exc, MissingAPIKeyError):
        return (
            "Google Gemini API key is missing. Add GOOGLE_API_KEY in .env "
            "and restart the backend server."
        )

    raw = str(exc).strip()
    upper = raw.upper()

    if any(tok in upper for tok in ("503", "UNAVAILABLE", "OVERLOADED")):
        return (
            f"{prefix}Gemini models are temporarily experiencing high demand (HTTP 503). "
            "Fallback models were also busy—please retry in a few seconds."
        )
    if any(tok in upper for tok in ("429", "RESOURCE_EXHAUSTED", "QUOTA", "RATE LIMIT")):
        return (
            f"{prefix}Gemini API rate or quota limit reached (HTTP 429). "
            "Wait a moment before starting another run."
        )
    if any(tok in upper for tok in ("401", "403", "API_KEY_INVALID", "PERMISSION_DENIED", "UNAUTHENTICATED")):
        return (
            "Gemini API authentication failed. Verify that GOOGLE_API_KEY in .env "
            "is valid and active."
        )
    if "404" in upper or "NOT_FOUND" in upper:
        return (
            f"{prefix}Configured Gemini model was unavailable (HTTP 404). "
            "Check GEMINI_MODEL in .env."
        )
    if any(tok in upper for tok in ("TIMEOUT", "TIMED OUT", "DEADLINE_EXCEEDED")):
        return f"{prefix}Request to Gemini timed out after retries. Please try again."

    if isinstance(exc, (ValidationError, ValueError, json.JSONDecodeError)) or any(
        tok in raw.lower() for tok in ("validation", "invalid json", "empty (none)")
    ):
        return (
            f"{prefix}Received an incomplete structured response from Gemini after retries. "
            "Please retry the run."
        )

    if any(tok in upper for tok in ("DATABASE", "POSTGRES", "PSYCOPG", "POOLTIMEOUT")):
        return "Neon PostgreSQL database connection failed. Verify DATABASE_URL and network access."

    # Strip redundant wrapper prefixes and nested Python dict payloads if present
    msg_match = re.search(r"""['"]message['"]\s*:\s*['"]([^'"]+)['"]""", raw)
    cleaned = msg_match.group(1) if msg_match else raw
    cleaned = re.sub(r"^(?:[A-Za-z0-9_ &]+failed(?:\s+after\s+\d+\s+attempts?)?:\s*)+", "", cleaned).strip()
    if not cleaned:
        cleaned = "An unexpected error occurred during execution."
    return f"{prefix}{cleaned}"


def _candidate_gemini_models(primary_model: str) -> list[str]:
    """Return deduplicated ordered Gemini model candidates starting with primary_model."""
    ordered = [primary_model, *FALLBACK_GEMINI_MODELS]
    deduped: list[str] = []
    for name in ordered:
        cleaned = name.strip()
        if cleaned and cleaned not in deduped:
            deduped.append(cleaned)
    return deduped


def build_gemini_llm(
    settings: Optional[Settings] = None,
    model_override: Optional[str] = None,
) -> ChatGoogleGenerativeAI:
    """Create a configured ChatGoogleGenerativeAI instance from environment settings."""
    cfg = settings or get_settings()
    if not cfg.has_api_key:
        raise MissingAPIKeyError(
            "GOOGLE_API_KEY is missing or unset. Configure GOOGLE_API_KEY in .env "
            "or enable ARCHWISE_MOCK_MODE=true for offline testing."
        )

    return ChatGoogleGenerativeAI(
        model=model_override or cfg.gemini_model,
        google_api_key=cfg.google_api_key,
        temperature=cfg.gemini_temperature,
        max_retries=2,
    )


def _extract_json_payload(raw_text: str) -> str:
    """Extract JSON content from raw text or fenced markdown blocks."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, flags=re.DOTALL)
    if fenced:
        return fenced.group(1)
    brace_match = re.search(r"(\{.*\})", raw_text, flags=re.DOTALL)
    if brace_match:
        return brace_match.group(1)
    return raw_text.strip()


async def invoke_structured_agent(
    *,
    agent_name: str,
    system_prompt: str,
    user_prompt: str,
    llm_schema: Type[SchemaT],
    converter: Optional[Callable[[SchemaT], DomainT]] = None,
    llm: Optional[BaseChatModel] = None,
    settings: Optional[Settings] = None,
    max_retries: Optional[int] = None,
) -> DomainT | SchemaT:
    """Invoke an LLM with structured Pydantic output, retries, and malformed-response recovery.

    Args:
        agent_name: Logical name for logging.
        system_prompt: System instructions defining the agent's role.
        user_prompt: Task payload and context for the current invocation.
        llm_schema: Pydantic model used for structured LLM output.
        converter: Optional mapper from llm_schema to the final domain Pydantic model.
        llm: Optional pre-built or mocked LangChain chat model.
        settings: Optional application settings.
        max_retries: Override for retry count on transient or validation errors.

    Returns:
        Validated domain Pydantic model (or llm_schema if converter is None).
    """
    cfg = settings or get_settings()
    base_retries = max_retries if max_retries is not None else max(1, cfg.llm_max_retries)
    candidate_models = _candidate_gemini_models(cfg.gemini_model)
    model_idx = 0

    if llm is not None:
        model = llm
        total_attempts = base_retries
    else:
        model = build_gemini_llm(cfg, model_override=candidate_models[model_idx])
        total_attempts = max(base_retries, len(candidate_models) + 1)

    last_error: Optional[Exception] = None
    active_user_prompt = user_prompt

    for attempt in range(1, total_attempts + 1):
        current_model_name = candidate_models[model_idx] if llm is None else "injected"
        try:
            logger.info(
                "%s invoking structured LLM (attempt %d/%d, model=%s)",
                agent_name,
                attempt,
                total_attempts,
                current_model_name,
            )
            structured_runner = model.with_structured_output(llm_schema)
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=active_user_prompt),
            ]
            raw_result: Any = await structured_runner.ainvoke(messages)

            if raw_result is None:
                raise ValueError(f"{agent_name} received empty (None) structured response from LLM.")

            if isinstance(raw_result, llm_schema):
                parsed = raw_result
            elif isinstance(raw_result, dict):
                parsed = llm_schema.model_validate(raw_result)
            elif hasattr(raw_result, "content"):
                payload = _extract_json_payload(str(raw_result.content))
                parsed = llm_schema.model_validate(json.loads(payload))
            else:
                parsed = llm_schema.model_validate(raw_result)

            return converter(parsed) if converter is not None else parsed

        except MissingAPIKeyError:
            raise
        except Exception as exc:
            last_error = exc
            is_transient = _is_transient_llm_error(exc)
            logger.warning(
                "%s attempt %d/%d failed (model=%s, transient=%s): %s",
                agent_name,
                attempt,
                total_attempts,
                current_model_name,
                is_transient,
                exc,
            )
            if attempt < total_attempts:
                if is_transient:
                    active_user_prompt = user_prompt
                    if llm is None and len(candidate_models) > 1:
                        model_idx = (model_idx + 1) % len(candidate_models)
                        next_model = candidate_models[model_idx]
                        logger.info(
                            "%s switching to fallback Gemini model %s after transient error",
                            agent_name,
                            next_model,
                        )
                        model = build_gemini_llm(cfg, model_override=next_model)
                else:
                    active_user_prompt = (
                        f"{user_prompt}\n\n"
                        f"IMPORTANT CORRECTION: Your previous response failed schema validation "
                        f"with error: {exc}. Return a complete, strictly valid JSON/structured response "
                        f"matching all required fields."
                    )
                await asyncio.sleep(min(2.0 * attempt, 5.0))

    summary = format_user_facing_error(last_error) if last_error is not None else "Unknown execution error."
    raise AgentExecutionError(summary) from last_error
