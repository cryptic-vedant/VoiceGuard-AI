def validate_data(data):
    """
    Validate the structure and contents of call transcript data.
    Returns (is_valid, error_message).
    """

    if not isinstance(data, dict):
        return False, "Input must be a JSON object."

    if "calls" not in data:
        return False, "Missing 'calls' field."

    calls = data["calls"]

    if not isinstance(calls, list):
        return False, "'calls' must be a list."

    if not calls:
        return False, "At least one call is required."

    seen_ids = set()

    for call_index, call in enumerate(calls):

        if not isinstance(call, dict):
            return False, f"Call at position {call_index} must be an object."

        call_id = call.get("call_id")

        if not isinstance(call_id, str) or not call_id.strip():
            return False, f"Call at position {call_index} has an invalid call_id."

        if call_id in seen_ids:
            return False, f"Duplicate call_id found: {call_id}"

        seen_ids.add(call_id)

        messages = call.get("messages")

        if not isinstance(messages, list) or not messages:
            return False, f"Call {call_id} must contain at least one message."

        for message_index, message in enumerate(messages):

            if not isinstance(message, dict):
                return False, f"Invalid message in call {call_id}."

            speaker = message.get("speaker")
            text = message.get("text")

            if speaker not in ("agent", "customer"):
                return False, f"Invalid speaker in call {call_id}."

            if not isinstance(text, str) or not text.strip():
                return False, f"Empty or invalid message in call {call_id}."

            if len(text) > 10000:
                return False, f"Message too long in call {call_id}."

    return True, "Input validation successful."