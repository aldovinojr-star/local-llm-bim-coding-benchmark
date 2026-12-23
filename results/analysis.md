# Five-run audit: December 23–24, 2026

## What the scores mean

See [rubric](../benchmark/RUBRIC.md) and the historical [baseline audit](baseline-v1-analysis.md). One build per configuration. The 23 checks are matched, adapted to each generated API and its supplied rules; not a common black-box test dataset and not an industry-standard score. No generated code was corrected. Mac logs show all generated tests passed; a separate standard-library compatibility harness executed those methods as well (native pytest was unavailable in the audit environment). Independently run the included 23-check adapters.

| Rubric category | Max | Qwen4 64K | Qwen4 128K | Glimmer oMLX 64K | Glimmer Splash 64K | Glimmer Splash 128K |
|---|---:|---:|---:|---:|---:|---:|
| Functional correctness | 25 | 9 | 15 | 21 | 20 | 22 |
| Architecture | 15 | 10 | 12 | 14 | 14 | 15 |
| Robustness | 15 | 4 | 6 | 8 | 11 | 11 |
| Testing quality | 15 | 6 | 10 | 13 | 14 | 14 |
| BIM applicability | 10 | 5 | 5 | 8 | 8 | 9 |
| Maintainability | 10 | 5 | 6 | 8 | 8 | 9 |
| Extensibility | 5 | 3 | 4 | 4 | 4 | 5 |
| Security and dependencies | 5 | 4 | 3 | 3 | 3 | 3 |
| **Total** | **100** | **46** | **61** | **79** | **82** | **88** |
| Matched checks passed | 23 | 10 | 15 | 19 | 19 | 21 |

## Findings

- **Qwen4 64K:** CLI contains invalid Python syntax (`let config = ValidationConfig()`); silently drops missing identifier/category records, required/numeric rules fail; self-tests do not cover key defects.
- **Qwen4 128K:** declared console entry point works, but `python -m bim_qa.cli` silently does nothing. Default CLI uses only two of eight required fields; explicit bundled rules change its own "valid" CSV result from 15/15 to 5/15 compliant. CSV layout omits compliance percentages; configured severity and allowed levels are ignored. Non-scalar IDs/categories crash. Duplicate detection marks only subsequent records, and category material rules do not exist. 65 generated tests pass but some only check whether output exists or accept either success/violation exit codes.
- **Glimmer oMLX 64K:** actual sample CLI CSV 7/15 compliant (46.67%), JSON 3/6 (50%). Later duplicate occurrences only; malformed JSON entries skipped, unrelated CSV accepted. See historical notes.
- **Glimmer Splash 64K:** sample CSV and JSON 7/12 compliant (58.33%), correct report output with `--fail-on-critical` and exit 1. Rejects mixed malformed JSON; category material allow-lists not implemented and unrelated schema accepted. Duplicate detection later-only. Programmatic elements share default `source_index=0`, causing category/compliance miscount; category required list replaces global rules. Output handling and CSV formatting improved, but unescaped formula values remain.
- **Glimmer Splash 128K:** sample CSV 8/14 (57.14%), JSON 2/6 (33.33%); identical with default and explicit bundled config and exit 1. Independent checks fail only the strict all-occurrence duplicate policy (both ElementID and AssetID). Supports material allow-lists, rejected unrelated CSV headers, properly combines global and category requirements and fixed default index collision. Remaining exploratory defects: surplus row values silently discarded; JSON nested values stringified and accepted for required fields, canonical JSON key collisions overwrite values; same JSON/CSV output path overwrites one report; invalid UTF-8 raises traceback; CSV formula injection not mitigated; category stats split case variants. The generated CLI's output-error exit 3 is documented and distinct. Synthetic sample datasets differ and their compliance percentages are not model quality scores.

## Performance and controlled-comparison limits

| Run | OpenCode build | OpenCode rate | Captured log interval | Entries | Output tokens | Median request tok/s | Peak | Largest combined | Config cap reached |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| Qwen4 64K | 16m19s | 225.5 | 11m35s | 192 | 114482 | 173.75 | 363.7 | 50082 | 2 |
| Qwen4 128K | Unknown | Unknown | 12m18s | 164 | 184600 | 334.4 | 369.2 | 111827 | 0 |
| Glimmer oMLX 64K | 41m11s | 11.9 | Not established | 24 selected | 29001 | 13.7 | 14.1 | 38815 | 0 |
| Glimmer Splash 64K | 12m33s | 48.4 | 11m08s | 23 | 29828 | 56.2 | 72.9 | 43155 | 0 |
| Glimmer Splash 128K | Unknown | Unknown | 18m28s | 15 | 34499 | 39.6 | 51.1 | 45860 | 0 |

Captured counts, cap reaches and speeds describe available logs only, not total agent activity. Splash 128K Glimmer request 5 emitted 16,604 tokens (above the prior 16,384 cap), but max combined context stayed below 64K. Qwen4 128K used 111,827 combined tokens. Qwen4's 128K log ends before final source files were modified. Glimmer recovered log is transcribed from the tester's terminal output; the first request is missing. oMLX selected 24 of 26 completions via configured caps 16000/16384. Median per-request decoding rates are not whole-session rates and may differ in definition across backends. No end-to-end 128K times or peak memory/swap measurements were supplied.

The tested configurations differ in model, quantization, runtime, draft, reasoning behavior and possibly sampling. Both context and output caps changed together, so neither variable is independently isolated. The Glimmer Splash 64K run started from the home directory and created a subproject instead of the prepared workspace. Versions/revisions and effective reasoning for Glimmer are not fully verified. The observed Qwen4 128K run had thinking off; Glimmer reported effort absent and warnings that custom "high" could not map. There is one build per configuration; no variance estimates. The strongest claim supported is that this Glimmer 128K *submission* scored best in this audit, whereas Qwen4 128K reported the highest captured median decode rate.

## Reproduction and next experiments

Use the exact prompt in fresh folders outside the repository and no manual fixes. Repeat each configuration at least three times; report failures and timeout limits in advance. Match agent version, reasoning, sampling, hardware, backend and token budgets where possible. Then isolate context from output using a pre-declared factorial comparison where the backend supports it. Record actual full-run time and memory, not only request rate. For new code interfaces use an adapter; do not modify generated code to pass checks.
