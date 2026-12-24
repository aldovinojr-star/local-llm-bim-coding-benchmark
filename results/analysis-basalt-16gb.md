# Basalt on a 16 GB Windows card: Qwen4 + Glimmer 128K runs, and the VRAM cliff

Two runs (2026-12-23) on **Basalt 0.11.0** — an OpenAI-compatible CUDA engine on Windows —
using the same prompt, harness (OpenCode 2.6.7 Build mode) and audit (23-check adapter +
RUBRIC weighted review) as the existing five runs. The runtime differs from Splash Metal /
oMLX, so these scores are directly comparable *within this pair* and only directionally
across runtimes. Both runs used reasoning **xhigh** (the original five had reasoning off or
unverified) — a disclosed confound wherever these numbers are compared.

## Rig

| Component | Value |
|---|---|
| GPU | NVIDIA RTX 5070 Ti 16 GB GDDR7 (Windows WDDM) |
| CPU | Intel i5-13600KF |
| RAM | 32 GB DDR5-6400 |
| OS | Windows 11 Education (build 26300) |
| Engine | Basalt 0.11.0 (OpenAI-compatible server, 127.0.0.1:8080) |
| Agent | OpenCode 2.6.7, Build mode |
| Per-run env | uv-managed venv: Python 3.11.18 + pytest 9.2.0 (exact versions from the originals) |

## Exact models and configuration

| | Qwen4-35B-A3B | Muse Glimmer 1.5 30B |
|---|---|---|
| Pack | `Qwen4-35B-A3B-NVFP4.basalt` (NVFP4) | `Muse-Glimmer-1.5-30B-STQ-3.00bpw-Attn3.50.basalt` (STQ) |
| Size | 32.02 GB | 13.86 GB |
| sha256 | `09bc931b1a7b8e2544fcc2b9d8c567f72e778fd4b4cbad0d7c21f7a74e3d07c0` | `5331df43e820378e271b54d5f964c0a4f6859ce45cc21c9a21c9a3fdf40182ed` |
| max-context | 262144 (v2 declared 131072; actual larger, disclosed) | 131072 (matches declaration) |
| kv | int8 | int8 |
| Drafting | MTP (engine default) | `spec 0` — the DFlash-2 drafter's +1.74 GiB does not fit beside the weights on 16 GB WDDM |
| Other | kv-resident 20480, ple-io direct, max-running 1 | vram-reserve 300 MiB, vision dynamic, max-running 1 |

Both entries idle-unload at 900 s; a swap between the two models adds a ~5 s warm load to the
first request (included in wall time, disclosed in each run.json).

## Results

| Run | Wall | Self-tests | Independent checks | Weighted score | Peak context |
|---|---:|---:|---:|---:|---:|
| qwen4-basalt-128k | 393 s | 89/89 | 20/23 | 90/100 | ~81.6K |
| glimmer-basalt-128k | 505 s | 72/72 | 19/23 | 83/100 | ~37.8K |

Failed checks:

- **Both runs:** `duplicate_element`, `duplicate_asset`, `category_material`. The strict
  harness policy requires duplicates to be flagged on *both* records; both models flagged
  later occurrences only. Neither produced category material allow-list validation.
- **Glimmer additionally:** `unrelated_csv` — it preserves an unrelated CSV schema instead
  of rejecting it. Qwen4's strict parser passed the unrelated-CSV and mixed-JSON rejections.
- RUBRIC category breakdowns and qualitative reviews are in each run.json's notes; per-check
  detail is in `results/<id>-audit.json`.

Neither run was context-bound (31% and 29% of their limits). A separate 4-task generation
suite (not this benchmark) measured 99.60 s total for Qwen4 vs 109.33 s for Glimmer;
vendor-class decode on this card is ~133 tok/s for Qwen4 with MTP drafting vs ~54–60 tok/s
for Glimmer at spec 0.

## The memory issue: a 3.50bpw pack that would not stay loaded

Attempted the same day (2026-12-23) and **scrapped before any benchmark run**. Goal: an A/B
of the quantization pack alone — STQ 3.50bpw-Attn4.00 (vendor Top-1 94.27%, KLD 0.0353)
vs the 3.00bpw pack (92.43%, 0.0638), everything else identical.

Timeline (numbers from Basalt's load planner and load responses):

1. At the proven 131072 ctx: **refused** — "needs 2279 MiB, 1993 available". A first attempt
   racing the Qwen4 teardown saw "needs 2345 MiB, 1286 available": free VRAM swings
   ~0.5–0.7 GiB with teardown state alone.
2. Dropping to 65536 ctx **loaded** in a controlled smoke: native 65536, VRAM
   14,043/16,303 MiB, ~56.6 tok/s counting probe, image input OK.
3. In daily use, swap-in attempts **failed repeatedly**: "needs ~1837–1903 MiB, 1554–1777
   available". The requirement barely moved when ctx dropped because it is dominated by a
   fixed ~1.4 GiB pool (workspace + attention rings + scratch); what moved was *available*,
   which swings 1.5–2.0 GiB with desktop load on WDDM.
4. Scrapped and reverted to 3.00bpw @ 131072: loads with VRAM 12,754/16,303 MiB (~3.5 GiB
   headroom) — the state that ran the benchmarks above.

Lessons for 16 GB Windows cards:

- **Keep >=400 MiB headroom.** An edge-of-cliff pack (~0.2–0.4 GiB here) fails intermittently
  on desktop VRAM noise, not on a real capacity limit.
- **Context is not the only lever.** The fixed pool dominates the requirement. Vision-off
  buys back ~261 MiB (a text-only bench could afford it); the drafter must stay at spec 0
  beside a >14 GiB pack on WDDM.
- **Bigger is not faster.** The 3.50 pack decoded slightly slower than the 3.00 (vendor
  spec-0 class ~54 vs ~60 tok/s); its only upside was quantization quality, which this stack
  never got to prove.
- **No config hot-reload.** An engine restart re-reads the *in-memory* config, so file edits
  need a full server restart. Verify a change via the load response's `context.native` field,
  not the file on disk — two verification loads during this episode hit a pre-revert process
  and reported the stale 65536.

## Limitations

- One build per configuration; no variance estimates.
- Basalt emits no Splash-style per-request performance log, so `captured_*` fields are null;
  `wall_seconds` comes from the OpenCode session timeline.
- The v2 protocol's 32768 output cap is **not enforced**: OpenCode sends no `max_tokens` and
  Basalt reads it per request.
- Reasoning xhigh on both runs differs from the original five (off/unverified); the score
  jump vs the original Qwen4 runs (46, 61) is not attributable to the runtime alone.
- The 3.50bpw A/B was never benchmarked (scrapped before the run); its prep metadata
  (workspace + run.json template) remains available on request.

## Reproduction

Per-run artifacts: `submissions/<id>/` (project, run.json, pytest.txt, adapter.py,
audit.json, final-summary.md). Rollups: `results/<id>-audit.json` and rows in
`results/comparison.csv` / `comparison.json`. Prompt: `benchmark/PROMPT.md`, with only the
ENVIRONMENT section's two venv-path lines adapted for Windows (disclosed in run.json).
