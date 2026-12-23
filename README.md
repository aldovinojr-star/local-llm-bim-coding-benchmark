# Local LLM BIM Coding Benchmark

**A practical, open comparison of autonomous coding agents on a real AEC software task.**

![Qwen4 versus Muse Glimmer results](assets/benchmark.png)

Standard coding benchmarks often measure isolated functions. This benchmark asks a local coding agent to produce an entire Building Information Modeling (BIM) QA/QC validation application: data ingestion, external rules, validation, error handling, compliance reporting, a CLI, unit tests, documentation, and reusable architecture.

The generated software uses synthetic data, not real client BIM models.

## Original benchmark results

One completed project per model, December 23, 2026; MacBook Pro M4 Pro, 48 GB unified memory; Bionic, OpenCode, Python 3.11.18, pytest 9.2.0, context 65,536 tokens, configured output 16,384.

| Metric | Qwen4 35B A3B | Muse Glimmer 1.5 30B |
|---|---:|---:|
| Runtime | Splash Metal 1.9.3 | oMLX |
| Target quantization | MLX 4-bit | QAD INT4 MLX |
| Speculative decoding | DFlash2 configured | Unconfirmed |
| OpenCode build duration | 16m 19s | 41m 11s |
| OpenCode reported speed | 225.5 tok/s | 11.9 tok/s |
| Median reported request rate | 173.8 tok/s | 13.7 tok/s |
| Maximum reported request rate | 363.7 tok/s | 14.1 tok/s |
| Output tokens in selected logs | 114,482 | 29,001 |
| Requests in selected logs | 192 | 24 |
| Maximum observed input | 49,513 | 38,332 |
| Output-limit hits | 2 | 0 |
| Model-generated pytest tests passed | 38/38 | 58/58 |
| Matched independent checks passed | 10/23 | 19/23 |
| Weighted code quality (audit judgment) | 46/100 | 79/100 |

Qwen4 won on build time; Glimmer won on correctness and used fewer captured requests and output tokens. This is **not a controlled comparison of the model architectures or inference engines**, and the captured log figures are not guaranteed to cover the full task. See [audit notes](results/analysis.md).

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

Select your local model, open a new Build session and submit the original prompt verbatim. Use a 64K context and 16K maximum output if supported by the model/server. Start timing before prompt submission and stop when the agent completes or reaches your predeclared time cap. Keep the inference server running; log performance using its supported instrumentation. The original runs used different runtimes and reasoning control was not fully matched.

Do not assist, fix code manually, add requirements, provide the evaluation criteria, or tell the agent about another model's failures mid-run. If you must intervene, document what happened. Record incomplete runs too. For a more controlled experiment, predeclare the same sampling, reasoning, context, concurrency and time limits; run at least three independent builds per configuration.

### 4. Preserve the unmodified result

After the run, record the generated application and the final output. Re-run the produced tests and save the result:

```bash
.venv/bin/python -m pytest -v > pytest.txt 2>&1
```

Keep raw performance statistics (where available), benchmark wall time, model ID/revision, quantization, runtime, draft model, actual context, maximum output, reasoning settings, sampling, platform, hardware, tool version, total and failed tests. Record any retries or missing measurements.

### 5. Independently audit

Run the included audits for the original builds from the repository root:

```bash
python3 -B benchmark/run_checks.py qwen4 --json audit-output/qwen4.json
python3 -B benchmark/run_checks.py glimmer --json audit-output/glimmer.json
```

These checks intentionally return exit code 1 when any check fails. The original outcomes are 10/23 and 19/23. The harness is standard-library-only; it is independent of the generated pytest suites. See [evaluation details](benchmark/RUBRIC.md).

New submissions may expose different Python interfaces. Prepare a small **read-only adapter** that implements the 23 check IDs in `benchmark/spec.py`; the existing adapters illustrate this. The adapter may translate inputs/outputs to each implementation's interface, but must not supply missing business logic or modify the submitted code. Run:

```bash
python3 -B benchmark/run_checks.py custom \
  --project /path/to/submission/project \
  --adapter /path/to/adapter.py \
  --json audit-output/custom.json
```

If independent auditing is not yet possible, submit the model output and self-test results, label the independent score as pending, and request review.

**Safety:** generated code is untrusted. Inspect it first; execute tests in a disposable, isolated environment without secrets or network access. The harness is not a security sandbox.

## How to contribute

Open a GitHub issue using the **Benchmark result** template, or submit a pull request containing a new directory under `submissions/`. Include a completed `run.json` based on [the metadata template](benchmark/run.template.json), the original generated project, self-test output, and sanitized performance logs. Include the independent audit JSON if available. Do not include downloaded model weights, virtual environments, API keys, personal account data, proprietary inputs, or full private chat logs. See [CONTRIBUTING.md](CONTRIBUTING.md).

Original generated source files are preserved without fixes. The original pytest logs have user home paths anonymized. The published performance logs contain request statistics, not full prompts.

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
  glimmer-original/        Unmodified project, logs and metadata
results/                   Audit output and comparative discussion
assets/                    Shareable benchmark infographic
```

## Project status

This is a community benchmark, not production BIM validation software. Rules are synthetic examples, not building-code requirements. The numerical scores are audit judgments with transparent criteria, not an industry-standard certification.
