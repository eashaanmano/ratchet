"""Azure OpenAI chat completions via the ``openai`` SDK."""

from __future__ import annotations

import json
import os
from typing import Any

from ratchet.adapters import ToolCall, Usage
from ratchet.config import ConfigError
from ratchet.models.base import ModelResponse

REQUIRED_ENV = ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "OPENAI_API_VERSION")
DEFAULT_DEPLOYMENT = "gpt-4.1-mini"


class AzureOpenAIClient:
    """Reads its endpoint, key and API version from the environment; never logs them."""

    def __init__(self, deployment: str | None = None, *, sdk_client: Any | None = None) -> None:
        env_deployment = os.environ.get("AZURE_OPENAI_DEPLOYMENT", DEFAULT_DEPLOYMENT)
        self.deployment = deployment or env_deployment
        if sdk_client is not None:
            self._client = sdk_client
            return
        missing = [name for name in REQUIRED_ENV if not os.environ.get(name)]
        if missing:
            raise ConfigError(
                "Azure OpenAI is not configured: set " + ", ".join(missing) + " in the environment"
            )
        from openai import AzureOpenAI

        self._client = AzureOpenAI(
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            api_version=os.environ["OPENAI_API_VERSION"],
        )

    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.0,
        seed: int | None = None,
    ) -> ModelResponse:
        kwargs: dict[str, Any] = {
            "model": self.deployment,
            "messages": messages,
            "temperature": temperature,
        }
        if seed is not None:
            kwargs["seed"] = seed
        if tools:
            kwargs["tools"] = tools
        completion = self._client.chat.completions.create(**kwargs)
        message = completion.choices[0].message
        calls = [
            ToolCall(
                id=getattr(c, "id", None),
                name=c.function.name,
                arguments=json.loads(c.function.arguments or "{}"),
            )
            for c in (message.tool_calls or [])
        ]
        usage = completion.usage
        return ModelResponse(
            text=message.content or "",
            tool_calls=calls,
            usage=Usage(
                input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                output_tokens=getattr(usage, "completion_tokens", 0) or 0,
            ),
        )
