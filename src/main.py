import argparse
import json
from pathlib import Path

from src.validator import validate_data
from src.policy_engine import load_policies
from src.auditor import audit_call
from src.reporter import generate_report


def main():

    parser = argparse.ArgumentParser(
        description="VoiceGuard AI - Voice Agent Safety Auditor"
    )

    parser.add_argument(
        "--input",
        default="data/sample_calls.json",
        help="Path to the call transcript JSON file"
    )

    parser.add_argument(
        "--policies",
        default="data/policies.json",
        help="Path to the safety policies JSON file"
    )

    parser.add_argument(
        "--output",
        default="reports",
        help="Directory where reports will be saved"
    )

    args = parser.parse_args()

    try:
        # Load input data
        with open(args.input, "r", encoding="utf-8") as file:
            data = json.load(file)

        # Validate input
        is_valid, message = validate_data(data)

        if not is_valid:
            print("Input validation failed:", message)
            return 1

        print(message)

        # Load policies
        rules = load_policies(args.policies)

        # Audit every call
        results = []

        for call in data["calls"]:
            result = audit_call(call, rules)
            results.append(result)

        # Generate reports
        json_file, html_file = generate_report(
            results,
            args.output
        )

        # Display summary
        print("\n========== VOICEGUARD AI ==========")
        print(f"Total calls audited: {len(results)}")

        for result in results:
            print(
                f"{result['call_id']} | "
                f"{result['status']} | "
                f"Risk: {result['risk_score']}"
            )

        print("\nAudit completed successfully.")
        print(f"JSON report: {json_file}")
        print(f"HTML dashboard: {html_file}")

        return 0

    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())