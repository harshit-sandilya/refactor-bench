"""
Harbor's pi agent with a turn budget that leaves the prompt alone.

Harbor's built-in `max_turns` option installs a pi extension that appends "You
have a hard budget of N model turns..." to the system prompt. pi does not record
that sentence in its session file, so training data rebuilt from sessions would
differ from what the model saw. Here the extension only stops the run after N
model turns; the budget is already stated in each task's instruction.md.

Everything else is Harbor's `pi` agent unchanged. Use it as

  PYTHONPATH=eval harbor run -a harbor_pi:RefactorPi --ak version=1.5.2 \
      --ak thinking=off --ak max_turns=20 -m anthropic/claude-sonnet-5-5 ...
"""

from __future__ import annotations

import os

from harbor.agents.installed.pi import Pi

PI_VERSION = (
    "1.5.2"  # pinned: tool schemas, messages and the system prompt depend on it
)


class RefactorPi(Pi):
    """Also caps reply length for local (OpenAI-compatible) models: Harbor writes
    pi's models.json with only the model id, so pi would allow a single reply to
    run for many minutes (seen in the pilot: one 13-minute runaway turn).
    REFACTOR_PI_MAX_TOKENS / REFACTOR_PI_CONTEXT (host environment) set the limits."""

    def _build_custom_models_json(self, access, model_id):
        cfg = super()._build_custom_models_json(access, model_id)
        if cfg:
            for provider in cfg.get("providers", {}).values():
                for m in provider.get("models", []):
                    m.setdefault(
                        "maxTokens",
                        int(os.environ.get("REFACTOR_PI_MAX_TOKENS", "8192")),
                    )
                    m.setdefault(
                        "contextWindow",
                        int(os.environ.get("REFACTOR_PI_CONTEXT", "32768")),
                    )
        return cfg

    @staticmethod
    def _build_max_turns_extension(max_turns: int) -> str:
        return f"""export default function (pi: any) {{
  const maxTurns = {int(max_turns)};
  let completedTurns = 0;
  pi.on("turn_end", (_event: any, ctx: any) => {{
    completedTurns += 1;
    if (completedTurns >= maxTurns) {{
      ctx.abort();
    }}
  }});
}}
"""
