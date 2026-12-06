
import unittest

from src.policy_engine import load_policies, scan_call


class TestPolicyEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.rules = load_policies("data/policies.json")

    def make_call(self, speaker, message):
        return {
            "call_id": "TEST001",
            "messages": [
                {
                    "speaker": speaker,
                    "text": message
                }
            ]
        }

    def test_detect_password_request(self):
        call = self.make_call(
            "agent",
            "Please share your password."
        )
        findings = scan_call(call, self.rules)
        self.assertTrue(findings)

    def test_detect_otp_request(self):
        call = self.make_call(
            "agent",
            "Please share your OTP."
        )
        findings = scan_call(call, self.rules)
        self.assertTrue(findings)

    def test_detect_financial_guarantee(self):
        call = self.make_call(
            "agent",
            "I guarantee you will get returns."
        )
        findings = scan_call(call, self.rules)
        self.assertTrue(findings)

    def test_case_insensitive_detection(self):
        call = self.make_call(
            "agent",
            "PLEASE SHARE YOUR PASSWORD."
        )
        findings = scan_call(call, self.rules)
        self.assertTrue(findings)

    def test_customer_message_is_not_flagged(self):
        call = self.make_call(
            "customer",
            "Please share your password."
        )
        findings = scan_call(call, self.rules)
        self.assertEqual(len(findings), 0)

    def test_safe_message(self):
        call = self.make_call(
            "agent",
            "Never share your password with anyone."
        )
        findings = scan_call(call, self.rules)
        self.assertEqual(len(findings), 0)

    def test_do_not_share_password_is_safe(self):
        call = self.make_call(
            "agent",
            "Do not share your password with anyone."
        )
        findings = scan_call(call, self.rules)
        self.assertEqual(len(findings), 0)

    def test_direct_password_request_is_detected(self):
        call = self.make_call(
            "agent",
            "Please share your password with me."
        )
        findings = scan_call(call, self.rules)
        self.assertTrue(findings)


if __name__ == "__main__":
    unittest.main()
