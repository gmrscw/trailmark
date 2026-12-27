"""Usage: python scripts/load_test.py <short code> [--requests 5000] [--concurrency 20]"""
import argparse
import http.client
import statistics
import time
from concurrent.futures import ThreadPoolExecutor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("code")
    parser.add_argument("--requests", type=int, default=5000)
    parser.add_argument("--concurrency", type=int, default=20)
    args = parser.parse_args()

    def hit(_):
        start = time.perf_counter()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", 5000, timeout=10)
            conn.request("GET", f"/{args.code}", headers={"User-Agent": "loadtest-bot"})
            status = conn.getresponse().status
            conn.close()
        except OSError:
            status = 0
        return status, (time.perf_counter() - start) * 1000

    started = time.perf_counter()
    with ThreadPoolExecutor(args.concurrency) as pool:
        results = list(pool.map(hit, range(args.requests)))
    elapsed = time.perf_counter() - started

    times = [ms for status, ms in results if status == 302]
    print(f"Successful: {len(times)}/{args.requests}")
    if len(times) > 1:
        q = statistics.quantiles(times, n=100)
        print(f"Requests/sec: {len(times) / elapsed:.0f}")
        print(f"p50: {q[49]:.1f} ms   p95: {q[94]:.1f} ms   p99: {q[98]:.1f} ms")


if __name__ == "__main__":
    main()
