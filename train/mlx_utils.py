"""
MLX training utilities for Qwen3.5 (hybrid Gated DeltaNet + attention) with LoRA,
shared by train/sft.py and train/grpo.py.

Why not mlx_lm.lora as is: in training mode mlx-lm runs Qwen3.5's linear-attention
layers (Gated DeltaNet) as a Python loop over tokens, and backprop keeps the
[heads, Dv, Dk] state of every token: ~2 MB per token per layer, ~16 GB per layer
for an 8k-token episode. `gated_delta_chunked` is the chunkwise-parallel form of
the same recurrence (Yang et al., Gated Delta Networks, arXiv:2412.06464; the
WY/UT form used by flash-linear-attention): 64 tokens per chunk with matmuls,
state carried only between chunks, so memory falls ~64x. It is exact (tested
against mlx-lm's reference loop) and only replaces the training path; serving
keeps mlx-lm's Metal kernel.

Also here: model + LoRA setup, gradient checkpointing, and per-token log-probs
computed through lm_head only at the trained positions, in chunks (full-vocab
logits for a 16k-token episode would be ~16 GB).
"""

from __future__ import annotations

import json

from pathlib import Path

import mlx.core as mx
import mlx.nn as nn

CHUNK = int(__import__("os").environ.get("GDN_CHUNK", "64"))


# ── Gated DeltaNet, chunkwise ────────────────────────────────────────────────
def unit_lower_inverse(L: mx.array, leaf: int = 8) -> mx.array:
    """Inverse of unit lower-triangular matrices [..., n, n], n a power of two.

    Block forward substitution: inv([[A, 0], [B, D]]) = [[A^-1, 0], [-D^-1 B A^-1, D^-1]],
    with plain forward substitution below `leaf`. Exact and stable, and its autograd
    memory is ~n^2 log n per matrix. Row-by-row substitution over n = 64 kept ~n^3
    (5.7 GB per layer backward at 4k tokens); the power series
    Π (I + (-M)^(2^j)) overflows float32 on near-1-decay layers.
    """
    n = L.shape[-1]
    if n <= leaf:
        eye = mx.eye(n, dtype=L.dtype)
        rows = [mx.broadcast_to(eye[0], L.shape[:-2] + (n,))]
        for i in range(1, n):
            rows.append(eye[i] - (L[..., i:i + 1, :i] @ mx.stack(rows, axis=-2))[..., 0, :])
        return mx.stack(rows, axis=-2)
    h = n // 2
    Ai = unit_lower_inverse(L[..., :h, :h], leaf)
    Di = unit_lower_inverse(L[..., h:, h:], leaf)
    Ci = -(Di @ (L[..., h:, :h] @ Ai))
    top = mx.concatenate([Ai, mx.zeros(Ai.shape[:-1] + (n - h,), dtype=L.dtype)], axis=-1)
    return mx.concatenate([top, mx.concatenate([Ci, Di], axis=-1)], axis=-2)


def gated_delta_chunked(q, k, v, g, beta, state=None, chunk: int = CHUNK):
    """Same contract as mlx_lm.models.gated_delta.gated_delta_ops (no mask):
    q, k [B,T,Hk,Dk]; v [B,T,Hv,Dv]; g (multiplicative decay) and beta [B,T,Hv];
    state [B,Hv,Dv,Dk]. Returns y [B,T,Hv,Dv] and the final state.

      S_t = g_t S_{t-1} (I - b_t k_t k_t^T) + b_t v_t k_t^T,   y_t = S_t q_t
    """
    B, T, Hk, Dk = q.shape
    Hv, Dv = v.shape[-2:]
    dtype = q.dtype
    if Hv // Hk > 1:
        q, k = mx.repeat(q, Hv // Hk, -2), mx.repeat(k, Hv // Hk, -2)
    f32 = mx.float32
    q, k, v = (x.transpose(0, 2, 1, 3).astype(f32) for x in (q, k, v))     # [B,H,T,D]
    logg = mx.log(mx.maximum(g.astype(f32), 1e-30)).transpose(0, 2, 1)     # [B,H,T]
    beta = beta.astype(f32).transpose(0, 2, 1)
    pad = (-T) % chunk
    if pad:  # padded steps: decay 1, beta 0 → identity updates
        q, k, v = (mx.pad(x, [(0, 0), (0, 0), (0, pad), (0, 0)]) for x in (q, k, v))
        logg = mx.pad(logg, [(0, 0), (0, 0), (0, pad)])
        beta = mx.pad(beta, [(0, 0), (0, 0), (0, pad)])
    N, C = (T + pad) // chunk, chunk
    q, k, v = (x.reshape(B, Hv, N, C, x.shape[-1]) for x in (q, k, v))
    logg, beta = logg.reshape(B, Hv, N, C), beta.reshape(B, Hv, N, C)

    gc = mx.cumsum(logg, axis=-1)                                           # log Π_{j≤i} g_j
    tri = mx.tril(mx.ones((C, C), dtype=mx.bool_))
    strict = mx.tril(mx.ones((C, C), dtype=mx.bool_), k=-1)
    diff = gc[..., :, None] - gc[..., None, :]
    decay = mx.where(tri, mx.exp(mx.where(tri, diff, 0.0)), 0.0)             # g_{j+1..i}, i ≥ j
    kb, vb = k * beta[..., None], v * beta[..., None]
    M = mx.where(strict, (kb @ k.swapaxes(-1, -2)) * decay, 0.0)
    # P = (I + M)^-1 for strictly lower-triangular M (see unit_lower_inverse).
    P = unit_lower_inverse(M + mx.eye(C, dtype=f32))
    u = P @ vb                                                              # [B,H,N,C,Dv]
    w = P @ (kb * mx.exp(gc)[..., None])                                    # [B,H,N,C,Dk]
    Aqk = mx.where(tri, (q @ k.swapaxes(-1, -2)) * decay, 0.0)
    qg = q * mx.exp(gc)[..., None]
    kd = k * mx.exp(gc[..., -1:] - gc)[..., None]                           # decay to chunk end
    S = (mx.zeros((B, Hv, Dk, Dv), dtype=f32) if state is None
         else state.astype(f32).swapaxes(-1, -2))                           # [B,H,Dk,Dv]
    outs = []
    for n in range(N):
        v_new = u[:, :, n] - w[:, :, n] @ S
        outs.append(qg[:, :, n] @ S + Aqk[:, :, n] @ v_new)
        S = S * mx.exp(gc[:, :, n, -1])[..., None, None] + kd[:, :, n].swapaxes(-1, -2) @ v_new
    y = mx.concatenate(outs, axis=2)[:, :, :T]                              # [B,H,T,Dv]
    return y.transpose(0, 2, 1, 3).astype(dtype), S.swapaxes(-1, -2)


def patch_qwen35_for_training() -> None:
    """Route Qwen3.5's training-mode Gated DeltaNet through gated_delta_chunked."""
    from mlx_lm.models import gated_delta as gd
    from mlx_lm.models import qwen3_5

    original = gd.gated_delta_update

    def update(q, k, v, a, b, A_log, dt_bias, state=None, mask=None, *, use_kernel=True,
               lower_bound=None, allow_neg_eigval=False):
        if use_kernel or mask is not None:
            return original(q, k, v, a, b, A_log, dt_bias, state, mask, use_kernel=use_kernel,
                            lower_bound=lower_bound, allow_neg_eigval=allow_neg_eigval)
        beta = mx.sigmoid(b) * (2.0 if allow_neg_eigval else 1.0)
        g = (gd.compute_g(A_log, a, dt_bias) if lower_bound is None
             else gd.compute_lower_bound_g(A_log, a, dt_bias, lower_bound))
        return gated_delta_chunked(q, k, v, g, beta, state)

    qwen3_5.gated_delta_update = update

    # Full-attention layers: query blocks, each checkpointed, so the backward pass
    # holds one [heads, block, T] score matrix instead of [heads, T, T]
    # (8k tokens: peak 30 GB → fits in 24 GB). Exact; used only without a KV cache.
    from mlx_lm.models import qwen3_next

    sdpa = qwen3_next.scaled_dot_product_attention

    def blocked(queries, keys, values, cache, scale, mask, sinks=None):
        T = queries.shape[-2]
        if cache is not None or sinks is not None or not (isinstance(mask, str) and mask == "causal") \
                or T <= ATTN_BLOCK or keys.shape[-2] != T:
            return sdpa(queries, keys, values, cache, scale=scale, mask=mask, sinks=sinks)
        outs = []
        for s in range(0, T, ATTN_BLOCK):
            e = min(T, s + ATTN_BLOCK)
            m = mx.arange(e)[None, :] <= (s + mx.arange(e - s))[:, None]
            fn = mx.checkpoint(lambda q, k, v, m=m: mx.fast.scaled_dot_product_attention(
                q, k, v, scale=scale, mask=m))
            outs.append(fn(queries[:, :, s:e], keys[:, :, :e], values[:, :, :e]))
        return mx.concatenate(outs, axis=-2)

    qwen3_next.scaled_dot_product_attention = blocked


ATTN_BLOCK = 1024


# ── model + LoRA ─────────────────────────────────────────────────────────────
DEFAULT_LORA = {"rank": 16, "scale": 20.0, "dropout": 0.0}


def backbone_and_head(model):
    lm = getattr(model, "language_model", model)
    head = getattr(lm, "lm_head", None)
    return lm.model, (head if head is not None else lm.model.embed_tokens.as_linear)


def load_policy(model_id: str, adapter: str | Path | None = None, num_layers: int = -1,
                lora: dict | None = None, train: bool = True):
    """Base model (frozen) + LoRA (new or loaded from `adapter`). Returns (model, tokenizer, config)."""
    from mlx_lm import load
    from mlx_lm.tuner.trainer import grad_checkpoint
    from mlx_lm.tuner.utils import linear_to_lora_layers, load_adapters

    patch_qwen35_for_training()
    model, tok = load(model_id)
    model.freeze()
    if adapter and (Path(adapter) / "adapters.safetensors").is_file():
        model = load_adapters(model, str(adapter))
        cfg = json.loads((Path(adapter) / "adapter_config.json").read_text())
    else:
        lora = lora or DEFAULT_LORA
        linear_to_lora_layers(model, num_layers if num_layers > 0 else len(model.layers), lora)
        cfg = {"fine_tune_type": "lora", "num_layers": num_layers if num_layers > 0 else len(model.layers),
               "lora_parameters": lora, "base_model": model_id}
    if train:
        model.train()
        seen = set()
        for layer in model.layers:          # checkpoint every distinct block class once
            if type(layer) not in seen:
                grad_checkpoint(layer)
                seen.add(type(layer))
    else:
        model.eval()
    return model, tok, cfg


def save_adapter(model, cfg: dict, out: Path, name: str = "adapters.safetensors") -> None:
    from mlx.utils import tree_flatten

    out.mkdir(parents=True, exist_ok=True)
    mx.save_safetensors(str(out / name), dict(tree_flatten(model.trainable_parameters())))
    (out / "adapter_config.json").write_text(json.dumps(cfg, indent=2))


# ── log-probs at selected positions ──────────────────────────────────────────
def token_logprobs(model, ids: mx.array, positions: mx.array, chunk: int = 256) -> mx.array:
    """log p(ids[p] | ids[:p]) for each p in `positions` (all ≥ 1), in order.

    The vocab projection runs only at positions-1, in checkpointed chunks: a
    248k-entry vocab costs ~1 MB of fp32 logits per token, so keeping every
    chunk's logits for the backward pass would add ~2.5 MB per trained token."""
    backbone, head = backbone_and_head(model)
    h = backbone(ids[None])[0]                    # [T, d], final norm applied
    h = h[positions - 1]
    targets = ids[positions]

    def piece(tc):  # targets are closed over: integer indices cannot be checkpoint inputs
        def f(hc):
            logits = head(hc).astype(mx.float32)
            return mx.take_along_axis(logits, tc[:, None], axis=-1)[:, 0] - mx.logsumexp(logits, axis=-1)
        return mx.checkpoint(f)

    return mx.concatenate([piece(targets[s:s + chunk])(h[s:s + chunk])
                           for s in range(0, targets.shape[0], chunk)])
