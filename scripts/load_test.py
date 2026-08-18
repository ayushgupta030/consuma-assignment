#!/usr/bin/env python3

import argparse
import concurrent.futures
import statistics
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Optional

import requests


@dataclass
class SyncResult:
    success: bool
    latency_ms: float
    status_code: Optional[int] = None
    error: Optional[str] = None


@dataclass
class AsyncResult:
    accepted: bool
    ack_latency_ms: float
    request_id: Optional[str] = None
    status_code: Optional[int] = None
    error: Optional[str] = None


def percentile(values, percentile):
    """
    Calculate percentile using linear interpolation.
    """
    if not values:
        return 0.0

    values = sorted(values)

    index = (len(values) - 1) * percentile / 100

    lower = int(index)
    upper = min(lower + 1, len(values) - 1)

    weight = index - lower

    return values[lower] + (values[upper] - values[lower]) * weight


def print_latency_stats(name, latencies):
    if not latencies:
        print(f"\n{name}: no successful requests")
        return

    print(f"\n{name} latency:")

    print(f"  min : {min(latencies):.2f} ms")
    print(f"  avg : {statistics.mean(latencies):.2f} ms")
    print(f"  p50 : {percentile(latencies, 50):.2f} ms")
    print(f"  p95 : {percentile(latencies, 95):.2f} ms")
    print(f"  p99 : {percentile(latencies, 99):.2f} ms")
    print(f"  max : {max(latencies):.2f} ms")


# ---------------------------------------------------------------------------
# SYNC
# ---------------------------------------------------------------------------


def send_sync_request(base_url, iterations, timeout):
    url = f"{base_url}/sync"

    payload = {
        "input": {"message": "load-test"},
        "iterations": iterations,
    }

    started = time.perf_counter()

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=timeout,
        )

        latency_ms = (time.perf_counter() - started) * 1000

        return SyncResult(
            success=response.ok,
            latency_ms=latency_ms,
            status_code=response.status_code,
            error=None if response.ok else response.text,
        )

    except requests.RequestException as exc:

        latency_ms = (time.perf_counter() - started) * 1000

        return SyncResult(
            success=False,
            latency_ms=latency_ms,
            error=str(exc),
        )


def run_sync_load_test(
    base_url,
    total_requests,
    concurrency,
    iterations,
    timeout,
):
    print("\n" + "=" * 70)
    print("SYNC LOAD TEST")
    print("=" * 70)

    print(f"URL         : {base_url}/sync")
    print(f"Requests    : {total_requests}")
    print(f"Concurrency : {concurrency}")
    print(f"Iterations  : {iterations}")

    started = time.perf_counter()

    results = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:

        futures = [
            executor.submit(
                send_sync_request,
                base_url,
                iterations,
                timeout,
            )
            for _ in range(total_requests)
        ]

        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())

    total_time = time.perf_counter() - started

    successful = [result for result in results if result.success]

    failed = [result for result in results if not result.success]

    latencies = [result.latency_ms for result in successful]

    print("\nSummary:")
    print(f"  Total requests : {len(results)}")
    print(f"  Successful     : {len(successful)}")
    print(f"  Failed         : {len(failed)}")
    print(f"  Duration       : {total_time:.2f} sec")
    print(f"  Throughput     : " f"{len(results) / total_time:.2f} req/sec")

    print_latency_stats(
        "HTTP request",
        latencies,
    )

    if failed:
        print("\nExample failure:")

        failure = failed[0]

        print(f"  status : {failure.status_code}")
        print(f"  error  : {failure.error}")


# ---------------------------------------------------------------------------
# ASYNC
# ---------------------------------------------------------------------------


class CallbackTracker:
    """
    Tracks callback arrival times.

    The callback server in the application should call:

        tracker.record(request_id)

    when a callback is received.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._callbacks = {}

    def record(self, request_id):
        with self._lock:
            self._callbacks[request_id] = time.perf_counter()

    def get(self, request_id):
        with self._lock:
            return self._callbacks.get(request_id)


def send_async_request(
    base_url,
    callback_url,
    iterations,
    timeout,
):
    url = f"{base_url}/async"

    payload = {
        "input": {"message": "load-test"},
        "iterations": iterations,
        "callback_url": callback_url,
    }

    started = time.perf_counter()

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=timeout,
        )

        ack_latency_ms = (time.perf_counter() - started) * 1000

        if not response.ok:
            return AsyncResult(
                accepted=False,
                ack_latency_ms=ack_latency_ms,
                status_code=response.status_code,
                error=response.text,
            )

        body = response.json()

        return AsyncResult(
            accepted=True,
            ack_latency_ms=ack_latency_ms,
            request_id=body["request_id"],
            status_code=response.status_code,
        )

    except (requests.RequestException, ValueError, KeyError) as exc:

        ack_latency_ms = (time.perf_counter() - started) * 1000

        return AsyncResult(
            accepted=False,
            ack_latency_ms=ack_latency_ms,
            error=str(exc),
        )


def wait_for_callback(
    base_url,
    request_id,
    timeout,
    poll_interval=0.05,
):
    """
    Poll GET /requests/{id} until callback_at is populated.

    This avoids requiring the load generator to modify
    the callback server itself.
    """

    url = f"{base_url}/requests/{request_id}"

    deadline = time.perf_counter() + timeout

    while time.perf_counter() < deadline:

        try:
            response = requests.get(
                url,
                timeout=5,
            )

            if response.ok:

                body = response.json()

                if body.get("callback_at"):
                    return body

        except requests.RequestException:
            pass

        time.sleep(poll_interval)

    return None


def run_async_load_test(
    base_url,
    callback_url,
    total_requests,
    concurrency,
    iterations,
    timeout,
    callback_timeout,
):
    print("\n" + "=" * 70)
    print("ASYNC LOAD TEST")
    print("=" * 70)

    print(f"URL         : {base_url}/async")
    print(f"Callback    : {callback_url}")
    print(f"Requests    : {total_requests}")
    print(f"Concurrency : {concurrency}")
    print(f"Iterations  : {iterations}")

    started = time.perf_counter()

    results = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:

        futures = [
            executor.submit(
                send_async_request,
                base_url,
                callback_url,
                iterations,
                timeout,
            )
            for _ in range(total_requests)
        ]

        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())

    request_submission_time = time.perf_counter()

    accepted = [result for result in results if result.accepted]

    failed = [result for result in results if not result.accepted]

    ack_latencies = [result.ack_latency_ms for result in accepted]

    print("\nAcknowledgement summary:")

    print(f"  Total requests : {len(results)}")
    print(f"  Accepted       : {len(accepted)}")
    print(f"  Failed         : {len(failed)}")

    print_latency_stats(
        "Async acknowledgement",
        ack_latencies,
    )

    # ------------------------------------------------------------------
    # Wait for async callbacks.
    #
    # We query the persisted request state instead of making assumptions
    # about callback delivery.
    # ------------------------------------------------------------------

    print("\nWaiting for callbacks...")

    callback_latencies = []

    callback_success = 0
    callback_failed = 0

    for result in accepted:

        request_id = result.request_id

        callback_wait_started = time.perf_counter()

        request_data = wait_for_callback(
            base_url,
            request_id,
            callback_timeout,
        )

        if request_data is None:
            callback_failed += 1
            continue

        callback_at = request_data.get("callback_at")

        if callback_at:
            callback_success += 1

            # The API stores timestamps in UTC. For a more precise
            # load-test metric, use server-side timestamps through
            # the request record.
            #
            # The actual request duration can be approximated by
            # polling duration here.
            callback_latency_ms = (time.perf_counter() - callback_wait_started) * 1000

            callback_latencies.append(callback_latency_ms)

        else:
            callback_failed += 1

    total_time = time.perf_counter() - started

    print("\nCallback summary:")

    print(f"  Accepted          : {len(accepted)}")
    print(f"  Callback success  : {callback_success}")
    print(f"  Callback timeout  : {callback_failed}")

    print_latency_stats(
        "Callback observation",
        callback_latencies,
    )

    print("\nOverall:")

    print(f"  Duration   : {total_time:.2f} sec")
    print(f"  Submission throughput : " f"{len(results) / max(
            request_submission_time - started,
            0.001
        ):.2f} req/sec")


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------


def main():

    parser = argparse.ArgumentParser(
        description="Load test for the Consuma Django assignment"
    )

    parser.add_argument(
        "--base",
        default="http://127.0.0.1:8000",
        help="Django base URL",
    )

    parser.add_argument(
        "--callback",
        default="http://127.0.0.1:9000/callback",
        help="Callback URL for async requests",
    )

    parser.add_argument(
        "--mode",
        choices=["sync", "async", "both"],
        default="both",
    )

    parser.add_argument(
        "--count",
        type=int,
        default=100,
        help="Number of requests",
    )

    parser.add_argument(
        "--concurrency",
        type=int,
        default=20,
        help="Number of concurrent clients",
    )

    parser.add_argument(
        "--iterations",
        type=int,
        default=1000,
        help="Work iterations",
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="HTTP timeout",
    )

    parser.add_argument(
        "--callback-timeout",
        type=int,
        default=60,
        help="Maximum time to wait for async callbacks",
    )

    args = parser.parse_args()

    if args.mode in ("sync", "both"):

        run_sync_load_test(
            base_url=args.base,
            total_requests=args.count,
            concurrency=args.concurrency,
            iterations=args.iterations,
            timeout=args.timeout,
        )

    if args.mode in ("async", "both"):

        run_async_load_test(
            base_url=args.base,
            callback_url=args.callback,
            total_requests=args.count,
            concurrency=args.concurrency,
            iterations=args.iterations,
            timeout=args.timeout,
            callback_timeout=args.callback_timeout,
        )


if __name__ == "__main__":
    main()
