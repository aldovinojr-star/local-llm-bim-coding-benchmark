# Contributing benchmark results

1. Copy the original prompt into an isolated blank work directory; do not show the agent any examples or evaluation files.
2. Record the environment and run metadata using `benchmark/run.template.json`.
3. Preserve the initial completed (or incomplete) project without manual correction.
4. Record self-generated tests and audit results separately, and retain raw benchmark instrumentation if available.
5. Create a uniquely named directory under `submissions/` (e.g. `model-quant-platform-run01`) with `project/`, `run.json`, `pytest.txt`, optional `performance.log`, and optional adapter/audit JSON.
6. Review and redact personal paths, secrets, API keys, proprietary project data, and any unrelated chat history. Never submit model weights or giant environments.
7. Open a pull request or benchmark-results issue with a brief summary, including failures and limitations.

An adapter may bridge a different API but must not replace a missing validation feature or alter the original code. The independent pass count is pending until a reviewer can run equivalent probes.

By submitting files, confirm you have the right to share them. Repository-wide licensing is not assigned in this starter package; the maintainer should select a license before accepting public contributions and participants must review relevant model/output licensing.
