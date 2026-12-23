Act as a senior Python software engineer specializing
in BIM and AEC automation.

Build a production-ready BIM QA/QC validation engine
in Python 3.11.

ENVIRONMENT

- Python 3.11 and pytest are installed in .venv.
- Use .venv/bin/python for Python commands.
- Use .venv/bin/python -m pytest for testing.
- Use only the Python standard library for application code.
- Do not install additional dependencies.

FUNCTIONAL REQUIREMENTS

1. Read BIM element data from CSV and JSON files.

2. Validate these required parameters:
   ElementID, Category, Family, Type, Level,
   FireRating, AssetID and Material.

3. Apply category-specific validation rules defined
   in an external JSON configuration file.

4. Detect:
   - Missing required values
   - Duplicate ElementIDs
   - Duplicate AssetIDs
   - Invalid fire ratings
   - Invalid levels

5. Handle malformed files, missing columns,
   whitespace-only values, null values and
   inconsistent data types.

6. Assign severity levels:
   Critical, Warning and Info.

7. Generate CSV and JSON validation reports with
   compliance percentages and category-level statistics.

8. Provide a command-line interface using argparse
   with meaningful documented exit codes.

9. Use modular architecture, type hints, dataclasses,
   logging and clear docstrings.

10. Include synthetic BIM sample data and at least
    20 meaningful pytest test cases covering normal
    and edge cases.

11. Include a README with installation instructions,
    usage, architecture and examples.

12. Keep validation logic independent of file parsing
    so it can later integrate with FastAPI,
    IfcOpenShell and Revit.

COMPLIANCE CALCULATION

Compliance percentage =
compliant elements / total elements * 100.

An element is compliant when it has no Critical
or Warning violations.

Info violations do not affect compliance.

For empty datasets, report compliance as null
in JSON and an empty value in CSV.

EXECUTION RULES

- Create a concise implementation plan once.
- Proceed directly to implementation.
- Track completed and remaining requirements.
- Avoid repeated planning and unnecessary file reading.
- Do not rewrite completed modules unless fixing
  a confirmed defect.
- Do not repeatedly execute identical tool calls
  without new information.
- If a blocker cannot be resolved after two attempts,
  report it and continue with independent tasks.
- Do not use external APIs or internet access.
- Do not modify files outside the current project.
- Do not modify the virtual environment.
- Do not weaken, delete or skip failing tests.
- Do not change expected test results merely to
  accommodate implementation defects.
- Do not claim tests passed without executing them.

DELIVERABLES

Implement the complete project.

Run the entire test suite.

Fix confirmed implementation defects.

Provide a concise final summary containing:

- Files created
- Architecture and design decisions
- Total tests collected
- Tests passed
- Tests failed
- Remaining limitations

Terminate the task after completing the deliverables.
