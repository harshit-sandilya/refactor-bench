#!/usr/bin/env python3
"""
pi session files (and the Harbor trials that hold them) → chat episodes.

A pi session (`<trial>/agent/pi/sessions/*.jsonl`, pi-coding-agent 1.5.2) records
the run exactly: the system message (as named sections + the tool schemas that
were sent), the user prompt, every assistant message (text / thinking / toolCall
blocks), every tool result, token usage and cost. This module turns it into one
OpenAI-style conversation, the format distillation and GRPO consume:

  {"system": str, "tools": [{"type": "function", "function": {...}}],
   "messages": [{"role": "system"|"user"|"assistant"|"tool", ...}],
   "stats": {...}}

  assistant: {"role": "assistant", "content": str,
              "tool_calls": [{"id", "type": "function", "function": {"name", "arguments": <json str>}}]}
  tool:      {"role": "tool", "tool_call_id", "name", "content": str, "is_error": bool}

The system prompt is rebuilt the way pi builds it (pi-ai getSystemMessageText):
content + section texts, non-empty parts joined by a blank line.

Thinking blocks are dropped by default (runs use thinking=off; Qwen3.5 learns
the visible text and tool calls). Standard library only.

  python train/pi_sessions.py <trial_dir>            # print one converted episode
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from typing import Any


class SessionError(ValueError):
    pass


def _text(content: Any, sep: str = "\n") -> str:
    """pi-ai contentText: join the text blocks of a message."""
    if isinstance(content, str):
        return content
    return sep.join(b.get("text", "") for b in content or [] if b.get("type") == "text")


def system_text(message: dict) -> str:
    parts = [_text(message.get("content"))]
    parts += [t for t in (message.get("sections") or {}).values() if t is not None]
    return "\n\n".join(p for p in parts if p)


def _arguments(raw: Any) -> str:
    """Tool-call arguments as a JSON object string, whatever form pi stored them in."""
    if isinstance(raw, dict):
        return json.dumps(raw, ensure_ascii=False)
    if isinstance(raw, str):
        for parse in (json.loads, ast.literal_eval):
            try:
                val = parse(raw)
                if isinstance(val, dict):
                    return json.dumps(val, ensure_ascii=False)
            except (ValueError, SyntaxError):
                pass
        return json.dumps({"_unparsed": raw}, ensure_ascii=False)
    return json.dumps({"_unparsed": repr(raw)}, ensure_ascii=False)


def _tool_schema(t: dict) -> dict:
    return {"type": "function", "function": {"name": t["name"], "description": t.get("description", ""),
                                             "parameters": t.get("parameters", {"type": "object"})}}


def convert_session(path: Path, keep_thinking: bool = False) -> dict:
    entries = [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
    if not entries or entries[0].get("type") != "session":
        raise SessionError(f"{path}: not a pi session file")
    messages: list[dict] = []
    tools: list[dict] = []
    system: str | None = None
    stats = {"assistant_turns": 0, "tool_calls": 0, "tool_errors": 0, "input_tokens": 0,
             "output_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0, "cost_usd": 0.0,
             "stop_reasons": {}, "compacted": False, "branched": False, "provider": None, "model": None,
             "thinking_level": None, "cwd": entries[0].get("cwd")}
    ids = {e.get("id") for e in entries}
    prev_id = None
    for e in entries[1:]:
        t = e.get("type")
        if e.get("parentId") not in (None, prev_id) and e.get("parentId") in ids:
            stats["branched"] = True             # not a single linear conversation
        prev_id = e.get("id", prev_id)
        if t == "model_change":
            stats["provider"], stats["model"] = e.get("provider"), e.get("modelId")
        elif t == "thinking_level_change":
            stats["thinking_level"] = e.get("thinkingLevel")
        elif t == "compaction":
            stats["compacted"] = True            # pi summarised earlier history
        if t != "message":
            continue
        m = e["message"]
        role = m.get("role")
        if role == "system":
            text = system_text(m)
            if system is None:
                system = text
                tools = [_tool_schema(x) for x in m.get("toolsAdded") or []]
                messages.append({"role": "system", "content": text})
            elif text:                           # mid-run system update
                messages.append({"role": "system", "content": text})
        elif role == "user":
            messages.append({"role": "user", "content": _text(m.get("content"))})
        elif role == "assistant":
            stats["assistant_turns"] += 1
            sr = m.get("stopReason")
            stats["stop_reasons"][sr] = stats["stop_reasons"].get(sr, 0) + 1
            u = m.get("usage") or {}
            stats["input_tokens"] += int(u.get("input") or 0)
            stats["output_tokens"] += int(u.get("output") or 0)
            stats["cache_read_tokens"] += int(u.get("cacheRead") or 0)
            stats["cache_write_tokens"] += int(u.get("cacheWrite") or 0)
            stats["cost_usd"] += float((u.get("cost") or {}).get("total") or 0.0)
            blocks = m.get("content") or []
            text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
            msg: dict = {"role": "assistant", "content": text}
            if keep_thinking:
                thinking = "\n".join(b.get("thinking", "") for b in blocks if b.get("type") == "thinking").strip()
                if thinking:
                    msg["reasoning_content"] = thinking
            calls = [{"id": b.get("id"), "type": "function",
                      "function": {"name": b.get("name"), "arguments": _arguments(b.get("arguments"))}}
                     for b in blocks if b.get("type") == "toolCall"]
            if calls:
                msg["tool_calls"] = calls
                stats["tool_calls"] += len(calls)
            if sr in ("error", "aborted") and not text and not calls:
                continue                         # a failed request, not a model turn
            messages.append(msg)
        elif role == "toolResult":
            err = bool(m.get("isError"))
            stats["tool_errors"] += err
            messages.append({"role": "tool", "tool_call_id": m.get("toolCallId"), "name": m.get("toolName"),
                             "content": _text(m.get("content")), "is_error": err})
    if system is None:
        raise SessionError(f"{path}: no system message")
    stats["cost_usd"] = round(stats["cost_usd"], 6)
    return {"system": system, "tools": tools, "messages": messages, "stats": stats}


def session_file(trial: Path) -> Path:
    files = sorted((Path(trial) / "agent" / "pi" / "sessions").glob("*.jsonl"))
    if not files:
        raise SessionError(f"{trial}: no pi session")
    return max(files, key=lambda p: p.stat().st_size)


def load_trial(trial: Path, keep_thinking: bool = False) -> dict:
    """One Harbor trial → episode record (session conversation + verifier outcome)."""
    trial = Path(trial)
    rec: dict = {"trial": trial.name, "task": trial.name.split("__")[0], "error": None}
    result = json.loads((trial / "result.json").read_text()) if (trial / "result.json").is_file() else {}
    exc = result.get("exception_info") or result.get("exception")
    if exc:
        rec["error"] = (exc.get("exception_type") if isinstance(exc, dict) else str(exc)) or "exception"
    reward_file = trial / "verifier" / "reward.json"
    reward = json.loads(reward_file.read_text()) if reward_file.is_file() else {}
    rec["reward"] = float(reward["reward"]) if "reward" in reward else None
    rec["broken"] = bool(reward.get("broken", 0.0)) if reward else None
    grade_file = trial / "verifier" / "grade.json"
    rec["grade"] = json.loads(grade_file.read_text()) if grade_file.is_file() else None
    try:
        rec.update(convert_session(session_file(trial), keep_thinking))
    except SessionError as exc:
        rec["error"] = rec["error"] or str(exc)
    return rec


if __name__ == "__main__":
    ep = load_trial(Path(sys.argv[1]))
    shown = {k: v for k, v in ep.items() if k not in ("messages", "system", "tools")}
    print(json.dumps(shown, indent=2))
    for m in ep.get("messages", [])[1:8]:
        calls = [c["function"]["name"] + " " + c["function"]["arguments"][:80] for c in m.get("tool_calls", [])]
        print(f"--- {m['role']}: {str(m.get('content'))[:160]!r} {calls}")
