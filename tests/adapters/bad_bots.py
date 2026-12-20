"""Misbehaving bots: `python bad_bots.py crash|garbage|hang|flaky`."""

import json
import sys
import time

mode = sys.argv[1]
for line in sys.stdin:
    text = json.loads(line)["messages"][-1]["content"]
    if mode == "crash" or (mode == "flaky" and text == "boom"):
        sys.stderr.write("Traceback: fatal config missing API_URL\n")
        sys.stderr.flush()
        sys.exit(3)
    if mode == "garbage":
        sys.stdout.write("this is not json\n")
    elif mode == "hang":
        time.sleep(30)
    else:
        sys.stdout.write(json.dumps({"reply": "ok: " + text}) + "\n")
    sys.stdout.flush()
