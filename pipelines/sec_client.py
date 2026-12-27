"""The only place that talks to SEC EDGAR.

SEC allows at most 10 requests per second and wants every client to identify itself. This client
sends the User-Agent on every request, waits between requests, and logs each one to
pipelines/raw/sec_requests.jsonl.

    python -m pipelines.sec_client     # check the log: fastest second, User-Agent on all requests
"""
import json
import os
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

LOG_PATH = Path("pipelines/raw/sec_requests.jsonl")
MIN_INTERVAL = 0.2  # seconds between request starts: at most 5 per second
RETRY_STATUS = {429, 500, 502, 503, 504}
SEC_LIMIT = 10

_last_start = 0.0


def user_agent() -> str:
    value = os.getenv("SEC_USER_AGENT", "").strip()
    if "@" not in value:
        raise SystemExit("Set SEC_USER_AGENT in .env to your name and email, SEC asks for it")
    return value


def _wait_for_turn():
    global _last_start
    time.sleep(max(0.0, _last_start + MIN_INTERVAL - time.monotonic()))
    _last_start = time.monotonic()


def _log(url: str, status: int, started: datetime, seconds: float, sent_headers):
    entry = {
        "time": started.isoformat(),
        "url": url,
        "status": status,
        "ms": round(seconds * 1000),
        "user_agent_sent": "@" in sent_headers.get("User-Agent", ""),  # the value itself is personal data
    }
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry) + "\n")


def get(url: str, attempts: int = 3) -> requests.Response:
    """GET with rate limit, log and a retry when SEC is busy."""
    for attempt in range(1, attempts + 1):
        _wait_for_turn()
        started, clock = datetime.now(timezone.utc), time.monotonic()
        response = requests.get(url, headers={"User-Agent": user_agent()}, timeout=60)
        _log(url, response.status_code, started, time.monotonic() - clock, response.request.headers)
        if response.status_code not in RETRY_STATUS or attempt == attempts:
            response.raise_for_status()
            return response
        time.sleep(2**attempt)
    raise AssertionError("unreachable")


def summary(lines) -> dict:
    """Highest number of requests in any one-second window, and how many sent a User-Agent."""
    entries = [json.loads(line) for line in lines if line.strip()]
    times = sorted(datetime.fromisoformat(e["time"]).timestamp() for e in entries)
    busiest, start = 0, 0
    for end, moment in enumerate(times):
        while moment - times[start] >= 1:
            start += 1
        busiest = max(busiest, end - start + 1)
    return {
        "requests": len(entries),
        "max_per_second": busiest,
        "with_user_agent": sum(e["user_agent_sent"] for e in entries),
        "status_codes": dict(Counter(e["status"] for e in entries)),
    }


def main():
    if not LOG_PATH.exists():
        raise SystemExit(f"No log at {LOG_PATH}. Run the pipeline first.")
    result = summary(LOG_PATH.read_text(encoding="utf-8").splitlines())
    ok = result["max_per_second"] <= SEC_LIMIT and result["with_user_agent"] == result["requests"]
    print(f"Requests logged:      {result['requests']}  {result['status_codes']}")
    print(f"Busiest second:       {result['max_per_second']} requests (SEC limit {SEC_LIMIT})")
    print(f"User-Agent sent:      {result['with_user_agent']} of {result['requests']}")
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()
