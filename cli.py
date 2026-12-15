import argparse
import json
import sys
from pathlib import Path

from evaluator import format_scorecard, run_evaluation_suite


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run deterministic + rubric regression checks against AI prompts and agents."
    )
    parser.add_argument(
        "--suite",
        type=Path,
        default=Path(__file__).parent / "suite.json",
        help="Path to test suite JSON file (default: suite.json)",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.75,
        help="Minimum rubric score threshold between 0.0 and 1.0 (default: 0.75)",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to save full evaluation report as JSON",
    )
    args = parser.parse_args()

    report = run_evaluation_suite(suite_path=args.suite, pass_threshold=args.threshold)
    print(format_scorecard(report))

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print(f"\nSaved JSON report to: {args.json_out}")

    return 0 if report["summary"]["gate_status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())