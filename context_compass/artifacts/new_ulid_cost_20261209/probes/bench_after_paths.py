"""
The two `new_ulid` paths the same-millisecond loop in bench_new_ulid_threads.py does not show, on the shipped code
(#360, 0.2.8326):

- a call in a new millisecond: before each call the loop clears its own thread's stamp (one slot write, a few ns),
  so every call encodes the timestamp characters again, as when calls are a millisecond or more apart;
- a thread's first mint: 200 fresh threads, one at a time, each minting twice.

Usage (from the repository root, the GIL off):
    .venv_new/Scripts/python.exe -X gil=0 <this file> <repo_root>
"""

import os
import statistics
import sys
import threading
import time
from typing import List, Tuple

sys.path.insert(0, os.path.join(sys.argv[1], "src"))

# imported after the repository's src is put on sys.path
from melder import __version__, new_ulid
from melder.utilities.helpers import ulid_factory


def new_millisecond_latency(calls: int, threads: int, rounds: int) -> Tuple[float, float]:
    """Return the best and median per-thread latency of a mint whose millisecond is new, in ns."""
    latencies: List[float] = []
    for _ in range(rounds):
        barrier = threading.Barrier(threads + 1)
        spans: List[int] = []
        lock = threading.Lock()

        def work() -> None:
            mint = new_ulid
            mint()
            state = ulid_factory._THREAD_MINTS.mint
            cleared = (None, "")
            barrier.wait()
            start = time.perf_counter_ns()
            for _ in range(calls):
                state.stamp = cleared
                mint()
            span = time.perf_counter_ns() - start
            with lock:
                spans.append(span)

        workers = [threading.Thread(target=work) for _ in range(threads)]
        for worker in workers:
            worker.start()
        barrier.wait()
        for worker in workers:
            worker.join()
        latencies.append(sum(spans) / len(spans) / calls)
    return min(latencies), statistics.median(latencies)


def first_and_second(out: List[Tuple[int, int]]) -> None:
    """Mint twice on a fresh thread and record both latencies, in ns."""
    start = time.perf_counter_ns()
    new_ulid()
    middle = time.perf_counter_ns()
    new_ulid()
    end = time.perf_counter_ns()
    out.append((middle - start, end - middle))


def main() -> None:
    """Print the environment, the new-millisecond path at 1 and 16 threads, and the first-mint cost."""
    print(f"melder {__version__} | python {sys.version.split()[0]} | gil_enabled={sys._is_gil_enabled()} "
          f"| cpus={os.cpu_count()}")
    for threads, calls in ((1, 200_000), (16, 100_000)):
        best, median = new_millisecond_latency(calls, threads, 5)
        print(f"new millisecond  threads={threads:2}  per call: best {best:7.0f} ns  median {median:7.0f} ns")
    results: List[Tuple[int, int]] = []
    for _ in range(200):
        worker = threading.Thread(target=first_and_second, args=(results,))
        worker.start()
        worker.join()
    firsts = [first for first, _ in results]
    seconds = [second for _, second in results]
    print(f"fresh thread, one at a time (200 threads): first mint median {statistics.median(firsts):7.0f} ns"
          f" (best {min(firsts):6.0f}) | second mint median {statistics.median(seconds):6.0f} ns")


main()
