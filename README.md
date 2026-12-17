
# VoiceGuard AI
### AI Voice Agent Safety & Invariant Verification

VoiceGuard AI is a lightweight voice-agent transcript auditing system designed to identify potentially unsafe agent statements and verify mandatory safety conditions.

## Problem

AI voice agents may produce unsafe statements, request sensitive credentials, or make misleading financial promises. VoiceGuard AI analyzes conversation transcripts to identify these risks and generate audit reports.

## Key Features

- JSON transcript input and validation
- Configurable safety policies using regular expressions
- Detection of password and OTP solicitation
- Detection of potentially misleading financial guarantees
- Agent-only message scanning
- Risk scoring and call classification
- Mandatory safety invariant checks
- JSON audit report generation
- HTML audit dashboard
- Automated unit, edge-case, and adversarial tests
- Synthetic performance benchmarking

## Architecture

```text
JSON Call Transcripts
        |
        v
Input Validation
        |
        v
Policy Engine <---- Configurable Policies
        |
        v
Risk Scoring
        |
        v
Invariant Verification
        |
        v
Audit Results
       / \
      v   v
 JSON   HTML Dashboard
Report
```

## Technology Stack

- Python
- Regular Expressions
- JSON
- HTML and CSS
- Python unittest
- Python standard library

No external Python packages are required.

## Project Structure

```text
yubi-voiceguard/
├── src/
│   ├── validator.py
│   ├── policy_engine.py
│   ├── invariant_engine.py
│   ├── auditor.py
│   ├── reporter.py
│   └── main.py
├── tests/
├── scripts/
│   └── benchmark.py
├── data/
│   ├── sample_calls.json
│   └── policies.json
├── reports/
├── README.md
├── SUBMISSION.md
├── Dockerfile
└── .gitignore
```

## Setup and Execution

Python 3.12 or later is recommended.

Clone the repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd yubi-voiceguard
```

Run the complete audit:

```bash
python -m src.main
```

Generated reports:

- `reports/audit_report.json`
- `reports/dashboard.html`

Open the dashboard in your browser to view the results.

## Run Automated Tests

```bash
python -m unittest discover -s tests -v
```

## Run Performance Benchmark

For 10,000 synthetic calls:

```bash
python -m scripts.benchmark --calls 10000
```

For 100,000 synthetic calls:

```bash
python -m scripts.benchmark --calls 100000
```

## Benchmark Results

Environment: Windows, Python 3.15.2

| Metric | 10,000 calls | 100,000 calls |
|---|---:|---:|
| Execution time | 0.4584 s | 4.9230 s |
| Throughput | 21,816.51/s | 20,312.95/s |
| Peak traced memory | 9.15 MB | 91.31 MB |

These results use synthetic transcripts and measure validation and auditing. They are environment-specific and not production guarantees.

## Limitations

- The prototype analyzes text transcripts, not raw audio.
- Policy detection uses configurable regular expressions rather than full semantic understanding.
- Basic negation handling reduces some false positives but does not eliminate them.
- The system is a prototype and requires broader policy coverage and real-world evaluation before production use.

## Future Improvements

- Speech-to-text integration
- Semantic analysis using language models
- More comprehensive policy configuration
- Human review workflows
- Streaming transcript processing
- Additional domain-specific safety invariants

## Author

Developed as a solution for the Campus Recruitment Challenge.
Vedant Tule
