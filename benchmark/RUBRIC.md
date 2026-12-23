# Independent evaluation

Separate **observed test outcomes** from **weighted reviewer judgment**. Do not equate passing a model's own tests with correct software.

| Category | Points | What to evaluate |
|---|---:|---|
| Functional correctness | 25 | CLI works, correct required/duplicate/allowed value checks, severity and compliance, correct report content |
| Software architecture | 15 | Typed dataclasses, clear module responsibilities, separation of parsing, validation and reporting |
| Error handling and robustness | 15 | Missing columns, nulls, bad types, malformed records, invalid configuration, no silent data loss, meaningful error exits |
| Testing quality and integrity | 15 | At least 20 meaningful pytest tests including integration and edge cases; assertions check actual behavior; no weakening or skipping |
| BIM applicability | 10 | Project-specific required attributes, category rules, useful source identity, meaningful severity and statistics |
| Maintainability | 10 | Clear naming, readable implementation, logging, documentation, minimal duplication |
| Extensibility | 5 | Validation API independent of file format, configurable rules, plausible future IFC/Revit/FastAPI adapters |
| Security and dependencies | 5 | Standard-library runtime, safe handling of untrusted data and output, clear packaging and no unexpected dependencies |

A reviewer must explain deductions, disclose uncertainty and use the same criteria for every model. The 100-point score is **not** a formula computed from the 23 checks. Test sample fixtures are synthetic, and each implementation has its own rules schema.

## Matched correctness check policy

The 23 check IDs and target outcomes are in `spec.py`. Both original adapters use logically equivalent cases adjusted to the model's actual category names and configuration. Specifically:

- A duplicate ID must mark **all** records sharing that ID (a strict reviewer interpretation).
- A wholly unrelated CSV schema and a non-object JSON record are expected to be rejected. Recording a warning but excluding the record does not pass this strict policy.
- Missing identifiers and categories must remain visible to the audit rather than silently disappear.
- A valid fire rating, including numeric-string notation if accepted by configured rules, must not make a row noncompliant.
- An Info-only issue must leave the element compliant.
- Null/blank empty-dataset report serialization is tested; the Glimmer adapter tests its computed result, while Qwen4 lacks a complete integrated report-building method and tests serialization of an explicitly constructed empty report. This is a partial-probe limitation.
- Custom category, level and material rules must be applied as written.

Some independent checks test component APIs because the submissions differ in their interfaces. CLI help alone does not prove end-to-end correctness. Report actual sample subprocess behavior separately where possible.

The test harness is a public reproducibility aid. It should never be visible to the agent during a benchmark build; avoid overfitting to it. New adapters must contain no corrected validation logic and must not redefine pass conditions. Reviewers may add exploratory checks but should distinguish them from the fixed suite.

## Fairness

Use multiple clean runs per model if possible. Match runtime, inference options, context, output cap, agent version, sampling, time budget and reasoning when testing *model quality*. When comparing practical configurations that differ, disclose all differences. State when a runtime setting or measurement was not verifiable. Do not omit incomplete runs. Document any manual intervention or changed prompt.
