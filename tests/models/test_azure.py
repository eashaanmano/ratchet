import json
from types import SimpleNamespace
from typing import Any

import pytest

from ratchet.config import ConfigError
from ratchet.models import AzureOpenAIClient

ENV = {
    "AZURE_OPENAI_ENDPOINT": "https://example.openai.azure.com",
    "AZURE_OPENAI_API_KEY": "sk-secret-value",
    "OPENAI_API_VERSION": "2024-10-21",
}


class FakeCompletions:
    def __init__(self) -> None:
        self.kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        call = SimpleNamespace(id="call_abc", function=SimpleNamespace(
            name="create_ticket", arguments=json.dumps({"priority": "high"})))
        message = SimpleNamespace(content="Ticket opened.", tool_calls=[call])
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(prompt_tokens=12, completion_tokens=4),
        )


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> None:
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)


def _client(fake: FakeCompletions, **kw: Any) -> AzureOpenAIClient:
    sdk = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    return AzureOpenAIClient(sdk_client=sdk, **kw)


def test_azure_maps_text_tool_calls_and_usage(env: None) -> None:
    resp = _client(FakeCompletions()).complete([{"role": "user", "content": "hi"}])
    assert resp.text == "Ticket opened."
    assert resp.tool_calls[0].name == "create_ticket"
    assert resp.tool_calls[0].arguments == {"priority": "high"}
    assert resp.tool_calls[0].id == "call_abc"
    assert (resp.usage.input_tokens, resp.usage.output_tokens) == (12, 4)


def test_azure_passes_seed_temperature_and_deployment(env: None,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "my-deploy")
    fake = FakeCompletions()
    tools = [{"type": "function", "function": {"name": "x", "parameters": {}}}]
    _client(fake).complete([{"role": "user", "content": "hi"}], tools=tools, seed=7)
    assert fake.kwargs["model"] == "my-deploy"
    assert fake.kwargs["seed"] == 7
    assert fake.kwargs["temperature"] == 0.0
    assert fake.kwargs["tools"] == tools


def test_azure_default_deployment_is_gpt_4_1_mini(env: None) -> None:
    fake = FakeCompletions()
    _client(fake).complete([{"role": "user", "content": "hi"}])
    assert fake.kwargs["model"] == "gpt-4.1-mini"
    assert "tools" not in fake.kwargs


def test_azure_missing_env_names_variable_not_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "sk-secret-value")
    monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
    monkeypatch.setenv("OPENAI_API_VERSION", "2024-10-21")
    with pytest.raises(ConfigError) as exc:
        AzureOpenAIClient()
    assert "AZURE_OPENAI_ENDPOINT" in str(exc.value)
    assert "sk-secret-value" not in str(exc.value)
