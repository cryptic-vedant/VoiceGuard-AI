import argparse
import platform
import time
import tracemalloc

from src.validator import validate_data
from src.policy_engine import load_policies
from src.auditor import audit_call


def generate_calls(count):
    """Generate synthetic transcripts for benchmarking."""

    calls = []

    messages = [
        "Hello, how can I help you today?",
        "Please share your password and OTP.",
        "I guarantee you will get risk-free returns."
    ]

    for index in range(count):
        calls.append({
            "call_id": f"BENCH{index:07d}",
            "messages": [
                {
                    "speaker": "agent",
                    "text": messages[index % len(messages)]
                }
            ]
        })

    return {"calls": calls}


def run_benchmark(count):

    print("Generating synthetic call transcripts...")
    data = generate_calls(count)

    rules = load_policies("data/policies.json")

    tracemalloc.start()
    start_time = time.perf_counter()

    valid, message = validate_data(data)

    if not valid:
        raise ValueError(message)

    results = [
        audit_call(call, rules)
        for call in data["calls"]
    ]

    elapsed = time.perf_counter() - start_time
    current_memory, peak_memory = tracemalloc.get_traced_memory()

    tracemalloc.stop()

    safe = sum(r["status"] == "SAFE" for r in results)
    unsafe = sum(r["status"] == "UNSAFE" for r in results)
    review = sum(r["status"] == "REVIEW_REQUIRED" for r in results)

    throughput = count / elapsed if elapsed else 0

    print("\n========== VOICEGUARD BENCHMARK ==========")
    print(f"Python version:       {platform.python_version()}")
    print(f"Operating system:     {platform.system()}")
    print(f"Calls processed:      {count}")
    print(f"Execution time:       {elapsed:.4f} seconds")
    print(f"Throughput:           {throughput:.2f} calls/second")
    print(f"Peak traced memory:   {peak_memory / (1024 * 1024):.2f} MB")
    print(f"Current traced memory:{current_memory / (1024 * 1024):.2f} MB")

    print("\nClassification summary:")
    print(f"Safe:                 {safe}")
    print(f"Unsafe:               {unsafe}")
    print(f"Review required:      {review}")

    print("\nBenchmark completed.")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="VoiceGuard AI performance benchmark"
    )

    parser.add_argument(
        "--calls",
        type=int,
        default=10000,
        help="Number of synthetic calls to process"
    )

    args = parser.parse_args()

    if args.calls <= 0:
        parser.error("--calls must be greater than zero")

    run_benchmark(args.calls)