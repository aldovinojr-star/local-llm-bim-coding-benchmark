# I benchmarked Qwen4 35B vs Muse Glimmer 1.5 30B for autonomous coding at 64K and 128K on my M4 Pro 48GB — prompt, code, logs and tests included

I'm a BIM engineer transitioning toward AEC-focused AI engineering, so I wanted to test local models on something more practical than isolated coding puzzles.

Following feedback on my original comparison, I retested both models with 128K context and a 32K maximum output limit (previously 64K/16K). Qwen4 had reached the old output cap twice.

## Hardware and setup

- MacBook Pro M4 Pro, 48 GB unified memory
- Coding harness: OpenCode CLI, Build mode
- Local inference server: Bionic, via OpenAI-compatible API
- Qwen4: lmstudio-community/Qwen4-35B-A3B-MLX-4bit, Splash Metal + RadixArk Qwen4 DFlash2
- Glimmer: seudonym/Muse-Glimmer-1.5-30B-QAD-INT4-MLX-4bit; oMLX baseline (draft unconfirmed), then Splash Metal + meta-models/Muse-Glimmer-1.5-30B-INT4-assistant
- Python 3.11.18 / pytest 9.2.0; one concurrent request

## What is the test?

The agent must build a complete offline Python BIM QA/QC validation application from scratch. It reads CSV/JSON building-element data, checks required attributes, duplicate element and asset IDs, invalid levels and fire ratings, applies external category-specific rules, handles malformed input and inconsistent data types, and generates JSON/CSV compliance reports.

It also needs an argparse CLI, modular architecture with typed dataclasses, sample data, ≥20 meaningful pytest tests, and documentation. Only the standard library is allowed for application code. The goal is a reusable core for later IFC/Revit/FastAPI integration, not geometric or clash detection. All data is synthetic.

## Results

| Configuration | Independent checks /23 | Quality /100 | Median request tok/s | Generated tests |
|---|---:|---:|---:|---:|
| Qwen4 Splash 64K | 10 | 46 | 173.8 | 38/38 |
| Qwen4 Splash 128K | 15 | 61 | 334.4 | 65/65 |
| Glimmer oMLX 64K | 19 | 79 | 13.7 | 58/58 |
| Glimmer Splash 64K | 19 | 82 | 56.2 | 67/67 |
| Glimmer Splash 128K | 21 | 88 | 39.6 | 73/73 |

The 100-point code-quality scores are weighted reviewer judgments for functionality, design, robustness, testing, BIM applicability, maintainability, extensibility and security—not a standardized benchmark. I used an AI-assisted audit with reproducible, separately executable 23-check adapters. They adapt fixtures to each application's interface and bundled rules. Generated tests passing does not imply the software is correct.

## Interesting findings

- Qwen4 improved at 128K and reached a captured combined context of 111,827 tokens. Its two recorded 64K output-cap reaches dropped to zero in the recovered 128K logs.
- Glimmer 128K had the best independent result: 21/23. Its only failures on these specific checks were the strict policy requiring every occurrence of duplicate IDs to be marked. It still has additional robustness issues described in the audit.
- One Glimmer 128K response emitted 16,604 tokens, larger than the previous 16,384 cap, although the run's peak observed combined context was only 45,860.
- Qwen4 128K had the highest median captured decoding speed. Glimmer's generated application was more correct in this task. Raw tok/s alone does not settle agentic software quality.
- The original OpenCode wall times were Qwen4 64K 16m19s, Glimmer oMLX 64K 41m11s, and Glimmer Splash 64K 12m33s. The 128K logs cover 12m18s (Qwen4) and 18m28s (Glimmer); these are captured intervals, not verified full build times.

## Reproduce it

Public repository: https://github.com/aldovinojr-star/local-llm-bim-coding-benchmark

The prompt is in benchmark/PROMPT.md. Use a fresh directory **outside the repository** so the coding agent cannot see reference solutions or the evaluation criteria. Run it once without hints or manual fixes, preserve the generated project and log your configuration. You can then contribute your own results as an issue or pull request, including incomplete/failed runs.

Caveats: these are single runs per configuration, not replicated trials; context and output changed together; inference runtimes, drafters and effective reasoning settings differ (Qwen's thinking was off; Glimmer's effective reasoning was not verified). Captured rates and tokens are incomplete and may be defined differently across engines. The 64K Glimmer Splash workspace setup also differed. These results compare practical configurations, not intrinsic model quality or a universal ranking.

I'd love to see how other local models and coding harnesses do on the same task, especially on Apple Silicon and NVIDIA GPUs. If you try it, please share your model, runtime, context/output cap, hardware, end-to-end time and independent correctness results.
