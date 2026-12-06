
import streamlit as st
import json
import csv
import io
import re
import os
import base64
import urllib.request
import urllib.error
from pathlib import Path

from src.validator import validate_data
from src.policy_engine import load_policies
from src.auditor import audit_call
from src.invariant_engine import check_invariants
from src.reporter import generate_report
from src.semantic_engine import analyze_call_semantically


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

POLICY_FILE = BASE_DIR / "data" / "policies.json"
REPORT_DIR = BASE_DIR / "reports"

SEVERITY_WEIGHTS = {
    "low": 10,
    "medium": 25,
    "high": 50
}

# Keep this model name aligned with src/semantic_engine.py.
GEMINI_MODEL = "gemini-3.8-flash"
MAX_AUDIO_SIZE = 20 * 1024 * 1024  # 20 MB inline audio limit

st.set_page_config(
    page_title="Yubi VoiceGuard",
    page_icon="🛡️",
    layout="wide"
)


# ============================================================
# SESSION STATE
# ============================================================

if "audit_history" not in st.session_state:
    st.session_state.audit_history = []

if "latest_results" not in st.session_state:
    st.session_state.latest_results = []

if "latest_semantic_errors" not in st.session_state:
    st.session_state.latest_semantic_errors = []


# ============================================================
# STYLING
# ============================================================

st.markdown("""
<style>
    .block-container {
        padding-top: 2rem;
    }

    .main-title {
        font-size: 34px;
        font-weight: 700;
        color: #3157a4;
    }

    .subtitle {
        color: #94a3b8;
        font-size: 16px;
    }

    div[data-testid="stMetric"] {
        background-color: rgba(128,128,128,0.08);
        padding: 15px;
        border-radius: 10px;
    }
</style>
""", unsafe_allow_html=True)


# ============================================================
# TRANSCRIPT PROCESSING
# ============================================================

def parse_text_transcript(content):

    messages = []

    for line in content.splitlines():

        line = line.strip()

        if not line:
            continue

        match = re.match(
            r"^(agent|customer)\s*:\s*(.+)$",
            line,
            re.IGNORECASE
        )

        if not match:
            raise ValueError(
                "Each TXT line must start with Agent: or Customer:. "
                f"Invalid line: {line}"
            )

        messages.append({
            "speaker": match.group(1).lower(),
            "text": match.group(2).strip()
        })

    return {
        "calls": [{
            "call_id": "UPLOADED_CALL_001",
            "messages": messages
        }]
    }


def parse_csv_transcript(content):

    reader = csv.DictReader(io.StringIO(content))

    if not reader.fieldnames:
        raise ValueError("CSV file has no header.")

    columns = {
        name.strip().lower(): name
        for name in reader.fieldnames
        if name
    }

    if "speaker" not in columns or "text" not in columns:
        raise ValueError(
            "CSV must contain columns named speaker and text."
        )

    grouped_calls = {}

    for row in reader:

        speaker = row.get(columns["speaker"], "").strip().lower()
        message_text = row.get(columns["text"], "").strip()

        if "call_id" in columns:
            call_id = row.get(columns["call_id"], "").strip()
        else:
            call_id = "UPLOADED_CALL_001"

        if not call_id:
            call_id = "UPLOADED_CALL_001"

        grouped_calls.setdefault(call_id, [])

        grouped_calls[call_id].append({
            "speaker": speaker,
            "text": message_text
        })

    return {
        "calls": [
            {
                "call_id": call_id,
                "messages": messages
            }
            for call_id, messages in grouped_calls.items()
        ]
    }


def parse_uploaded_file(uploaded_file):

    content = uploaded_file.getvalue().decode("utf-8-sig")
    filename = uploaded_file.name.lower()

    if filename.endswith(".json"):

        data = json.loads(content)

    elif filename.endswith(".txt"):

        data = parse_text_transcript(content)

    elif filename.endswith(".csv"):

        data = parse_csv_transcript(content)

    else:

        raise ValueError("Unsupported file format.")

    return data


# ============================================================
# AUDIO TRANSCRIPTION
# ============================================================

def transcribe_audio(audio_bytes, mime_type):
    """
    Transcribe an audio recording using the configured Gemini model.

    The returned transcript uses Agent:/Customer: labels so it can
    be reviewed and passed into the existing transcript audit pipeline.
    """

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY was not found. Set it in the terminal "
            "before starting VoiceGuard."
        )

    if not audio_bytes:
        raise ValueError("The selected audio file is empty.")

    if len(audio_bytes) > MAX_AUDIO_SIZE:
        raise ValueError(
            "Audio file is larger than 20 MB. Please use a shorter "
            "recording or compress the audio."
        )

    supported_types = {
        "audio/wav",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp3",
        "audio/mp4",
        "audio/aac",
        "audio/ogg",
        "audio/flac",
        "audio/webm"
    }

    if mime_type not in supported_types:
        raise ValueError(
            f"Unsupported audio type: {mime_type}. "
            "Please upload WAV, MP3, M4A, OGG, FLAC or WEBM audio."
        )

    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent"
    )

    prompt = """
Transcribe the supplied customer-service conversation accurately.

Requirements:
1. Transcribe the spoken words as faithfully as possible.
2. Do not summarize, rewrite, or omit suspicious or unsafe statements.
3. Format each turn on a separate line.
4. Use exactly these speaker labels:
   Agent: spoken words
   Customer: spoken words
5. Identify the agent and customer from the conversational context.
6. If the speaker role is genuinely unclear, use Speaker 1: or Speaker 2:
   rather than inventing a role.
7. Do not add timestamps, commentary, explanations, markdown fences,
   or any text before or after the transcript.
8. Preserve important numbers and phrases such as OTP, PIN, CVV,
   passwords, investment returns, and guarantees.
"""

    request_body = {
        "contents": [
            {
                "parts": [
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": base64.b64encode(audio_bytes).decode("ascii")
                        }
                    },
                    {"text": prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 4096
        }
    }

    request = urllib.request.Request(
        endpoint,
        data=json.dumps(request_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            response_data = json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Gemini transcription request failed (HTTP {error.code}): "
            f"{error_body[:1200]}"
        ) from error

    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise RuntimeError(
            f"Could not reach Gemini for audio transcription: {error}"
        ) from error

    candidates = response_data.get("candidates", [])

    if not candidates:
        raise RuntimeError(
            "Gemini returned no transcription. Try a clearer or shorter recording."
        )

    parts = candidates[0].get("content", {}).get("parts", [])
    transcript = "\n".join(
        part.get("text", "").strip()
        for part in parts
        if part.get("text")
    ).strip()

    if not transcript:
        raise RuntimeError("Gemini returned an empty transcript.")

    return transcript


# ============================================================
# AUDIT ENGINE
# ============================================================

def run_audit(data):

    # 1. Validate transcript structure

    is_valid, message = validate_data(data)

    if not is_valid:
        raise ValueError(message)

    # 2. Load existing policies

    rules = load_policies(str(POLICY_FILE))

    results = []
    semantic_errors = []

    # 3. Process every conversation

    for call in data["calls"]:

        # Existing rule-based detection

        result = audit_call(call, rules)

        # Gemini semantic detection

        try:

            semantic_findings = analyze_call_semantically(call)

        except Exception as error:

            semantic_findings = []

            semantic_errors.append({
                "call_id": call["call_id"],
                "error": str(error)
            })

        # 4. Merge rule-based and semantic findings

        existing_keys = {
            (
                finding["message_index"],
                finding["category"]
            )
            for finding in result["findings"]
        }

        for finding in semantic_findings:

            key = (
                finding["message_index"],
                finding["category"]
            )

            if key not in existing_keys:

                result["findings"].append(finding)
                existing_keys.add(key)

        # 5. Recalculate risk score

        risk_score = min(
            100,
            sum(
                SEVERITY_WEIGHTS.get(
                    finding["severity"], 0
                )
                for finding in result["findings"]
            )
        )

        result["risk_score"] = risk_score

        # 6. Determine status

        if any(
            finding["severity"] == "high"
            for finding in result["findings"]
        ):

            result["status"] = "UNSAFE"

        elif risk_score >= 20:

            result["status"] = "REVIEW_REQUIRED"

        else:

            result["status"] = "SAFE"

        # If semantic analysis failed, do not claim that
        # a conversation is safe based on incomplete analysis.

        semantic_failed = any(
            error["call_id"] == call["call_id"]
            for error in semantic_errors
        )

        result["semantic_analysis"] = (
            "UNAVAILABLE" if semantic_failed else "COMPLETED"
        )

        if semantic_failed and result["status"] == "SAFE":
            result["status"] = "REVIEW_REQUIRED"

        # 7. Verify invariants after merging findings

        result["invariant_check"] = check_invariants(result)

        if not result["invariant_check"]["passed"]:
            result["status"] = "INVARIANT_FAILURE"

        results.append(result)

    return results, semantic_errors


# ============================================================
# DISPLAY AUDIT RESULTS
# ============================================================

def display_results(results):

    st.subheader("Analysis Results")

    total = len(results)

    safe = sum(
        result["status"] == "SAFE"
        for result in results
    )

    unsafe = sum(
        result["status"] == "UNSAFE"
        for result in results
    )

    review = sum(
        result["status"] in (
            "REVIEW_REQUIRED",
            "INVARIANT_FAILURE"
        )
        for result in results
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Calls", total)
    col2.metric("Safe", safe)
    col3.metric("Unsafe", unsafe)
    col4.metric("Needs Review", review)

    st.divider()

    for result in results:

        status = result["status"]

        if status == "UNSAFE":
            icon = "🔴"

        elif status == "SAFE":
            icon = "🟢"

        else:
            icon = "🟡"

        with st.expander(
            f"{icon} {result['call_id']} — {status}",
            expanded=True
        ):

            col1, col2 = st.columns(2)

            with col1:
                st.metric(
                    "Risk Score",
                    f"{result['risk_score']} / 100"
                )

                st.progress(
                    result["risk_score"] / 100
                )

            with col2:
                st.metric(
                    "Safety Invariants",
                    "Passed" if result["invariant_check"]["passed"]
                    else "Failed"
                )

                st.caption(
                    "Semantic analysis: "
                    + result.get(
                        "semantic_analysis",
                        "Not available"
                    )
                )

            st.write("### Detected Violations")

            if result["findings"]:

                for finding in result["findings"]:

                    st.warning(
                        f"**{finding['category']}** "
                        f"— {finding['severity'].upper()}"
                    )

                    st.write(
                        f"**Matched statement:** "
                        f"{finding['matched_text']}"
                    )

                    st.caption(
                        f"Policy ID: {finding['rule_id']} | "
                        f"Message index: {finding['message_index']}"
                    )

                    if finding.get("source") == "Gemini Semantic AI":

                        st.write(
                            "**AI Explanation:** "
                            + finding.get(
                                "explanation",
                                "No explanation provided."
                            )
                        )

                        confidence = finding.get("confidence")

                        if confidence is not None:
                            st.write(
                                f"**Model-reported confidence:** "
                                f"{confidence * 100:.1f}%"
                            )

                    st.divider()

            else:

                st.success("No policy violations detected.")

            if not result["invariant_check"]["passed"]:

                st.error("Invariant verification failed.")

                for error in result["invariant_check"]["errors"]:
                    st.write(f"- {error}")

    # Display semantic API errors separately

    errors = st.session_state.latest_semantic_errors

    if errors:

        st.warning(
            "Semantic AI was unavailable for one or more calls. "
            "Those calls require manual review."
        )

        with st.expander("Semantic analysis errors"):

            for error in errors:
                st.write(f"**{error['call_id']}**")
                st.code(error["error"])


# ============================================================
# SIDEBAR NAVIGATION
# ============================================================

with st.sidebar:

    st.title("🛡️ VoiceGuard")

    st.caption("AI Voice Agent Safety Monitor")

    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Transcript Analysis",
            "Voice Analysis",
            "Reports"
        ]
    )

    st.divider()

    st.caption("Yubi Engineering Campus Challenge")

    st.caption(
        "AI Voice Agent Safety & Invariant Verification"
    )


# ============================================================
# DASHBOARD
# ============================================================

if page == "Dashboard":

    st.markdown(
        '<div class="main-title">VoiceGuard Dashboard</div>',
        unsafe_allow_html=True
    )
    st.markdown(
        '<div class="subtitle">'
        'Monitor voice conversations, review safety risks and track detected violations.'
        '</div>',
        unsafe_allow_html=True
    )

    # Flatten previous audit batches into one list.
    history = st.session_state.audit_history
    all_results = [result for batch in history for result in batch]

    total_calls = len(all_results)
    safe_calls = sum(result.get("status") == "SAFE" for result in all_results)
    unsafe_calls = sum(result.get("status") == "UNSAFE" for result in all_results)
    review_calls = sum(
        result.get("status") in ("REVIEW_REQUIRED", "INVARIANT_FAILURE")
        for result in all_results
    )
    total_findings = sum(len(result.get("findings", [])) for result in all_results)
    average_risk = (
        round(sum(result.get("risk_score", 0) for result in all_results) / total_calls)
        if total_calls else 0
    )

    metric1, metric2, metric3, metric4 = st.columns(4)
    metric1.metric("Total Conversations", total_calls)
    metric2.metric("Unsafe Conversations", unsafe_calls)
    metric3.metric("Needs Review", review_calls)
    metric4.metric("Detected Violations", total_findings)

    st.divider()

    if not all_results:
        st.subheader("Welcome to Yubi VoiceGuard")
        st.write(
            "VoiceGuard combines rule-based policy detection and contextual AI "
            "analysis to identify potentially unsafe voice-agent communication."
        )
        st.info(
            "No conversations have been analysed in this session yet. Open "
            "Transcript Analysis to upload a TXT, JSON or CSV transcript, or "
            "use Voice Analysis to record or upload audio."
        )
    else:
        left, right = st.columns(2)

        with left:
            st.subheader("Conversation Status")
            st.caption("Summary of all conversations analysed in this session.")
            for label, count in (
                ("Safe", safe_calls),
                ("Unsafe", unsafe_calls),
                ("Needs Review", review_calls)
            ):
                st.write(f"**{label}:** {count}")
                st.progress(count / total_calls if total_calls else 0)

        with right:
            st.subheader("Risk Overview")
            st.metric("Average Risk Score", f"{average_risk} / 100")
            st.progress(average_risk / 100)
            st.caption(
                "Average risk score across conversations analysed during "
                "this app session."
            )
            if unsafe_calls:
                st.error(
                    f"{unsafe_calls} conversation(s) were marked UNSAFE. "
                    "Review their detected violations."
                )
            elif review_calls:
                st.warning(f"{review_calls} conversation(s) require manual review.")
            else:
                st.success("No unsafe conversations or pending reviews recorded.")

        st.divider()
        st.subheader("Recent Analysis")
        for result in list(reversed(all_results))[:5]:
            status = result.get("status", "UNKNOWN")
            status_icon = (
                "🔴" if status == "UNSAFE"
                else "🟢" if status == "SAFE"
                else "🟡"
            )
            label = (
                f"{status_icon} {result.get('call_id', 'Unknown call')} — "
                f"{status} — Risk {result.get('risk_score', 0)}/100"
            )
            with st.expander(label):
                info1, info2 = st.columns(2)
                info1.metric("Detected Violations", len(result.get("findings", [])))
                invariant = result.get("invariant_check", {})
                info2.metric(
                    "Safety Invariants",
                    "Passed" if invariant.get("passed", False) else "Failed"
                )
                if result.get("findings"):
                    for finding in result["findings"]:
                        st.write(
                            f"- **{finding.get('category', 'Unknown')}** "
                            f"({finding.get('severity', 'unknown').upper()}): "
                            f"{finding.get('matched_text', '')}"
                        )
                else:
                    st.success("No policy violations detected.")

    st.divider()
    st.subheader("Detection Capabilities")
    capability1, capability2, capability3 = st.columns(3)

    with capability1:
        st.markdown("### 🔐")
        st.write("**Credential Protection**")
        st.caption("Detect requests for passwords, OTPs, PINs and CVV details.")

    with capability2:
        st.markdown("### ⚠️")
        st.write("**Financial Safety**")
        st.caption("Identify potentially misleading financial guarantees.")

    with capability3:
        st.markdown("### 🧠")
        st.write("**Semantic AI Analysis**")
        st.caption(
            "Use Gemini to analyse conversation context alongside "
            "rule-based policy checks."
        )

    st.caption(
        "Dashboard figures are based on analyses performed in the current "
        "Streamlit session. They reset when the app session is restarted."
    )


# ============================================================
# TRANSCRIPT ANALYSIS
# ============================================================

elif page == "Transcript Analysis":

    st.title("📄 Transcript Analysis")

    st.write(
        "Upload a conversation transcript or enter it manually."
    )

    uploaded_file = st.file_uploader(
        "Upload Transcript",
        type=["txt", "json", "csv"]
    )

    uploaded_data = None

    if uploaded_file is not None:

        try:

            uploaded_data = parse_uploaded_file(uploaded_file)

            st.success("Transcript uploaded successfully.")

            with st.expander("Preview transcript"):
                st.json(uploaded_data)

        except Exception as error:

            st.error(f"File processing error: {error}")

    st.divider()

    st.subheader("Or Enter Transcript Manually")

    manual_transcript = st.text_area(
        "Conversation Transcript",
        placeholder=(
            "Agent: Hello, welcome to our service.\n"
            "Customer: I need help with my account.\n"
            "Agent: Please share your OTP."
        ),
        height=220
    )

    if st.button(
        "Analyze Transcript",
        type="primary",
        use_container_width=True
    ):

        try:

            if manual_transcript.strip():

                data = parse_text_transcript(
                    manual_transcript
                )

            elif uploaded_data is not None:

                data = uploaded_data

            else:

                st.warning(
                    "Please upload or enter a transcript first."
                )

                st.stop()

            with st.spinner(
                "Running policy checks and semantic AI analysis..."
            ):

                results, semantic_errors = run_audit(data)

                # Generate JSON and HTML reports

                generate_report(
                    results,
                    str(REPORT_DIR)
                )

                st.session_state.latest_results = results

                st.session_state.latest_semantic_errors = (
                    semantic_errors
                )

                st.session_state.audit_history.append(results)

            st.success("Conversation analysis completed!")

        except Exception as error:

            st.error(f"Analysis failed: {error}")

    if st.session_state.latest_results:

        display_results(
            st.session_state.latest_results
        )

        report_data = json.dumps(
            st.session_state.latest_results,
            indent=4
        )

        st.download_button(
            "⬇️ Download JSON Audit Report",
            data=report_data,
            file_name="voiceguard_audit_report.json",
            mime="application/json",
            use_container_width=True
        )


# ============================================================
# VOICE ANALYSIS
# ============================================================

elif page == "Voice Analysis":

    st.title("🎙️ Voice Analysis")

    st.write(
        "Record a conversation or upload an audio file. "
        "VoiceGuard will transcribe it and then run the existing safety checks."
    )

    recording = None

    if hasattr(st, "audio_input"):
        recording = st.audio_input("Record a conversation")

        if recording is not None:
            st.audio(recording)
            st.caption("Microphone recording captured.")
    else:
        st.info(
            "Your Streamlit version does not support browser microphone "
            "recording. You can still upload an audio file below."
        )

    st.divider()

    audio_file = st.file_uploader(
        "Or upload an audio file",
        type=["wav", "mp3", "m4a", "ogg", "flac", "aac", "webm"],
        key="voice_audio_upload"
    )

    selected_audio = recording if recording is not None else audio_file

    if selected_audio is not None:
        st.audio(selected_audio)

        if recording is not None:
            st.caption("Selected source: microphone recording")
        else:
            st.caption(f"Selected source: {audio_file.name}")

        if st.button(
            "Convert Speech to Text",
            type="primary",
            use_container_width=True
        ):
            try:
                audio_bytes = selected_audio.getvalue()
                mime_type = getattr(selected_audio, "type", None)

                if not mime_type or mime_type == "application/octet-stream":
                    suffix = (
                        Path(getattr(selected_audio, "name", "recording.wav"))
                        .suffix.lower()
                    )
                    mime_by_suffix = {
                        ".wav": "audio/wav",
                        ".mp3": "audio/mpeg",
                        ".m4a": "audio/mp4",
                        ".ogg": "audio/ogg",
                        ".flac": "audio/flac",
                        ".aac": "audio/aac",
                        ".webm": "audio/webm"
                    }
                    mime_type = mime_by_suffix.get(suffix, "audio/wav")

                with st.spinner(
                    "Transcribing audio with Gemini. This may take a moment..."
                ):
                    transcript = transcribe_audio(audio_bytes, mime_type)

                st.session_state.voice_transcript = transcript
                st.success("Audio transcription completed.")

            except Exception as error:
                st.error(f"Transcription failed: {error}")

    transcript_value = st.session_state.get("voice_transcript", "")

    if transcript_value:
        st.divider()
        st.subheader("Review and Edit Transcript")
        st.caption(
            "Check the speaker labels and wording before analysis. "
            "Correct any transcription mistakes."
        )

        edited_transcript = st.text_area(
            "Generated Transcript",
            value=transcript_value,
            height=250,
            key="voice_transcript_editor"
        )

        if st.button(
            "Analyze Voice Conversation",
            type="primary",
            use_container_width=True
        ):
            try:
                data = parse_text_transcript(edited_transcript)

                with st.spinner(
                    "Running policy checks and semantic AI analysis..."
                ):
                    results, semantic_errors = run_audit(data)

                    generate_report(
                        results,
                        str(REPORT_DIR)
                    )

                    st.session_state.latest_results = results
                    st.session_state.latest_semantic_errors = semantic_errors
                    st.session_state.audit_history.append(results)

                st.success("Voice conversation analysis completed!")

            except Exception as error:
                st.error(f"Analysis failed: {error}")

        if st.button("Clear Generated Transcript"):
            st.session_state.voice_transcript = ""
            st.session_state.pop("voice_transcript_editor", None)
            st.rerun()

    if st.session_state.latest_results:
        display_results(st.session_state.latest_results)

        voice_report_data = json.dumps(
            st.session_state.latest_results,
            indent=4
        )

        st.download_button(
            "⬇️ Download JSON Audit Report",
            data=voice_report_data,
            file_name="voiceguard_voice_audit_report.json",
            mime="application/json",
            use_container_width=True
        )


# ============================================================
# REPORTS
# ============================================================

elif page == "Reports":

    st.title("📊 Safety Reports")

    results = st.session_state.latest_results

    if results:

        display_results(results)

        report_data = json.dumps(
            results,
            indent=4
        )

        st.download_button(
            "⬇️ Download Latest JSON Report",
            data=report_data,
            file_name="voiceguard_audit_report.json",
            mime="application/json"
        )

        json_report = REPORT_DIR / "audit_report.json"
        html_report = REPORT_DIR / "dashboard.html"

        if html_report.exists():

            st.download_button(
                "⬇️ Download HTML Dashboard Report",
                data=html_report.read_bytes(),
                file_name="voiceguard_dashboard.html",
                mime="text/html"
            )

    else:

        st.info(
            "No audit results yet. Analyse a transcript first."
        )
