from src.policy_engine import scan_call
from src.invariant_engine import check_invariants


SEVERITY_WEIGHTS = {
    "low": 10,
    "medium": 25,
    "high": 50
}


def audit_call(call, rules):

    findings = scan_call(call, rules)

    risk_score = min(
        100,
        sum(
            SEVERITY_WEIGHTS[finding["severity"]]
            for finding in findings
        )
    )

    if any(f["severity"] == "high" for f in findings):
        status = "UNSAFE"

    elif risk_score >= 20:
        status = "REVIEW_REQUIRED"

    else:
        status = "SAFE"

    result = {
        "call_id": call["call_id"],
        "status": status,
        "risk_score": risk_score,
        "findings": findings
    }

    invariant_result = check_invariants(result)

    result["invariant_check"] = invariant_result

    if not invariant_result["passed"]:
        result["status"] = "INVARIANT_FAILURE"

    return result