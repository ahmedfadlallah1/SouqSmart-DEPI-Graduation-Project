# Measures how much faster repeated questions are when they come from the cache.
#
# 1. Start Redis and the API (with a real GROQ_API_KEY).
# 2. Run:   python scripts/measure_cache.py
#
# Every request uses a NEW conversation (session id), because only the first message of a
# conversation is cached. The script uses only the Python standard library.

import json
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid

API_URL = "http://localhost:8000/api/v1/chat"
QUESTION = "Find a phone under EGP 15,000 with a good camera and long battery life"
NUMBER_OF_REQUESTS = 10


def send_question(question):
    body = json.dumps({"session_id": str(uuid.uuid4()), "message": question}).encode("utf-8")
    request = urllib.request.Request(API_URL, data=body, headers={"Content-Type": "application/json"})

    start_time = time.perf_counter()
    with urllib.request.urlopen(request, timeout=60) as response:
        answer = json.loads(response.read())
    total_ms = (time.perf_counter() - start_time) * 1000  # time as the client experiences it
    return answer["cached"], total_ms


def main():
    question = sys.argv[1] if len(sys.argv) > 1 else QUESTION
    print(f"Question: {question}")
    print(f"Sending it {NUMBER_OF_REQUESTS} times...\n")

    cached_times = []
    uncached_times = []
    try:
        for number in range(1, NUMBER_OF_REQUESTS + 1):
            was_cached, milliseconds = send_question(question)
            (cached_times if was_cached else uncached_times).append(milliseconds)
            print(f"  request {number:>2}: {milliseconds:7.0f} ms   {'from cache' if was_cached else 'answered by the agent'}")
    except urllib.error.URLError as error:
        print(f"\nCould not reach the API at {API_URL}: {error}")
        return

    print()
    if not cached_times or not uncached_times:
        print("Not enough data: we need at least one cached AND one uncached answer.")
        print("If everything came from the cache, wait for the cache to expire (CACHE_TTL_SECONDS) and run again.")
        return

    average_uncached = statistics.mean(uncached_times)
    average_cached = statistics.mean(cached_times)
    print(f"Average, not cached ({len(uncached_times)} requests): {average_uncached:7.0f} ms")
    print(f"Average, cached     ({len(cached_times)} requests): {average_cached:7.0f} ms")
    print(f"Cached answers are {average_uncached / average_cached:.1f}x faster "
          f"({100 * (1 - average_cached / average_uncached):.0f}% less time).")
    print(f"Target: cached average below 1000 ms -> {'PASSED' if average_cached < 1000 else 'NOT MET'}")


main()
