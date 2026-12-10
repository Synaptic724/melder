"""
A thread's first and second mint, for today's `new_ulid` and the slotted-box candidate (#360).

Usage (from the repository root, the GIL off):
    .venv_new/Scripts/python.exe -X gil=0 <this file> <repo_root>

Two hundred fresh threads run one after another; each mints twice and reports both latencies. The first mint of the
box candidate builds the thread's suffix batch and its copy of the pair table, so it carries a one-time cost.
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
import ulid_plain_local2
from melder import new_ulid


def first_and_second(target: Callable[[], str], out: List[Tuple[int, int]]) -> None:
    """Mint twice on this thread and record both latencies, in ns."""
    start = time.perf_counter_ns()
    target()
    middle = time.perf_counter_ns()
    target()
    end = time.perf_counter_ns()
    out.append((middle - start, end - middle))


def main() -> None:
    """Print one line per implementation."""
    for name, target in (("current new_ulid", new_ulid), ("x4 slotted box", ulid_plain_local2.x4_slotted_box)):
        target()
        results: List[Tuple[int, int]] = []
        for _ in range(200):
            worker = threading.Thread(target=first_and_second, args=(target, results))
            worker.start()
            worker.join()
        firsts = [first for first, _ in results]
        seconds = [second for _, second in results]
        print(f"{name:17} fresh thread, one at a time (200 threads): first mint median"
              f" {statistics.median(firsts):7.0f} ns (best {min(firsts):6.0f}) | second mint median"
              f" {statistics.median(seconds):6.0f} ns")


main()
