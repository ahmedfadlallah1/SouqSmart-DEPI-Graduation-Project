"""Measure regular /chat calls without printing credentials. Uses only the standard library."""
import argparse
import json
import os
import statistics
import time
import urllib.request
import uuid


QUESTIONS = (
    "Compare prices: Infinix Note 40, Xiaomi Redmi Note 14, Xiaomi Redmi 14C",
    "Find a phone under EGP 15,000 with a good camera",
    "Find headphones under EGP 5,000 with noise cancelling",
)


def measure(url, token, question):
    request = urllib.request.Request(url, data=json.dumps(
        {"session_id": str(uuid.uuid4()), "message": question}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=60) as response:
        cached = json.load(response)["cached"]
    return cached, (time.perf_counter() - started) * 1000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000/api/v1/chat")
    parser.add_argument("--repeats", type=int, default=4)
    args = parser.parse_args()
    token = os.getenv("SOUQSMART_SESSION_TOKEN")
    if not token or args.repeats < 2:
        parser.error("Set SOUQSMART_SESSION_TOKEN locally and use --repeats >= 2.")
    grouped = {False: [], True: []}
    for _ in range(args.repeats):
        for question in QUESTIONS:
            cached, ms = measure(args.url, token, question)
            grouped[cached].append(ms)
    misses, hits = grouped[False], grouped[True]
    total = len(hits) + len(misses)
    print(json.dumps({"requests": total, "hits": len(hits), "misses": len(misses),
        "hit_rate_percent": round(100 * len(hits) / total, 1),
        "mean_cached_ms": round(statistics.mean(hits), 1) if hits else None,
        "mean_uncached_ms": round(statistics.mean(misses), 1) if misses else None}, indent=2))


if __name__ == "__main__":
    main()
