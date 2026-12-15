# Prompt Guard Eval (`prompt-guard-eval`)

A lightweight CLI regression evaluation harness for LLM prompts and conversational AI agents. Combines deterministic rule assertions with rubric scoring (hallucination checks, tone evaluation, required fields, and refusal accuracy) to output a pass/fail scorecard and exit code suitable for local testing or CI pipelines.

## Features
* **Deterministic Guardrail Checks:** Verifies required substrings, forbidden/hallucinated claims, and expected refusal behavior on every run.
* **Rubric & Judge Scoring:** Evaluates outputs across `hallucination_check`, `tone`, and `refusal_accuracy` with configurable pass thresholds.
* **Pass/Fail Scorecard & JSON Export:** Prints a readable terminal scorecard and optionally writes a full JSON report (`--json-out`) with non-zero exit codes on regression failures.

## Quickstart

```bash
# Run the sample regression suite and print the pass/fail scorecard
python cli.py

# Save a detailed JSON evaluation report
python cli.py --json-out scorecard_report.json