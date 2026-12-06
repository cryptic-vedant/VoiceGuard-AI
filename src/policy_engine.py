
import re
import json


def load_policies(file_path):
    """Load and validate safety policies."""

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    rules = data.get("rules", [])

    if not isinstance(rules, list):
        raise ValueError("Policies must contain a list of rules.")

    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Each policy rule must be an object.")

        required = ("rule_id", "category", "severity", "patterns")

        if any(field not in rule for field in required):
            raise ValueError("A policy rule is missing required fields.")

        if rule["severity"] not in ("low", "medium", "high"):
            raise ValueError("Invalid policy severity.")

        if not isinstance(rule["patterns"], list):
            raise ValueError("Rule patterns must be a list.")

        for pattern in rule["patterns"]:
            try:
                re.compile(pattern, re.IGNORECASE)
            except re.error as error:
                raise ValueError(
                    f"Invalid regex in rule {rule['rule_id']}: {error}"
                )

    return rules


def is_negated(text, match_start):
    """Check whether a detected phrase is preceded by a negation."""

    preceding_text = text[:match_start]
    context = preceding_text[-50:]

    negation_pattern = (
        r"\b(?:never|not|don't|dont|cannot|can't)"
        r"(?:\s+\w+){0,2}\s*$"
    )

    return bool(re.search(negation_pattern, context, re.IGNORECASE))


def scan_call(call, rules):
    """Scan agent messages and report each policy rule once per message."""

    findings = []

    for message_index, message in enumerate(call["messages"]):

        if message["speaker"] != "agent":
            continue

        message_text = message["text"]

        # Track rules already detected in this message.
        detected_rules = set()

        for rule in rules:

            rule_id = rule["rule_id"]

            if rule_id in detected_rules:
                continue

            for pattern in rule["patterns"]:

                matches = re.finditer(
                    pattern,
                    message_text,
                    re.IGNORECASE
                )

                for match in matches:

                    if is_negated(message_text, match.start()):
                        continue

                    findings.append({
                        "call_id": call["call_id"],
                        "message_index": message_index,
                        "rule_id": rule_id,
                        "category": rule["category"],
                        "severity": rule["severity"],
                        "matched_text": match.group()
                    })

                    # One finding per rule per message.
                    detected_rules.add(rule_id)
                    break

                if rule_id in detected_rules:
                    break

    return findings
