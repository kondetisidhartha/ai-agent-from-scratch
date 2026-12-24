"""One place for connecting to the LLM and asking it questions."""

from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Annotated, Any

import openai
from fastapi import Depends
from openai import AsyncOpenAI

from .config import SettingsDep
from .errors import LLMUnavailableError

Message = dict[str, str]


@dataclass(frozen=True)
class LLM:
    """Text in, text out. The model has no tools and no memory: every call sends everything."""

    client: AsyncOpenAI
    model: str
    temperature: float | None = None

    async def ask(self, instructions: str, messages: list[Message]) -> str:
        with explain_llm_errors(self.model):
            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": instructions}, *messages],
                **({} if self.temperature is None else {"temperature": self.temperature}),
            )
        return (completion.choices[0].message.content or "") if completion.choices else ""

    async def ask_with_tools(
        self, instructions: str, messages: list[dict], tools: list[dict]
    ) -> dict[str, Any]:
        """Built-in tool calling. The reply is a message with content, tool_calls, or both."""
        with explain_llm_errors(self.model):
            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": instructions}, *messages],
                tools=tools,
                **({} if self.temperature is None else {"temperature": self.temperature}),
            )
        if not completion.choices:
            return {"role": "assistant", "content": ""}
        message = completion.choices[0].message.model_dump(
            include={"role", "content", "tool_calls"}
        )
        message["content"] = message["content"] or ""
        return {key: value for key, value in message.items() if value is not None}


async def get_llm(settings: SettingsDep) -> AsyncIterator[LLM]:
    if settings.is_key_missing:
        raise LLMUnavailableError("Add your LLM_API_KEY to the .env file, then restart the app.")
    async with AsyncOpenAI(
        base_url=settings.llm_base_url,
        # Ollama ignores the key, but the client library requires a value.
        api_key=settings.llm_api_key.get_secret_value().strip() or "not-needed",
        timeout=settings.llm_timeout_seconds,
        max_retries=1,
    ) as client:
        temperature = settings.llm_temperature if settings.is_local_llm else None
        yield LLM(client, settings.llm_model, temperature)


LLMDep = Annotated[LLM, Depends(get_llm)]


@contextmanager
def explain_llm_errors(model: str) -> Iterator[None]:
    """Turn the SDK's exceptions into messages that say what to do."""
    try:
        yield
    except openai.APITimeoutError as exc:
        raise LLMUnavailableError("The LLM took too long to answer.") from exc
    except openai.APIConnectionError as exc:
        raise LLMUnavailableError(
            "Cannot reach the LLM. If you use Ollama, check that it is running."
        ) from exc
    except openai.AuthenticationError as exc:
        raise LLMUnavailableError(
            "The LLM provider rejected the API key. Check LLM_API_KEY in the .env file."
        ) from exc
    except openai.NotFoundError as exc:
        raise LLMUnavailableError(
            f"Model '{model}' was not found. With Ollama, run: ollama pull {model}"
        ) from exc
    except openai.RateLimitError as exc:
        raise LLMUnavailableError("The LLM rate limit or credit limit was reached.") from exc
    except openai.APIStatusError as exc:
        raise LLMUnavailableError(f"The LLM returned HTTP {exc.status_code}.") from exc
