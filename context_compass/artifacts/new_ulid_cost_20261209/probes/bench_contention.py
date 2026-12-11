"""
Run every probe in contention_probes.py at 1 and 16 threads, the GIL off, and print each one's latency per call,
plus whether the objects the current new_ulid loads are immortal.

Usage: .venv_new/Scripts/python.exe -X gil=0 <this file> <repo_root>
"""

import os
import statistics
import sys
import threading
import time
from typing import Callable, List, Tuple

sys.path.insert(0, os.path.join(sys.argv[1], "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# imported after the repository's src and this folder are put on sys.path
import contention_probes
from melder.utilities.helpers import ulid_factory


def run(target: Callable[[], object], calls: int, threads: int, rounds: int) -> Tuple[float, float]:
    """Return the best and median per-thread latency per call, in ns."""
    latencies: List[float] = []
    for _ in range(rounds):
        barrier = threading.Barrier(threads + 1)
        spans: List[int] = []
        lock = threading.Lock()

        def work() -> None:
            probe = target
            barrier.wait()
            start = time.perf_counter_ns()
            for _ in range(calls):
                probe()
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


def main() -> None:
    """Print immortality of the shared objects, then one line per probe."""
    print(f"python {sys.version.split()[0]} | gil_enabled={sys._is_gil_enabled()} | cpus={os.cpu_count()}")
    shared = {"time module": time, "time.time_ns": time.time_ns, "os module": os, "os.urandom": os.urandom,
              "int.to_bytes": int.to_bytes, "str.join": str.join, "_CROCKFORD32_PAIRS": ulid_factory._CROCKFORD32_PAIRS,
              "a pair string": ulid_factory._CROCKFORD32_PAIRS[517], "new_ulid function": ulid_factory.new_ulid,
              "threading.local instance": contention_probes._PLAIN_LOCAL}
    print("immortal: " + ", ".join(f"{name}={sys._is_immortal(obj)}" for name, obj in shared.items()))
    for name in sorted(n for n in dir(contention_probes) if n.startswith("p_")):
        target = getattr(contention_probes, name)
        target()
        one = run(target, 200_000, 1, 5)
        sixteen = run(target, 50_000, 16, 5)
        print(f"{name:28} 1 thread best {one[0]:6.0f} ns (median {one[1]:6.0f})"
              f" | 16 threads best {sixteen[0]:7.0f} ns (median {sixteen[1]:7.0f})")


main()
