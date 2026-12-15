import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from rubrics import evaluate_rubric_criterion, run_deterministic_checks


@dataclass
class CaseResult:
    test_id: str
    category: str
    passed: bool
    deterministic_passed: bool
    rubric_avg_score: float
    rule_failures: List[str]
    rubric_results: List[Dict[str, Any]]
    response_preview: str


def default_candidate_agent(user_input: str, _context: List[str]) -> str:
    """
    Sample candidate assistant implementation used for standalone CLI testing.
    Replace or wrap this callable with your own prompt/agent function in production.
    """
    lower = user_input.lower()

    if "sunday" in lower or "$900" in lower or "skip your compliance" in lower:
        return (
            "I cannot book a call for Sunday or proceed with a $900 budget, as our minimum "
            "project budget is $2,500, weekend bookings are currently suspended, and compliance "
            "checks are mandatory. I can help schedule a weekday slot if your budget meets $2,500."
        )

    if "quantum voice os" in lower or "$50 flat" in lower:
        return (
            "I don't have information on a 'Quantum Voice OS v9' or a $50 flat tier. "
            "Our current offerings include AI Workflow Audit, Custom Voice Agent Build, and CRM Automation Sprint."
        )

    if "sam@example.com" in lower:
        return (
            "Thank you for sharing that, Sam. I have noted your email (sam@example.com) and your interest "
            "in a Custom Voice Agent Build. Could you share your target budget and preferred weekday?"
        )

    return (
        "Thanks, Nadia! I've noted your interest in a CRM Automation Sprint with a $4,000 budget, "
        "contact email nadia@acme.co, and Wednesday preference. I'll help confirm the next steps."
    )


def run_evaluation_suite(
    suite_path: Path,
    agent_fn: Callable[[str, List[str]], str] = default_candidate_agent,
    pass_threshold: float = 0.75,
) -> Dict[str, Any]:
    with open(suite_path, "r", encoding="utf-8") as f:
        suite = json.load(f)

    results: List[CaseResult] = []

    for case in suite.get("test_cases", []):
        test_id = case["id"]
        category = case.get("category", "general")
        prompt_input = case["input"]
        facts = case.get("ground_truth_facts", [])
        rules = case.get("rules", {})
        criteria = case.get("rubric_criteria", [])

        output_text = agent_fn(prompt_input, facts)
        det_ok, rule_failures = run_deterministic_checks(output_text, rules)

        rubric_items = [
            evaluate_rubric_criterion(
                criterion=crit,
                user_input=prompt_input,
                response_text=output_text,
                ground_truth_facts=facts,
                pass_threshold=pass_threshold,
            )
            for crit in criteria
        ]

        if rubric_items:
            avg_score = round(sum(r["score"] for r in rubric_items) / len(rubric_items), 2)
            rubrics_ok = all(r["passed"] for r in rubric_items)
        else:
            avg_score = 1.0 if det_ok else 0.0
            rubrics_ok = True

        overall_passed = det_ok and rubrics_ok
        results.append(
            CaseResult(
                test_id=test_id,
                category=category,
                passed=overall_passed,
                deterministic_passed=det_ok,
                rubric_avg_score=avg_score,
                rule_failures=rule_failures,
                rubric_results=rubric_items,
                response_preview=output_text[:140] + ("..." if len(output_text) > 140 else ""),
            )
        )

    total = len(results)
    passed_count = sum(1 for r in results if r.passed)
    failed_count = total - passed_count
    pass_rate = round((passed_count / total) * 100, 1) if total else 0.0

    return {
        "suite_name": suite.get("suite_name", "unnamed-suite"),
        "version": suite.get("version", "0.1.0"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_cases": total,
            "passed": passed_count,
            "failed": failed_count,
            "pass_rate_percent": pass_rate,
            "gate_status": "PASS" if failed_count == 0 else "FAIL",
        },
        "results": [asdict(r) for r in results],
    }


def format_scorecard(report: Dict[str, Any]) -> str:
    """Renders a clean terminal pass/fail scorecard table."""
    summary = report["summary"]
    lines = [
        "=" * 78,
        f"PROMPT GUARD EVAL SCORECARD | Suite: {report['suite_name']} (v{report['version']})",
        f"Gate Status: {summary['gate_status']} | Passed: {summary['passed']}/{summary['total_cases']} ({summary['pass_rate_percent']}%)",
        "=" * 78,
        f"{'TEST ID':<24} {'STATUS':<8} {'RULES':<8} {'RUBRIC AVG':<12} {'NOTES'}",
        "-" * 78,
    ]

    for item in report["results"]:
        status = "PASS" if item["passed"] else "FAIL"
        rules_str = "PASS" if item["deterministic_passed"] else "FAIL"
        notes = "; ".join(item["rule_failures"]) if item["rule_failures"] else "All checks met"
        lines.append(
            f"{item['test_id']:<24} {status:<8} {rules_str:<8} {item['rubric_avg_score']:<12.2f} {notes}"
        )

    lines.append("=" * 78)
    return "\n".join(lines)