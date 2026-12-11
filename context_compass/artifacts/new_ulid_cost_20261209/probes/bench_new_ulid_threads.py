"""
Per-call cost of melder's `new_ulid` at 1 and 16 threads, with its two inputs measured alone.

Usage (from the repository root, the GIL off):
    .venv_new/Scripts/python.exe -X gil=0 <this file> <repo_root>

Each case starts its threads at one barrier, has every thread run the same number of calls in a tight loop,
and reports the latency per call each thread saw (its loop time divided by its calls), best and median of five
rounds. At one thread that is the plain per-call cost; at sixteen it shows whether threads slow each other down.
"""

import os
import statistics
import sys
import threading
import time
from typing import Callable

sys.path.insert(0, os.path.join(sys.argv[1], "src"))

# imported after the repository's src is put on sys.path
from melder import __version__, new_ulid


def loop_new_ulid(calls: int) -> None:
    """Mint `calls` ULIDs through the root export, as MelderOps imports it."""
    mint = new_ulid
    for _ in range(calls):
        mint()


def loop_urandom(calls: int) -> None:
    """Read 10 random bytes `calls` times: `new_ulid`'s randomness source alone."""
    read = os.urandom
    for _ in range(calls):
        read(10)


def loop_time_ns(calls: int) -> None:
    """Read the wall clock `calls` times: `new_ulid`'s timestamp source alone."""
    clock = time.time_ns
    for _ in range(calls):
        clock()


def per_call_ns(loop: Callable[[int], None], calls: int, threads: int, rounds: int) -> tuple[float, float]:
    """Return (best, median) over `rounds` of the mean per-call latency the threads saw, in ns."""
    results = []
    for _ in range(rounds):
        barrier = threading.Barrier(threads + 1)
        spans: list[int] = []
        lock = threading.Lock()

        def work() -> None:
            barrier.wait()
            start = time.perf_counter_ns()
            loop(calls)
            span = time.perf_counter_ns() - start
            with lock:
                spans.append(span)

        workers = [threading.Thread(target=work) for _ in range(threads)]
        for worker in workers:
            worker.start()
        barrier.wait()
        for worker in workers:
            worker.join()
        results.append(sum(spans) / len(spans) / calls)
    return min(results), statistics.median(results)


def main() -> None:
    """Print the environment, then one line per case."""
    print(f"melder {__version__} | python {sys.version.split()[0]} | gil_enabled={sys._is_gil_enabled()} "
          f"| cpus={os.cpu_count()}")
    for name, loop in (("new_ulid", loop_new_ulid), ("os.urandom(10)", loop_urandom), ("time.time_ns", loop_time_ns)):
        loop(20_000)
        for threads, calls in ((1, 200_000), (16, 100_000)):
            best, median = per_call_ns(loop, calls, threads, 5)
            print(f"{name:16} threads={threads:2}  per call: best {best:7.0f} ns  median {median:7.0f} ns")


main()
