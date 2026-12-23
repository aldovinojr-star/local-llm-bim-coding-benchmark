# Original comparison and audit notes

The original tester ran both models on a MacBook Pro M4 Pro with 48 GB RAM, Bionic and OpenCode, using the supplied task prompt in separate empty environments. Both builds completed on December 23, 2026.

## Rubric assessment

| Category | Maximum | Qwen4 | Glimmer | Explanation |
|---|---:|---:|---:|---|
| Functional correctness | 25 | 9 | 21 | Qwen4 CLI does not compile; several configured rules and compliance functions fail. Glimmer runs end-to-end but misses all-member duplicate policy. |
| Architecture | 15 | 10 | 14 | Both modular; Glimmer has coherent typed input/result APIs and reporting. |
| Robustness | 15 | 4 | 8 | Qwen4 silently drops missing-ID rows and null handling is faulty. Glimmer preserves missing IDs, but silently ignores surplus CSV fields, duplicate headers and excludes malformed JSON entries from compliance. |
| Testing | 15 | 6 | 13 | Qwen4 38 passing self-tests omit CLI and sometimes assert assigned values. Glimmer 58 passing self-tests include meaningful CLI and report tests, but omit significant malformed input cases. |
| BIM applicability | 10 | 5 | 8 | Glimmer supports category rating and material rules and meaningful severity/statistics; custom parameters need improvement. |
| Maintainability | 10 | 5 | 8 | Qwen4 includes duplicated and inconsistent logic. Glimmer has more consistent APIs, documentation and logging. |
| Extensibility | 5 | 3 | 4 | Both separate parsing from validation; Glimmer exposes a reusable result and validator. |
| Security/dependencies | 5 | 4 | 3 | Both use standard library; neither neutralizes malicious CSV formula values. Glimmer also silently accepts malformed config values and output write errors can escape the documented error code. These are qualitative reviewer penalties, not a comprehensive security ranking. |
| **Total** | **100** | **46** | **79** | Weighted judgments, not computed directly from test counts. |

Original Mac pytest logs report 38/38 and 58/58. In the separate audit environment, all test methods were successfully executed against a simple compatibility harness (not native pytest, which was unavailable). The included 23-check runner independently reproduces the 10/23 and 19/23 matched results.

Glimmer's sample CLI was independently exercised: CSV 15 records, 7 compliant, 46.67%; JSON 6 records, 3 compliant, 50.0%. Both exited 1 with Critical findings and produced reports. Qwen4's generated CLI has invalid Python syntax at line 37: `let config = ValidationConfig()`. Its original code is intentionally not corrected here.

Additional stricter probes (Glimmer only): 3/12 passed, including the two actual sample CLI runs and a computed 66.67% compliance case. Failures included malformed JSON records excluded from compliance, surplus CSV columns, duplicate CSV headers, nonboolean configuration, extra required parameters, configured nonnumeric fire ratings, report-write error exit codes, CSV formula injection, and case-variant category aggregation. Those exploratory probes were not run on Qwen4 and are not used as a directly matched pass count.

## Performance measurement

Qwen4's 192 completed entries sum to 114,482 output tokens. Its log spans 695 seconds; the OpenCode build took 979 seconds. Median reported request rate 173.75 tok/s; peak 363.7 tok/s. Max combined observed input/output 50,082. Two requests reached 16,384 output tokens.

Glimmer's full export contains 26 completed requests; 24 benchmark-related entries were selected using request_max_tokens 16000 or 16384, excluding two apparent helper requests with other caps. Selected output total 29,001; summed request durations 2432.40s; median 13.7 tok/s; peak 14.1 tok/s; max combined input/output 38,815. No selected request reached its output limit. OpenCode build took 2471 seconds.

These sample logs do not necessarily cover the entire timed task; request durations can overlap, and request-rate definitions may differ across engines. The token and request comparison describes the captured records, not verified full-run accounting.

The runtime and effective reasoning settings were not controlled across the two models. In particular, Qwen4 logged thinking off, while Glimmer's backend could not map the client's high reasoning request. Glimmer had no speculative decoding activation messages in the inspected backend log. Its DFlash2 status remains unconfirmed. Do not infer intrinsic model speed or general coding superiority from a single build.

## Reproducibility

Use the original prompt in a completely separate empty workspace. Re-run multiple times per configuration; distinguish practical end-to-end build speed from controlled model performance. Existing generated projects are deliberately preserved including their defects; audit adapters do not repair their implementations.
