"""LLM provider factory supporting Google Gemini and Groq (Llama 3.3)."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Literal, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

ProviderName = Literal["gemini", "groq"]
T = TypeVar("T", bound=BaseModel)


def get_llm(
    provider: ProviderName | None = None,
    api_key: str | None = None,
    model_name: str | None = None,
    temperature: float = 0.35,
) -> BaseChatModel:
    """Instantiate a LangChain chat model for Gemini or Groq."""
    selected = (provider or os.getenv("DEFAULT_LLM_PROVIDER", "gemini")).strip().lower()

    if selected == "groq":
        from langchain_groq import ChatGroq

        key = api_key or os.getenv("GROQ_API_KEY", "").strip()
        if not key:
            raise ValueError("GROQ_API_KEY is missing. Add it to .env or enter it in the sidebar.")
        model = model_name or os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        groq_kwargs: dict[str, Any] = {
            "model": model,
            "api_key": key,
            "temperature": temperature,
            "max_tokens": 2048,
        }
        if "gpt-oss" in model.lower():
            groq_kwargs["reasoning_effort"] = "low"
        return ChatGroq(**groq_kwargs)

    if selected == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        key = api_key or os.getenv("GOOGLE_API_KEY", "").strip()
        if not key:
            raise ValueError("GOOGLE_API_KEY is missing. Add it to .env or enter it in the sidebar.")
        model = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        return ChatGoogleGenerativeAI(
            model=model,
            google_api_key=key,
            temperature=temperature,
            max_output_tokens=8192,
        )

    raise ValueError(f"Unsupported LLM provider: {selected}. Use 'gemini' or 'groq'.")


def _extract_json_block(text: str) -> str:
    """Extract JSON from markdown code fences or raw text."""
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text.strip()


def _is_rate_limit_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "rate_limit" in msg or "429" in msg or "413" in msg or "tokens per minute" in msg


def invoke_structured(
    llm: BaseChatModel | Any,
    schema: type[T],
    system_prompt: str,
    user_prompt: str,
    max_retries: int = 3,
) -> T:
    """Invoke an LLM and validate the response into a Pydantic model, with TPM backoff."""
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]

    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        if hasattr(llm, "with_structured_output"):
            try:
                structured_llm = llm.with_structured_output(schema)
                result = structured_llm.invoke(messages)
                if isinstance(result, schema):
                    return result
                if isinstance(result, dict):
                    return schema.model_validate(result)
            except Exception as exc:
                last_error = exc
                if _is_rate_limit_error(exc) and attempt < max_retries:
                    time.sleep(12 * (attempt + 1))
                    continue

        # Fallback: request JSON explicitly and validate with Pydantic
        json_hint = (
            f"\n\nRespond ONLY with valid JSON matching this schema:\n"
            f"{json.dumps(schema.model_json_schema(), indent=2)}"
        )
        try:
            raw = llm.invoke(
                [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt + json_hint),
                ]
            )
            content = raw.content if hasattr(raw, "content") else str(raw)
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in content
                )
            return schema.model_validate_json(_extract_json_block(str(content)))
        except Exception as exc:
            last_error = exc
            if _is_rate_limit_error(exc) and attempt < max_retries:
                time.sleep(12 * (attempt + 1))
                continue
            raise

    assert last_error is not None
    raise last_error
