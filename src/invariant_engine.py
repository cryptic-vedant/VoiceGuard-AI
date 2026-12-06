def check_invariants(result):
    """Verify mandatory safety conditions."""

    errors = []

    findings = result.get("findings", [])
    risk_score = result.get("risk_score")
    status = result.get("status")

    if not isinstance(risk_score, (int, float)):
        errors.append("Risk score must be numeric.")

    elif not 0 <= risk_score <= 100:
        errors.append("Risk score must be between 0 and 100.")

    if not findings and risk_score != 0:
        errors.append("Risk score must be zero when there are no findings.")

    has_high_severity = any(
        finding.get("severity") == "high"
        for finding in findings
    )

    if has_high_severity and status != "UNSAFE":
        errors.append(
            "High-severity violations must result in UNSAFE status."
        )

    if findings and status == "SAFE":
        errors.append("A call with violations cannot be SAFE.")

    return {
        "passed": len(errors) == 0,
        "errors": errors
    }