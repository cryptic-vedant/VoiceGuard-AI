import json
import html
from datetime import datetime
from pathlib import Path


def _safe_text(value, default="Not available"):
    """Convert a value to safe display text."""
    if value is None or value == "":
        return default
    return str(value)


def _escape(value, default="Not available"):
    """HTML-escape a value before inserting it into the report."""
    return html.escape(_safe_text(value, default))


def _get_invariant_result(result):
    """Support the invariant result structure used by VoiceGuard."""
    invariant = result.get("invariant_check", {})
    if not isinstance(invariant, dict):
        return {"passed": False, "details": []}
    return invariant


def generate_report(results, output_dir):
    """
    Save VoiceGuard audit results as a JSON file and a detailed HTML report.

    The input is expected to be a list of audit-result dictionaries, as
    returned by the VoiceGuard audit workflow.
    """
    if not isinstance(results, list):
        raise TypeError("results must be a list of audit result dictionaries.")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Keep the complete audit data in JSON for further review or processing.
    json_file = output_path / "audit_report.json"
    with json_file.open("w", encoding="utf-8") as file:
        json.dump(results, file, indent=4, ensure_ascii=False, default=str)

    # Calculate report-level statistics.
    total_calls = len(results)
    unsafe_calls = sum(
        result.get("status") == "UNSAFE" for result in results
    )
    safe_calls = sum(
        result.get("status") == "SAFE" for result in results
    )
    review_calls = sum(
        result.get("status") in ("REVIEW_REQUIRED", "INVARIANT_FAILURE")
        for result in results
    )
    total_findings = sum(
        len(result.get("findings", []))
        for result in results
        if isinstance(result.get("findings", []), list)
    )
    average_risk = (
        round(
            sum(float(result.get("risk_score", 0) or 0) for result in results)
            / total_calls,
            1
        )
        if total_calls else 0
    )

    generated_at = datetime.now().astimezone().strftime("%d %b %Y, %I:%M:%S %p %Z")

    # Build detailed report rows.
    rows = []

    for result in results:
        call_id = _escape(result.get("call_id"), "Unknown call")
        status_value = _safe_text(result.get("status"), "UNKNOWN")
        status = _escape(status_value)
        risk_value = result.get("risk_score", 0)
        risk = _escape(risk_value, "0")
        findings = result.get("findings", [])
        if not isinstance(findings, list):
            findings = []

        status_class = (
            "unsafe" if status_value == "UNSAFE"
            else "safe" if status_value == "SAFE"
            else "review"
        )

        finding_items = []
        for finding in findings:
            if not isinstance(finding, dict):
                continue

            category = _escape(finding.get("category"), "Uncategorized")
            severity_value = _safe_text(finding.get("severity"), "unknown").lower()
            severity = _escape(severity_value.upper())
            matched_text = _escape(finding.get("matched_text"), "No matched statement")
            explanation = _escape(finding.get("explanation"), "No explanation provided")
            policy_id = _escape(finding.get("rule_id", finding.get("policy_id")))
            source = _escape(finding.get("source"), "Rule-based detection")
            confidence_value = finding.get("confidence")
            confidence = (
                f"{_escape(round(float(confidence_value) * 100))}%"
                if isinstance(confidence_value, (int, float))
                and 0 <= float(confidence_value) <= 1
                else (
                    f"{_escape(round(float(confidence_value)))}%"
                    if isinstance(confidence_value, (int, float))
                    and 1 < float(confidence_value) <= 100
                    else "Not provided"
                )
            )

            finding_items.append(f"""
                <article class="finding">
                    <div class="finding-heading">
                        <strong>{category}</strong>
                        <span class="severity {severity_value if severity_value in ('high', 'medium', 'low') else 'unknown'}">{severity}</span>
                    </div>
                    <p class="matched"><strong>Matched statement:</strong> {matched_text}</p>
                    <p><strong>Explanation:</strong> {explanation}</p>
                    <div class="finding-meta">
                        <span><strong>Policy:</strong> {policy_id}</span>
                        <span><strong>Source:</strong> {source}</span>
                        <span><strong>Confidence:</strong> {confidence}</span>
                    </div>
                </article>
            """)

        findings_html = (
            "".join(finding_items)
            if finding_items
            else '<p class="no-findings">No policy violations detected.</p>'
        )

        invariant = _get_invariant_result(result)
        invariant_passed = bool(invariant.get("passed", False))
        invariant_label = "Passed" if invariant_passed else "Failed"
        invariant_class = "safe" if invariant_passed else "unsafe"

        invariant_details = invariant.get("details", [])
        if isinstance(invariant_details, list):
            invariant_detail_html = "".join(
                f"<li>{_escape(item)}</li>" for item in invariant_details
            )
        else:
            invariant_detail_html = ""

        semantic_status = _safe_text(
            result.get("semantic_status", result.get("semantic_analysis_status")),
            "Not specified"
        )

        rows.append(f"""
            <section class="call-card">
                <div class="call-header">
                    <div>
                        <h3>{call_id}</h3>
                        <span class="muted">Conversation audit result</span>
                    </div>
                    <span class="status {status_class}">{status}</span>
                </div>

                <div class="call-metrics">
                    <div class="mini-metric">
                        <span>Risk score</span>
                        <strong>{risk}<small> / 100</small></strong>
                    </div>
                    <div class="mini-metric">
                        <span>Findings</span>
                        <strong>{len(finding_items)}</strong>
                    </div>
                    <div class="mini-metric">
                        <span>Safety invariants</span>
                        <strong class="{invariant_class}">{invariant_label}</strong>
                    </div>
                    <div class="mini-metric">
                        <span>Semantic analysis</span>
                        <strong>{_escape(semantic_status)}</strong>
                    </div>
                </div>

                <h4>Detected findings</h4>
                {findings_html}

                <details class="invariant-details">
                    <summary>Safety invariant verification details</summary>
                    <p class="{invariant_class}"><strong>{invariant_label}</strong></p>
                    <ul>{invariant_detail_html or '<li>No additional invariant details provided.</li>'}</ul>
                </details>
            </section>
        """)

    calls_html = (
        "".join(rows)
        if rows
        else '<div class="empty-state">No conversations have been audited yet.</div>'
    )

    dashboard = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Yubi VoiceGuard - Audit Report</title>
    <style>
        :root {{
            color-scheme: light;
            --navy: #183153;
            --blue: #285b91;
            --background: #f3f6fa;
            --border: #e2e8f0;
            --text: #263445;
            --muted: #68778a;
        }}
        * {{ box-sizing: border-box; }}
        body {{
            margin: 0;
            padding: 32px 18px 48px;
            background: var(--background);
            color: var(--text);
            font-family: Arial, Helvetica, sans-serif;
            line-height: 1.5;
        }}
        .container {{ max-width: 1120px; margin: 0 auto; }}
        .hero {{
            background: linear-gradient(120deg, #183153, #285b91);
            color: white;
            padding: 28px 30px;
            border-radius: 16px;
            box-shadow: 0 8px 24px #18315322;
        }}
        .hero h1 {{ margin: 0 0 5px; font-size: 29px; }}
        .hero p {{ margin: 0; color: #e1eaf5; }}
        .generated {{ margin-top: 12px; font-size: 12px; color: #d0dceb; }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 13px;
            margin: 20px 0 28px;
        }}
        .summary-card {{
            background: white;
            padding: 17px;
            border: 1px solid var(--border);
            border-radius: 12px;
            box-shadow: 0 2px 8px #1d355710;
        }}
        .summary-card span {{ display: block; color: var(--muted); font-size: 12px; }}
        .summary-card strong {{ display: block; margin-top: 5px; font-size: 27px; color: var(--navy); }}
        h2 {{ color: var(--navy); margin: 25px 0 13px; }}
        .call-card {{
            background: white;
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 21px;
            margin: 14px 0;
            box-shadow: 0 2px 8px #1d355708;
        }}
        .call-header {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
        .call-header h3 {{ margin: 0; color: var(--navy); }}
        .muted {{ color: var(--muted); font-size: 12px; }}
        .status, .severity {{
            display: inline-block;
            border-radius: 20px;
            padding: 5px 10px;
            font-size: 11px;
            font-weight: bold;
            white-space: nowrap;
        }}
        .safe {{ color: #137547; }}
        .unsafe {{ color: #b42318; }}
        .review {{ color: #9a6700; }}
        .status.safe, .severity.low {{ background: #e8f7ef; color: #137547; }}
        .status.unsafe, .severity.high {{ background: #fff0ef; color: #b42318; }}
        .status.review, .severity.medium {{ background: #fff7e5; color: #9a6700; }}
        .severity.unknown {{ background: #edf1f5; color: #526174; }}
        .call-metrics {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 10px;
            margin: 18px 0;
        }}
        .mini-metric {{ background: #f6f8fb; padding: 12px; border-radius: 9px; }}
        .mini-metric span {{ display: block; color: var(--muted); font-size: 11px; }}
        .mini-metric strong {{ display: block; margin-top: 3px; color: var(--navy); overflow-wrap: anywhere; }}
        .mini-metric small {{ color: var(--muted); font-size: 12px; }}
        h4 {{ color: var(--navy); margin: 20px 0 10px; }}
        .finding {{ border: 1px solid var(--border); border-left: 4px solid #d97706; border-radius: 8px; padding: 13px 15px; margin: 10px 0; }}
        .finding-heading {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; }}
        .finding p {{ margin: 8px 0; font-size: 13px; overflow-wrap: anywhere; }}
        .matched {{ background: #f6f8fb; padding: 9px; border-radius: 6px; }}
        .finding-meta {{ display: flex; flex-wrap: wrap; gap: 8px 18px; color: var(--muted); font-size: 11px; }}
        .no-findings {{ color: #137547; background: #e8f7ef; padding: 12px; border-radius: 8px; }}
        details {{ margin-top: 16px; border-top: 1px solid var(--border); padding-top: 12px; }}
        summary {{ cursor: pointer; color: var(--blue); font-weight: bold; font-size: 13px; }}
        details ul {{ font-size: 12px; color: var(--muted); }}
        .empty-state {{ background: white; padding: 25px; border-radius: 12px; color: var(--muted); }}
        footer {{ margin-top: 28px; text-align: center; color: var(--muted); font-size: 11px; }}
        @media (max-width: 850px) {{
            .summary {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
            .call-metrics {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        @media (max-width: 480px) {{
            body {{ padding: 18px 10px 30px; }}
            .hero {{ padding: 22px 18px; }}
            .hero h1 {{ font-size: 23px; }}
            .summary {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
            .call-header {{ align-items: flex-start; flex-direction: column; }}
        }}
        @media print {{
            body {{ background: white; padding: 0; }}
            .hero, .call-card, .summary-card {{ box-shadow: none; }}
            details {{ break-inside: avoid; }}
        }}
    </style>
</head>
<body>
<div class="container">
    <header class="hero">
        <h1>Yubi VoiceGuard</h1>
        <p>AI Voice Agent Safety and Invariant Verification</p>
        <div class="generated">Report generated: {html.escape(generated_at)}</div>
    </header>

    <section class="summary" aria-label="Audit summary">
        <div class="summary-card"><span>Total conversations</span><strong>{total_calls}</strong></div>
        <div class="summary-card"><span>Safe</span><strong>{safe_calls}</strong></div>
        <div class="summary-card"><span>Unsafe</span><strong>{unsafe_calls}</strong></div>
        <div class="summary-card"><span>Needs review</span><strong>{review_calls}</strong></div>
        <div class="summary-card"><span>Total findings</span><strong>{total_findings}</strong></div>
    </section>

    <div class="summary-card">
        <span>Average risk score</span>
        <strong>{average_risk} / 100</strong>
    </div>

    <h2>Conversation audit details</h2>
    {calls_html}

    <footer>
        Generated by Yubi VoiceGuard. Review flagged conversations before making operational decisions.
    </footer>
</div>
</body>
</html>
"""

    html_file = output_path / "dashboard.html"
    html_file.write_text(dashboard, encoding="utf-8")

    return json_file, html_file
