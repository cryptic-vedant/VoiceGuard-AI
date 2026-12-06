# Yubi VoiceGuard
## AI Voice Agent Safety & Invariant Verification

### 1. Problem Overview
Yubi VoiceGuard is a voice conversation auditing application designed to identify potentially unsafe behaviour in AI voice-agent conversations. It analyzes transcripts to detect credential solicitation and misleading financial guarantees.

### 2. Solution Overview
The application provides a Streamlit-based interface where users can upload conversation transcripts or audio recordings. Audio is converted into text using the Gemini API, and the resulting transcript can be reviewed and edited before analysis.

The system combines rule-based policy detection with Gemini-powered semantic analysis to identify violations based on both explicit wording and contextual meaning.

### 3. Key Features
- Transcript upload and manual transcript entry.
- Audio upload and microphone recording.
- Speech-to-text conversion using Gemini.
- Rule-based detection of credential solicitation and false financial guarantees.
- Semantic analysis for contextual safety violations.
- Risk scoring and conversation classification.
- Safety invariant verification.
- JSON and HTML audit report generation.
- Dashboard showing conversation statistics and recent audit results.

### 4. Technology Stack
- **Language:** Python
- **Frontend:** Streamlit
- **AI Model:** Google Gemini API
- **Data Processing:** Python standard libraries and JSON
- **Testing:** pytest
- **Version Control:** Git and GitHub

### 5. System Workflow
1. Upload an audio recording or conversation transcript.
2. Convert audio into text when required.
3. Review and edit the generated transcript.
4. Validate the conversation data.
5. Run policy-based and semantic safety analysis.
6. Calculate the risk score and verify safety invariants.
7. Display findings and generate audit reports.

### 6. Safety and Reliability
The application combines deterministic policy checks with semantic analysis. Findings include the violation category, severity, matched statement and explanation. Safety invariant checks provide an additional verification layer. API failures are handled so that incomplete semantic analysis is not silently treated as a successful safety result.

### 7. Execution
Install the dependencies and configure the Gemini API key using the instructions in the README. Start the application with:

```bash
streamlit run app.py
```

### 8. Repository
GitHub Repository: https://github.com/cryptic-vedant/VoiceGuard-AI

Final Commit SHA: 9029e91b3c728fd3611e406727cc8f3aed55bf77

### 9. AI Assistance Disclosure
AI assistance was used during development for code drafting, debugging, documentation and test-planning support. The generated code was reviewed, integrated and tested as part of the project development process.
