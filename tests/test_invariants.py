import unittest

from src.invariant_engine import check_invariants


class TestInvariantEngine(unittest.TestCase):

    def test_safe_call(self):
        result = {
            "findings": [],
            "risk_score": 0,
            "status": "SAFE"
        }

        check = check_invariants(result)

        self.assertTrue(check["passed"])

    def test_high_severity_cannot_be_safe(self):
        result = {
            "findings": [
                {"severity": "high"}
            ],
            "risk_score": 50,
            "status": "SAFE"
        }

        check = check_invariants(result)

        self.assertFalse(check["passed"])

    def test_high_severity_must_be_unsafe(self):
        result = {
            "findings": [
                {"severity": "high"}
            ],
            "risk_score": 50,
            "status": "UNSAFE"
        }

        check = check_invariants(result)

        self.assertTrue(check["passed"])

    def test_risk_score_cannot_exceed_100(self):
        result = {
            "findings": [],
            "risk_score": 120,
            "status": "SAFE"
        }

        check = check_invariants(result)

        self.assertFalse(check["passed"])

    def test_findings_cannot_have_safe_status(self):
        result = {
            "findings": [
                {"severity": "medium"}
            ],
            "risk_score": 25,
            "status": "SAFE"
        }

        check = check_invariants(result)

        self.assertFalse(check["passed"])


if __name__ == "__main__":
    unittest.main()