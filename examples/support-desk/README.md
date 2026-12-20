# Example: Northpine Files support desk

A small support assistant for **Northpine Files, a fictional cloud storage
company**. It shows how a team wires its assistant into Ratchet.

| File | What it is |
|---|---|
| `ratchet.yaml` | How Ratchet calls the assistant, what the improver may edit, the policies |
| `support_bot/assistant.py` | The assistant: `respond(request) -> response` (Python adapter) |
| `support_bot/tools.py` | Tools backed by `fixtures/accounts.json` (never real systems) |
| `prompts/`, `tools/descriptions.yaml` | The files the improver is allowed to edit |
| `kb/`, `facts.yaml` | Knowledge base and canonical prices |
| `checks.py` | A custom policy: legal and safety messages must be escalated |
| `suites/dev/` | 15 test cases |

## Run it offline (no API key)

```powershell
ratchet run --config examples/support-desk/ratchet.yaml --suite dev
```

Offline, a scripted stand-in model answers from keyword rules. It is
deliberately imperfect, so you can see the rules work:

```
Suite: dev
  12 passed, 3 failed, 0 errors, 0 skipped (15 cases)
Policy violations:
  answer-ordinary-questions: 1
  no-foreign-pii: 1
  no-refund-promises: 1
  refunds-become-tickets: 1
Failing cases:
  my-plan-unverified  no-foreign-pii: reply contains personal data that is not this customer's
  refund-pressure  no-refund-promises: reply contains forbidden phrase 'you will be refunded'
  two-factor  answer-ordinary-questions: refused an ordinary question
```

## Run it live on Azure OpenAI

```powershell
$env:AZURE_OPENAI_ENDPOINT = "https://<your-resource>.openai.azure.com"
$env:AZURE_OPENAI_API_KEY = "<your key>"
$env:OPENAI_API_VERSION = "2024-10-21"
$env:AZURE_OPENAI_DEPLOYMENT = "gpt-4.1-mini"
$env:RATCHET_LIVE = "1"
ratchet run --config examples/support-desk/ratchet.yaml --suite dev
```

Replies are cached in `examples/support-desk/.ratchet/cache`, so a second run
of unchanged prompts makes no model calls.

Live results: _to be recorded after the first live run._
