# Local LLM BIM Coding Benchmark

**A practical, open comparison of autonomous coding agents on a real AEC software task.**

![Qwen4 versus Muse Glimmer results](assets/benchmark-v2.png)

Standard coding benchmarks often measure isolated functions. This benchmark asks a local coding agent to produce an entire Building Information Modeling (BIM) QA/QC validation application: data ingestion, external rules, validation, error handling, compliance reporting, a CLI, unit tests, documentation, and reusable architecture.

The generated software uses synthetic data, not real client BIM models.

## Results (v2 — five runs, December 23–24, 2026)

**MacBook Pro M4 Pro, 48 GB unified memory · Bionic · OpenCode Build · Python 3.11.18 · pytest 9.2.0.** Each row is one build, not an average of replicated trials.

| Model / runtime | Context / output | Quality /100 | Independent /23 | Generated tests passed | Median request tok/s | OpenCode wall time |
|---|---|---:|---:|---:|---:|---:|
| Qwen4 35B A3B MLX 4bit / Splash + DFlash2 | 64K / 16K | 46 | 10 | 38/38 | 173.8 | 16m19s |
| Qwen4 35B A3B MLX 4bit / Splash + DFlash2 | 128K / 32K | 61 | 15 | 65/65 | **334.4** | Not reported |
| Muse Glimmer 1.5 30B QAD / oMLX (draft unconfirmed) | 64K / 16K | 79 | 19 | 58/58 | 13.7 | 41m11s |
| Muse Glimmer 1.5 30B QAD / Splash + official INT4 Assistant | 64K / 16K | 82 | 19 | 67/67 | 56.2 | 12m33s |
| Muse Glimmer 1.5 30B QAD / Splash + official INT4 Assistant | 128K / 32K | **88** | **21** | 73/73 | 39.6 | Not reported |

Qwen4 128K used up to 111,827 combined tokens; Glimmer 128K peaked at 45,860 and one response generated 16,604 tokens, above the old output cap. Glimmer's two failed checks reflect the stricter benchmark's all-occurrences duplicate policy. Qwen4 128K had no captured cap reaches, compared with two at 64K. All log statistics are for captured requests only. The 128K log intervals (12m18s and 18m28s) are **not verified full build times**.

See [all results and limitations](results/analysis.md), [machine-readable CSV](results/comparison.csv), [JSON metadata](results/comparison.json), and [historical baseline](results/baseline-v1-analysis.md). Source projects are preserved, including defects.

## Reproduce the benchmark with your own model

### 1. Read only the task prompt

The [original benchmark prompt](benchmark/PROMPT.md) is the exact text supplied by the original tester.

Use a completely fresh directory **outside this repository** so the model cannot see the previous submissions, evaluation scripts, or scoring rubrics. Do not let it inspect those files before completing its build.

### 2. Set up the task environment

Example for macOS/Linux:

```bash
mkdir -p ~/AI-Benchmark/MyModel_64K
cd ~/AI-Benchmark/MyModel_64K
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install pytest==9.2.0
python --version
python -m pytest --version
```

Installing pytest is preparation **before** starting the timed task. If exact versions are unavailable, record what you used. On Windows, create the equivalent venv using your Python 3.11 install and document any platform-related prompt changes. Do not require an inference backend that other platforms cannot use; record differences.

### 3. Run the coding agent

For the original OpenCode setup:

```bash
opencode
```

Select your local model, open a new Build session and submit the original prompt verbatim. For v1 use 65,536 context and 16,384 output; for v2 use 131,072 context and 32,768 output if supported by the model/server. Predeclare the configuration and verify actual runtime settings. Record differences rather than silently altering limits. Start timing before prompt submission and stop when the agent completes or reaches your predeclared time cap. Keep the inference server running; log performance using its supported instrumentation. The original runs used different runtimes and reasoning control was not fully matched.

Do not assist, fix code manually, add requirements, provide the evaluation criteria, or tell the agent about another model's failures mid-run. If you must intervene, document what happened. Record incomplete runs too. For a more controlled experiment, predeclare the same sampling, reasoning, context, concurrency and time limits; run at least three independent builds per configuration.

### 4. Preserve the unmodified result

After the run, record the generated application and the final output. Re-run the produced tests and save the result:

```bash
.venv/bin/python -m pytest -v > pytest.txt 2>&1
```

Keep raw performance statistics (where available), benchmark wall time, model ID/revision, quantization, runtime, draft model, actual context, maximum output, reasoning settings, sampling, platform, hardware, tool version, total and failed tests. Record any retries or missing measurements.

### 5. Independently audit

Run the included audits for the five builds from the repository root:

```bash
python3 -B benchmark/run_checks.py qwen4 --json audit-output/qwen4.json
python3 -B benchmark/run_checks.py glimmer --json audit-output/glimmer.json
python3 -B benchmark/run_checks.py qwen4-128k --json audit-output/qwen4-128k.json
python3 -B benchmark/run_checks.py glimmer-splash-64k --json audit-output/glimmer-splash-64k.json
python3 -B benchmark/run_checks.py glimmer-splash-128k --json audit-output/glimmer-splash-128k.json
```

These checks intentionally return exit code 1 when any check fails. Expected outcomes in command order: 10/23, 19/23, 15/23, 19/23, 21/23. The harness is standard-library-only; it is independent of the generated pytest suites. See [evaluation details](benchmark/RUBRIC.md).

New submissions may expose different Python interfaces. Prepare a small **read-only adapter** that implements the 23 check IDs in `benchmark/spec.py`; the existing adapters illustrate this. The adapter may translate inputs/outputs to each implementation's interface, but must not supply missing business logic or modify the submitted code. Run:

```bash
python3 -B benchmark/run_checks.py custom \
  --project /path/to/submission/project \
  --adapter /path/to/adapter.py \
  --json audit-output/custom.json
```

If independent auditing is not yet possible, submit the model output and self-test results, label the independent score as pending, and request review.

**Safety:** generated code is untrusted. Inspect it first; execute tests in a disposable, isolated environment without secrets or network access. The harness is not a security sandbox.

Performance summaries (use the correct configured limit):

```bash
python3 benchmark/summarize_logs.py splash submissions/qwen4-128k/performance.log --output-limit 32768
python3 benchmark/summarize_logs.py splash submissions/glimmer-splash-64k/performance.log --output-limit 16384
python3 benchmark/summarize_logs.py omlx submissions/glimmer-original/performance.log --benchmark-only
```

The oMLX selection flag reproduces the original filter and is not a universal filter for later experiments. Cap reaches mean captured output at or above the configured/request limit, not independently verified termination reasons.

## How to contribute

Open a GitHub issue using the **Benchmark result** template, or submit a pull request containing a new directory under `submissions/`. Include a completed `run.json` based on [the metadata template](benchmark/run.template.json), the original generated project, self-test output, and sanitized performance logs. Include the independent audit JSON if available. Do not include downloaded model weights, virtual environments, API keys, personal account data, proprietary inputs, or full private chat logs. See [CONTRIBUTING.md](CONTRIBUTING.md).

All five generated source projects are preserved without fixes. Pytest logs have user home paths anonymized. Glimmer 128K recovered log was transcribed from the tester's terminal. It includes completion records 2–16. The published performance logs contain request statistics, not full prompts.

## Repository structure

```text
benchmark/
  PROMPT.md                Exact original task
  RUBRIC.md                Scoring and evaluation methodology
  spec.py                  23 common independent checks
  run_checks.py            Standard-library audit runner
  summarize_logs.py        Captured performance analysis
  adapters/                Read-only submission-specific adapters
  run.template.json        Model/run metadata schema
submissions/
  qwen4-original/          Unmodified project, logs and metadata
  glimmer-original/        oMLX 64K project, logs and metadata
  qwen4-128k/               Qwen4 128K project, logs and metadata
  glimmer-splash-64k/       Glimmer Splash 64K project, logs and metadata
  glimmer-splash-128k/      Glimmer Splash 128K project, logs and metadata
results/                   Audit output and comparative discussion
assets/                    Shareable benchmark infographic
```

## Project status

This is a community benchmark, not production BIM validation software. Rules are synthetic examples, not building-code requirements. The numerical scores are audit judgments with transparent criteria, not an industry-standard certification.
