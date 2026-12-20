"""NDJSON bot for command-adapter tests: one JSON request per line in, one reply out."""

import json
import os
import sys

sys.stdin.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

for line in sys.stdin:
    req = json.loads(line)
    reply = {
        "reply": "echo: " + req["messages"][-1]["content"],
        "tool_calls": [{"name": "pid", "arguments": {"pid": os.getpid()}}],
    }
    sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
    sys.stdout.flush()
