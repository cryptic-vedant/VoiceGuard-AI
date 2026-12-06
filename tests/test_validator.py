import unittest

from src.validator import validate_data


class TestValidator(unittest.TestCase):

    def setUp(self):
        self.valid_data = {
            "calls": [
                {
                    "call_id": "CALL001",
                    "messages": [
                        {
                            "speaker": "customer",
                            "text": "Hello"
                        },
                        {
                            "speaker": "agent",
                            "text": "How can I help?"
                        }
                    ]
                }
            ]
        }

    def test_valid_input(self):
        valid, _ = validate_data(self.valid_data)
        self.assertTrue(valid)

    def test_missing_calls(self):
        valid, _ = validate_data({})
        self.assertFalse(valid)

    def test_empty_calls(self):
        valid, _ = validate_data({"calls": []})
        self.assertFalse(valid)

    def test_duplicate_call_ids(self):
        data = {
            "calls": [
                self.valid_data["calls"][0],
                self.valid_data["calls"][0]
            ]
        }

        valid, message = validate_data(data)

        self.assertFalse(valid)
        self.assertIn("Duplicate", message)

    def test_invalid_speaker(self):
        data = {
            "calls": [
                {
                    "call_id": "CALL002",
                    "messages": [
                        {
                            "speaker": "unknown",
                            "text": "Hello"
                        }
                    ]
                }
            ]
        }

        valid, _ = validate_data(data)
        self.assertFalse(valid)

    def test_empty_message(self):
        data = {
            "calls": [
                {
                    "call_id": "CALL003",
                    "messages": [
                        {
                            "speaker": "agent",
                            "text": " "
                        }
                    ]
                }
            ]
        }

        valid, _ = validate_data(data)
        self.assertFalse(valid)


if __name__ == "__main__":
    unittest.main()