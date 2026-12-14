"""
Episode → (token ids, assistant mask): the training view of a pi conversation.

An episode (train/pi_sessions.py) is rendered once with the model's own chat
template and the tool schemas pi sent, thinking off (enable_thinking=False,
as served). Every assistant turn is then exactly the text the model produced
after the generation prompt `<|im_start|>assistant\n<think>\n\n</think>\n\n`
(checked: each turn's generation context is a prefix of the full rendering), so
one forward pass over the whole episode trains all turns:

  mask[i] = 1  for the tokens of an assistant turn, up to and including <|im_end|>
  mask[i] = 0  for system / user / tool tokens and template scaffolding

`max_tokens` keeps the episode's first tokens and drops later turns: a
24 GB Mac fits ~10k tokens of Qwen3.5-9B (see train/mlx_utils.py).
"""

from __future__ import annotations

import json
from dataclasses import dataclass

END = "<|im_end|>"


@dataclass
class Tokenized:
    ids: list[int]
    mask: list[int]          # 1 = trained (assistant) token
    turns: int               # assistant turns kept
    turns_total: int
    truncated: bool


def template_messages(ep: dict) -> list[dict]:
    """Episode messages in the form chat templates expect (arguments as dicts)."""
    out = []
    for m in ep["messages"]:
        m = {k: v for k, v in m.items() if k not in ("is_error", "reasoning_content")}
        if m.get("tool_calls"):
            m["tool_calls"] = [{**c, "function": {**c["function"], "arguments": (
                json.loads(c["function"]["arguments"]) if isinstance(c["function"]["arguments"], str)
                else c["function"]["arguments"])}} for c in m["tool_calls"]]
        out.append(m)
    return out


def _render(tok, msgs, tools, gen: bool) -> str:
    return tok.apply_chat_template(msgs, tools=tools or None, tokenize=False,
                                   add_generation_prompt=gen, enable_thinking=False)


def tokenize_episode(tok, ep: dict, max_tokens: int | None = None) -> Tokenized:
    tok = getattr(tok, "_tokenizer", tok)  # mlx_lm's TokenizerWrapper → the HF tokenizer
    msgs = template_messages(ep)
    tools = ep.get("tools") or None
    full = _render(tok, msgs, tools, gen=False)
    spans = []
    for k, m in enumerate(msgs):
        if m["role"] != "assistant":
            continue
        ctx = _render(tok, msgs[:k], tools, gen=True)
        if not full.startswith(ctx):
            raise ValueError(f"turn {k}: generation context is not a prefix of the episode "
                             "(chat template not prefix-consistent)")
        end = full.find(END, len(ctx))
        spans.append((len(ctx), (end + len(END)) if end >= 0 else len(full)))
    enc = tok(full, add_special_tokens=False, return_offsets_mapping=True)
    ids, offsets = enc["input_ids"], enc["offset_mapping"]
    mask = [0] * len(ids)
    j = 0
    for i, (a, _) in enumerate(offsets):
        while j < len(spans) and a >= spans[j][1]:
            j += 1
        if j < len(spans) and spans[j][0] <= a < spans[j][1]:
            mask[i] = 1
    truncated = max_tokens is not None and len(ids) > max_tokens
    if truncated:
        ids, mask = ids[:max_tokens], mask[:max_tokens]
        # drop a turn cut in half: train only on complete turns
        last_end = max((e for s, e in spans if _tok_index(offsets, e) <= max_tokens), default=0)
        cut = _tok_index(offsets, last_end)
        mask = [m if i < cut else 0 for i, m in enumerate(mask)]
    kept = sum(1 for s, e in spans if not truncated or _tok_index(offsets, e) <= len(ids))
    return Tokenized(ids, mask, kept, len(spans), truncated)


def _tok_index(offsets, char_pos: int) -> int:
    """Number of tokens that start before char_pos."""
    lo, hi = 0, len(offsets)
    while lo < hi:
        mid = (lo + hi) // 2
        if offsets[mid][0] < char_pos:
            lo = mid + 1
        else:
            hi = mid
    return lo


def check(tok, ep: dict) -> str:
    """Human-readable view of what is trained (for tests and debugging)."""
    t = tokenize_episode(tok, ep)
    trained = tok.decode([i for i, m in zip(t.ids, t.mask) if m])
    return f"{len(t.ids)} tokens, {sum(t.mask)} trained, {t.turns} turns\n{trained[:600]}"
