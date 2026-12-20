"""Call an assistant in any language over newline-delimited JSON on stdin/stdout."""

from __future__ import annotations

import contextlib
import json
import os
import queue
import subprocess
import threading
from collections import deque
from pathlib import Path

from ratchet.adapters.base import AdapterError, TurnRequest, TurnResponse, parse_response

_EOF = object()


class CommandAdapter:
    """Starts the command once and exchanges one JSON line per turn.

    If the process crashes, prints something that isn't JSON, or doesn't answer in
    time, the turn raises :class:`AdapterError` and the process is restarted before
    the next turn.
    """

    def __init__(self, command: list[str], root: Path, timeout_seconds: float) -> None:
        self.command = command
        self.root = root
        self.timeout_seconds = timeout_seconds
        self._proc: subprocess.Popen[str] | None = None
        self._lines: queue.Queue[object] = queue.Queue()
        self._stderr: deque[str] = deque(maxlen=20)
        self._stderr_reader: threading.Thread | None = None

    def start(self) -> None:
        env = {**os.environ, "RATCHET_MODE": "test", "PYTHONIOENCODING": "utf-8"}
        try:
            self._proc = subprocess.Popen(
                self.command,
                cwd=self.root,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                bufsize=1,
                env=env,
            )
        except OSError as exc:
            raise AdapterError(f"cannot start {self.command[0]!r}: {exc}") from exc
        self._lines = queue.Queue()
        self._stderr = deque(maxlen=20)
        threading.Thread(target=self._pump, args=(self._proc, self._lines), daemon=True).start()
        self._stderr_reader = threading.Thread(
            target=self._pump_stderr, args=(self._proc, self._stderr), daemon=True
        )
        self._stderr_reader.start()

    @staticmethod
    def _pump(proc: subprocess.Popen[str], lines: queue.Queue[object]) -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            lines.put(line)
        lines.put(_EOF)

    @staticmethod
    def _pump_stderr(proc: subprocess.Popen[str], tail: deque[str]) -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            tail.append(line.rstrip("\n"))

    def _with_stderr(self, message: str) -> str:
        if not self._stderr:
            return message
        return message + "\n  stderr (last lines):\n    " + "\n    ".join(self._stderr)

    def turn(self, req: TurnRequest) -> TurnResponse:
        if self._proc is None or self._proc.poll() is not None:
            self.close()
            self.start()
        proc = self._proc
        assert proc is not None and proc.stdin is not None
        try:
            proc.stdin.write(req.model_dump_json() + "\n")
            proc.stdin.flush()
        except OSError as exc:
            self._fail()
            raise AdapterError(f"could not send request: {exc}") from exc

        try:
            item = self._lines.get(timeout=self.timeout_seconds)
        except queue.Empty:
            self._fail()
            raise AdapterError(f"timed out after {self.timeout_seconds:g}s") from None

        if item is _EOF:
            code = self._wait_exit_code()
            if self._stderr_reader is not None:
                self._stderr_reader.join(timeout=2)  # let the last stderr lines arrive
            message = self._with_stderr(f"exited with code {code}")
            self._fail()
            raise AdapterError(message)

        assert isinstance(item, str)
        try:
            data = json.loads(item)
        except json.JSONDecodeError as exc:
            message = self._with_stderr(f"invalid JSON from assistant: {item[:200]!r}")
            self._fail()
            raise AdapterError(message) from exc
        return parse_response(data)

    def _wait_exit_code(self) -> int | None:
        if self._proc is None:
            return None
        try:
            return self._proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            return None

    def _fail(self) -> None:
        """Kill the process so the next turn starts a fresh one."""
        self.close()

    def close(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        if proc.poll() is None:
            proc.kill()
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(timeout=5)
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream is not None:
                with contextlib.suppress(OSError):
                    stream.close()
