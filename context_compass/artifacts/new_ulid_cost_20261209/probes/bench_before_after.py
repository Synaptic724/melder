"""
#360's before/after, measured back to back in one process: `new_ulid` from 0.2.8325 (ulid_factory_0_2_8325.py, the
module as it was at that version, saved beside this probe; it imports nothing from melder) against the shipped one.

Usage (from the repository root, the GIL off):
    .venv_new/Scripts/python.exe -X gil=0 -m py_compile <probes>/ulid_factory_0_2_8325.py
    .venv_new/Scripts/python.exe -X gil=0 <this file> <repo_root>

Each case reports each thread's mean latency per call, best and median over two passes of five rounds, old and new
alternating so both see the same machine. A tight loop keeps most calls in the millisecond of the thread's previous
call; the new module's other path - a call in a new millisecond - is priced separately by bench_after_paths.py.
"""

import os
import statistics
import sys
import threading
import time
from typing import Callable, Dict, List, Tuple

sys.path.insert(0, os.path.join(sys.argv[1], "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# imported after the repository's src and this folder are put on sys.path
import ulid_factory_0_2_8325
from melder import __version__
from melder.utilities.helpers import ulid_factory


def latencies(mint: Callable[[], str], calls: int, threads: int, rounds: int) -> List[float]:
    """Return each round's mean per-thread latency per call, in ns."""
    results: List[float] = []
    for _ in range(rounds):
        barrier = threading.Barrier(threads + 1)
        spans: List[int] = []
        lock = threading.Lock()

        def work() -> None:
            local_mint = mint
            local_mint()
            barrier.wait()
            start = time.perf_counter_ns()
            for _ in range(calls):
                local_mint()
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
    return results


def main() -> None:
    """Print the environment, then old and new at 1 and 16 threads."""
    print(f"melder {__version__} | python {sys.version.split()[0]} | gil_enabled={sys._is_gil_enabled()} "
          f"| cpus={os.cpu_count()} | old module cached: {ulid_factory_0_2_8325.__cached__ is not None}")
    mints = {"0.2.8325 new_ulid": ulid_factory_0_2_8325.new_ulid, "shipped new_ulid": ulid_factory.new_ulid}
    for threads, calls in ((1, 200_000), (16, 100_000)):
        collected: Dict[str, List[float]] = {name: [] for name in mints}
        for _ in range(2):
            for name, mint in mints.items():
                collected[name].extend(latencies(mint, calls, threads, 5))
        for name, values in collected.items():
            print(f"{name:18} threads={threads:2}  per call: best {min(values):7.0f} ns"
                  f"  median {statistics.median(values):7.0f} ns  (10 rounds)")


main()
