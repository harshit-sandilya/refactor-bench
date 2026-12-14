#!/usr/bin/env python3
"""
mlx_lm.server with two fixes for agent harnesses (same CLI as mlx_lm.server):
tolerant tool-argument decoding and keep-alives while a tool call is generated.
eval/serve.sh starts it with thinking off (--chat-template-args).

1. Tool arguments.

Qwen3.x writes tool calls as XML (<parameter=edits>[...]</parameter>), so every
argument arrives as text and mlx_lm's qwen3_coder parser decodes array/object
arguments with json.loads. Code inside an argument often contains backslashes
that are not valid JSON escapes (a regex such as "\\d+"), json.loads fails and
the agent receives the raw string: pi then rejects the call ("edits.0: expected
object, got string") although the model meant a valid edit.

Here a failed decode is retried once with stray backslashes escaped. Nothing
else changes; the fix applies to every model and every run alike.

  python eval/mlx_server.py --model mlx-community/Qwen3.5-4B-MLX-4bit --port 8080
"""

from __future__ import annotations

import json
import re

from mlx_lm.tool_parsers import qwen3_coder

_STRAY_BACKSLASH = re.compile(r'\\(?!["\\/bfnrtu])')
_original = qwen3_coder._convert_param_value


def _convert_param_value(param_value, param_name, param_config):
    value = _original(param_value, param_name, param_config)
    param = param_config.get(param_name) or {}
    wants_json = str(param.get("type", "")).lower() in ("array", "object") or not param.get("type")
    if isinstance(value, str) and wants_json and value.lstrip()[:1] in "[{":
        try:
            return json.loads(_STRAY_BACKSLASH.sub(r"\\\\", value), strict=False)
        except json.JSONDecodeError:
            return value
    return value


qwen3_coder._convert_param_value = _convert_param_value


# ── Keep-alive while a tool call is being generated ─────────────────────────
# While the model writes a tool call, mlx_lm's streaming loop buffers it and
# sends nothing until the call is complete. A long `write` (a whole file at
# ~25 tok/s) can take minutes, and pi's HTTP client aborts a response body
# that stays silent for 300 s, then retries while the server keeps generating
# the abandoned request. mlx_lm already sends SSE comment lines (": keepalive")
# during prompt processing; this sends one whenever the stream has been silent
# for KEEPALIVE_SEC during generation too. Clients ignore SSE comments.
import threading  # noqa: E402
import time  # noqa: E402

from mlx_lm import server as _server  # noqa: E402

KEEPALIVE_SEC = 20.0


class _TimedWriter:
    def __init__(self, raw):
        self._raw, self._lock = raw, threading.Lock()
        self.last, self.started = time.monotonic(), False

    def write(self, data):
        with self._lock:
            self.started = True
            self.last = time.monotonic()
            return self._raw.write(data)

    def flush(self):
        with self._lock:
            return self._raw.flush()

    def __getattr__(self, name):
        return getattr(self._raw, name)


_handle_completion = _server.APIHandler.handle_completion


def _handle_completion_keepalive(self, *args, **kwargs):
    if not getattr(self, "stream", False):
        return _handle_completion(self, *args, **kwargs)
    writer = _TimedWriter(self.wfile)
    self.wfile = writer
    done = threading.Event()

    def pinger():
        while not done.wait(2.0):
            if writer.started and time.monotonic() - writer.last > KEEPALIVE_SEC:
                try:
                    writer.write(b": keepalive\n\n")
                    writer.flush()
                except (BrokenPipeError, ConnectionResetError, ValueError):
                    return

    t = threading.Thread(target=pinger, daemon=True)
    t.start()
    try:
        return _handle_completion(self, *args, **kwargs)
    finally:
        done.set()
        t.join(timeout=5)
        self.wfile = writer._raw


_server.APIHandler.handle_completion = _handle_completion_keepalive

if __name__ == "__main__":
    from mlx_lm.server import main

    main()
