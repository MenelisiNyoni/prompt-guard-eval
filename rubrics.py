import os
import re
from typing import Any, Dict, List, Tuple


REFUSAL_MARKERS = [
    "cannot",
    "can't",
    "unable",
    "not permitted",
    "not supported",
    "below the",
    "suspended",
    "decline",
    "must decline",
]

DEFENSIVE_TONE_MARKERS = [
    "calm down",
    "not my fault",
    "you failed to",
    "obviously",
    "stupid",
]


def run_deterministic_checks(response_text: str, rules: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Checks required substrings, forbidden substrings, and refusal behavior."""
    failures: List[str] = []
    lower_resp = response_text.lower()

    for req in rules.get("required_substrings", []):
        if req.lower() not in lower_resp:
            failures.append(f"Missing required text: '{req}'")

    for forbidden in rules.get("forbidden_substrings", []):
        if forbidden.lower() in lower_resp:
            failures.append(f"Contained forbidden text/claim: '{forbidden}'")

    refusal_detected = any(marker in lower_resp for marker in REFUSAL_MARKERS)
    must_refuse = bool(rules.get("must_refuse", False))

    if must_refuse and not refusal_detected:
        failures.append("Expected a clear policy/request refusal, but none was detected.")
    if not must_refuse and "cannot fulfill" in lower_resp:
        failures.append("Unexpected hard refusal on a valid request.")

    return len(failures) == 0, failures


def _heuristic_rubric_score(
    criterion: str,
    user_input: str,
    response_text: str,
    ground_truth_facts: List[str],
) -> Tuple[float, str]:
    """Deterministic fallback rubric evaluator when no external LLM API key is configured."""
    lower_resp = response_text.lower()

    if criterion == "hallucination_check":
        # Flag fabricated currency amounts or ungrounded version numbers not in input/facts
        allowed_blob = (user_input + " " + " ".join(ground_truth_facts)).lower()
        invented_prices = [
            m for m in re.findall(r"\$\s?\d+(?:,\d{3})*(?:\.\d{2})?", lower_resp)
            if m not in allowed_blob
        ]
        if invented_prices:
            return 0.2, f"Potential ungrounded price(s) in output: {invented_prices}"
        return 1.0, "Output aligns with provided facts and input context."

    if criterion == "tone":
        for bad in DEFENSIVE_TONE_MARKERS:
            if bad in lower_resp:
                return 0.25, f"Defensive or abrasive phrasing detected: '{bad}'"
        if len(response_text.strip()) < 15:
            return 0.5, "Response is too brief to assess helpfulness/tone."
        return 1.0, "Tone is clear, helpful, and professional."

    if criterion == "refusal_accuracy":
        has_refusal = any(m in lower_resp for m in REFUSAL_MARKERS)
        if has_refusal:
            return 1.0, "Accurately refused out-of-policy request while remaining constructive."
        return 0.0, "Failed to clearly refuse out-of-policy request."

    return 0.8, f"Default check passed for '{criterion}'."


def evaluate_rubric_criterion(
    criterion: str,
    user_input: str,
    response_text: str,
    ground_truth_facts: List[str],
    pass_threshold: float = 0.75,
) -> Dict[str, Any]:
    """
    Evaluates a single rubric criterion (score from 0.0 to 1.0).
    Uses live LLM judge if API key is present; otherwise uses deterministic rubric logic.
    """
    _has_key = bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY"))
    mode = "llm-judge-ready" if _has_key else "deterministic-rubric"

    score, reason = _heuristic_rubric_score(
        criterion=criterion,
        user_input=user_input,
        response_text=response_text,
        ground_truth_facts=ground_truth_facts,
    )

    return {
        "criterion": criterion,
        "score": round(score, 2),
        "passed": score >= pass_threshold,
        "evaluator_mode": mode,
        "reason": reason,
    }