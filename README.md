# Refactor Bench

A Python refactoring benchmark and RL environment, and the experiment it was built
for: can **Qwen3.5-9B** be taught to refactor through **teacher distillation followed
by RL on verifiable rewards (RLVR)**, under a real agent harness, without losing its
general coding ability?

- **35 tasks** as [Harbor](https://github.com/laude-institute/harbor) tasks: 25 for
  training and 10 for evaluation, on disjoint codebases ([`refactor-data/`](refactor-data/)).
- **Deterministic, verifiable reward** from lint, style, dead-code, complexity and test
  graders, gated on preserved behaviour. There is no LLM judge.
- **One harness everywhere:** [pi](https://www.npmjs.com/package/@earendil-works/pi-coding-agent) 1.5.2 inside each
  task's container. It is used for teacher data, training rollouts and evaluation.
- **One grader everywhere:**
  - the Harbor verifier;
  - the [OpenEnv](https://github.com/meta-pytorch/OpenEnv) environment
    ([`refactoring_environment/`](refactoring_environment/)), a thin layer with pi-style tools;
  - task validation.
- **Training stack for a Mac** (MLX + LoRA on the 4-bit model): whole-episode
  distillation and multi-turn GRPO.

## Results

_Not run yet for Qwen3.5-9B._ `train/pipeline.sh` produces the table in
[`results/README.md`](results/README.md) with `scripts/make_report.py`. It reports:

- Refactor Bench score with a 95% CI;
- its split into dense, partial and all-or-nothing tasks, and the unseen categories;
- solved, improved and broken rates;
- HumanEval(+), MBPP(+), Aider polyglot (Python) and SWE-bench Verified mini.

It covers the base model, the distilled model and the GRPO model.

The earlier rounds trained Qwen2.5-Coder-1.5B with a custom text protocol; see
[Lessons from rounds 1–2](#lessons-from-rounds-12).

## Tasks

| split                 | tasks | used for                                          |
| --------------------- | ----- | ------------------------------------------------- |
| `refactor-data/train` | 25    | teacher trajectories, distillation, GRPO rollouts |
| `refactor-data/eval`  | 10    | every reported number; never trained on           |

The two splits are different codebases. [`refactor-data/validate.py`](refactor-data/validate.py)
rejects any training task that shares more than 20% of its 8-line blocks, or half of its
identifiers, with an eval task. It also requires:

- every task's tests pass before any change;
- doing nothing scores exactly 0 and the reference solution scores ≥ 0.9;
- the reference improves quality by at least 0.4.

| category                                       | train | eval                                  |
| ---------------------------------------------- | ----- | ------------------------------------- |
| lint cleanup                                   | 3     | `lint-cleanup`, `lint-cleanup-v2`     |
| style enforcement                              | 3     | `style-enforcement`                   |
| dead-code removal                              | 3     | `dead-code-removal`                   |
| type annotations                               | 3     | `type-annotation-pass`                |
| guard clauses                                  | 3     | `guard-clause-flattening`             |
| duplicate-logic extraction                     | 3     | `duplicate-logic-extraction`          |
| god-class split                                | 3     | `god-class-split`                     |
| extract function, dict dispatch, mixed cleanup | 4     | —                                     |
| algorithmic decomposition                      | —     | `module-decompose` (unseen category)  |
| cross-module rename                            | —     | `snake-case-rename` (unseen category) |

How the reward rewards partial progress differs a lot by task. Applying each reference
solution one change at a time (`scripts/reward_granularity.py`) shows two kinds:

- **Dense tasks** (lint, dead code, types): most single correct fixes already score above 0.
- **All-or-nothing tasks** (renames, god-class and module splits, duplicate extraction):
  nothing scores until the refactor is consistent everywhere.

Results are reported for each group.

## Reward

```
Q        = Σ weight_g · score_g      per-task graders, each in [−1, 1]: the share of the baseline's
                                     problems removed, negative in proportion when problems are added
broken   = a .py file does not compile, OR the test suite cannot run, OR fewer tests pass
           than before, OR tests/ was edited
reward   = −1                                              if broken
         = clip((Q − Q_noop) / (Q_oracle − Q_noop), −1, 1)  otherwise
```

- **Zero point and scale:** `Q_noop` is the quality of the untouched repo, so doing nothing
  scores exactly 0. `Q_oracle` is the reference solution's (`tests/reference.json`), so
  the reference scores 1.
- **A positive reward needs both** behaviour intact _and_ better code
  ([`docs/grading_system.md`](docs/grading_system.md)).
- **Edits are found by comparing files** with the untouched repo, not via git, so rewriting
  git history cannot hide an edit to `tests/`.
- **Pinned toolchain:** the graders use the task images' Python 3.11 and tool versions.

**Reward hacks and flaws we found and closed:**

- **Code that doesn't parse looked perfectly clean:** the static graders skip unparseable
  files. Now any behaviour break scores −1.
- **The round-1 reward ranked broken edits above doing nothing**
  (`0.8·gate·quality + 0.2·efficiency`): the no-op earned about 0.3 for free.
- **Round 2's flat −0.25 penalty** for any grader regression pushed many individually
  correct steps below doing nothing. The graders are now signed and proportional.
- **Graders that crash or have nothing to find** now score 0 instead of a perfect 1.

[`refactor-data/GRADER_NOTES.md`](refactor-data/GRADER_NOTES.md) lists what was fixed and
what remains.

## Agent harness

Every model, teacher and student alike, runs as **pi 1.5.2 in the task's Harbor
container**, through [`eval/harbor_pi.py`](eval/harbor_pi.py).

- **Workspace:** `/app` is a git repository with the untouched code tagged `baseline`. The
  agent can `git diff baseline` and `git checkout baseline -- f`.
- **Tools:** pi's own `read`, `write`, `edit` and `bash`.
- **`refactor-check`** is installed in every image. It reports compile errors,
  `tests n/m pass (before: k/m)` and lint violations, but never the score.
- **Turn budget:** each task's `max_steps`, enforced without editing the system prompt.
  Harbor's built-in cap adds a sentence that pi doesn't record in its session file.
- **Reply cap:** local models are capped at 8,192 tokens per reply.
- **Serving local models** ([`eval/serve.sh`](eval/serve.sh)):
  - mlx-lm with thinking off;
  - tool arguments that contain code with backslashes are decoded instead of rejected;
  - keep-alive bytes while a long tool call is generated, so pi's 300-second HTTP timeout
    doesn't fire.
- **OpenEnv** offers the same tools (identical arguments, limits and messages) plus `check`
  and `submit`, for in-process use.

## Training

1. **Teacher trajectories** ([`train/generate_teacher.py`](train/generate_teacher.py)):
   - **Harness:** Claude Sonnet 5.5 solves the 25 training tasks under the student's exact harness.
   - **Grading:** the shared verifier grades every run.
   - **Conversion:** pi's session files become chat episodes with tool calls
     ([`train/pi_sessions.py`](train/pi_sessions.py)).
   - **The system prompt is rebuilt exactly as pi sent it.**
2. **Distillation** ([`train/distill.sh`](train/distill.sh)):
   - **Filter:** keep episodes that didn't break behaviour and scored ≥ 0.1.
   - **Mix:** 25% general-coding replay is mixed in: Magicoder OSS-Instruct prompts
     (arXiv:2312.02120; decontaminated, plus our own 10-gram check against HumanEval+/MBPP+),
     answered by the base model itself (self-distillation, arXiv:2402.13669).
   - **Whole-episode SFT:** each episode is rendered once with Qwen3.5's chat template and
     pi's tool schemas, and **every assistant turn is learned in one pass**
     ([`train/episodes.py`](train/episodes.py)). We checked that each turn renders exactly
     as the model generated it.
   - **Checkpoint choice:** by rollouts on training tasks, not validation loss. If no
     checkpoint improves any episode, the pipeline stops.
   - **Related work:** this is rejection-sampling fine-tuning on agent trajectories, as in STaR
     (arXiv:2203.14465), RFT (arXiv:2308.01825), ReST-EM (arXiv:2312.06585), FireAct
     (arXiv:2310.05915), AgentTuning (arXiv:2310.12823) and SWE-Gym (arXiv:2412.21139).
3. **GRPO** ([`train/run_grpo.sh`](train/run_grpo.sh), [`train/grpo.py`](train/grpo.py)):
   - **Rounds:** the policy solves every training task K times under pi in Harbor, then gets a
     LoRA update.
   - **Advantage:** reward − group mean (Dr. GRPO, arXiv:2503.20783).
   - **Loss:** token-level PPO-clip plus a k3 KL penalty over all assistant tokens of the episode.
   - **Teacher-guided groups:** a task where no rollout beats doing nothing gets two verified
     teacher episodes as off-policy group members (cf. LUFFY, arXiv:2504.14945). Otherwise
     that group has no gradient, or it rewards giving up.
   - **References:** GRPO (arXiv:2402.03300); RLVR as in Tülu 3 (arXiv:2411.15124) and
     DeepSeek-R1 (arXiv:2501.12948).
4. **Fitting a 9B on a Mac** ([`train/mlx_utils.py`](train/mlx_utils.py)):
   - **The obstacle:** in training mode, mlx-lm runs Qwen3.5's 24 linear-attention (Gated
     DeltaNet) layers as a per-token loop. Backprop keeps about 2 MB per token per layer.
   - **Chunked linear attention:** we added the exact chunkwise form (arXiv:2412.06464), with
     a block triangular inverse. It matches mlx-lm's reference loop to 10⁻⁶.
   - **Other memory fixes:** checkpointed query-blocked attention, and a checkpointed
     vocabulary projection.
   - **Result:** an 8k-token episode trains in 17.5 GB, at 130 s per forward + backward pass.
   - **Longer episodes** keep their complete early turns, and the scripts count how many were
     truncated.

No stage of the pipeline reads an eval score to make a decision.

## Lessons from rounds 1–2

Rounds 1–2 trained Qwen2.5-Coder-1.5B through a custom text protocol (SEARCH/REPLACE
edit blocks and JSON actions), because the 1.5B couldn't drive a tool-calling harness.
Every model, including after distillation and GRPO, stayed at or below doing nothing on
the eval tasks. The logs showed why:

- **Teacher data never showed repairs.** The round-1 teacher almost never needed one, so
  the student learned "edit, then submit".
- **The student couldn't produce a working edit.** Its SEARCH text didn't match the file,
  or it hallucinated whole-file rewrites. After distillation it learned the safe exit
  instead: view a file, then submit (score exactly 0). GRPO had almost no positive
  episodes to amplify, so 0.5% of round-1 rollouts improved the code and 0% in round 2.
- **Rewards were flawed:** broken edits outranked doing nothing (round 1), and a flat
  penalty pushed correct partial steps below zero (round 2).
- **Reward was sparse on half the tasks:** they only pay for a complete, consistent refactor.
- **The local grader ran on a different Python (3.14) from the verifier (3.11).**

**Pilot with larger models.** Under pi, Qwen3.5-4B solved an easy eval task outright
(1.00), scored partial credit on harder training tasks, and broke the hardest ones. That
spread is what RL needs, and it led to the move to Qwen3.5-9B and pi. Round-1/2 outputs
are archived in `results/archive/`.

## Reproduce

```bash
# environment + tests (Python 3.11, pinned grading toolchain)
cd refactoring_environment && uv sync && uv run pytest -m "not slow" && cd ..

# tasks: regenerate Harbor scaffolding, check quality/leakage, write reference scores
uv run --project refactoring_environment python refactor-data/build.py
uv run --project refactoring_environment python refactor-data/validate.py --write-refs
harbor run -p refactor-data/eval -a oracle            # every eval task → reward 1

# tooling: Harbor CLI, Docker, MLX venv, benchmark venv (benchmarks/*.sh)
uv venv train/.venv-mlx && uv pip install --python train/.venv-mlx mlx-lm transformers

# everything: base eval → replay → teacher (needs ANTHROPIC_API_KEY) → distill → eval → GRPO → eval → report
train/pipeline.sh
```

## Repository layout

```
refactor-data/            35 Harbor tasks (train/, eval/), build.py, validate.py, grader notes
refactoring_environment/  shared grader (grading.py, graders/), OpenEnv environment with pi-style
                          tools, refactor-check, Harbor verifier entry point, tests
eval/                     pi agent for Harbor, model server, full-eval script, Refactor Bench summary
train/                    teacher generation, pi session conversion, episode tokenisation, SFT,
                          rollouts, GRPO, MLX training utilities, pipeline.sh
benchmarks/               EvalPlus, Aider polyglot, SWE-bench mini runners
scripts/                  report generator, reward-granularity analysis
results/                  benchmark scores, Harbor jobs, teacher data, training curves, analysis
docs/grading_system.md    grader and reward definitions
```

## Future work

**Training**

- Per-step credit assignment, using grades of intermediate workspace states.
- Iterated teacher data on the distilled student's own states (DAgger-style).
- A curriculum of small, single-smell tasks before the all-or-nothing ones.

**Model and efficiency**

- A fused Metal kernel with a backward pass for the chunked Gated DeltaNet, to speed up
  training.
- Episodes longer than 8k tokens on 24 GB (sequence packing across turns, KV offload).

**Environment and data**

- More tasks, built by injecting smells into real open-source modules.
- A clone detector, so duplicate-logic tasks measure duplication directly.
- Check that the reward agrees with human ratings of refactor quality.

## License

MIT, see `refactoring_environment/pyproject.toml`.
