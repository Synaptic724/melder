"""
Per-call cost of each `new_ulid` candidate in ulid_variants.py against melder's current one, at 1 and 16 threads.

Usage (the GIL off; run twice so ulid_variants loads from bytecode, as an installed module does):
    .venv_new/Scripts/python.exe -X gil=0 <this file> <repo_root>

Each case reports each thread's mean latency per call (best and median of five rounds) and the aggregate cost
(the round's wall time divided by every call made in it).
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
import ulid_variants
from melder import __version__, new_ulid
from melder.utilities.helpers.ulid_factory import ULID_Factory


def run(target: Callable[[], object], calls: int, threads: int, rounds: int) -> Tuple[float, float, float]:
    """Return (best, median) per-thread latency per call and the best aggregate cost per call, in ns."""
    latencies: List[float] = []
    aggregates: List[float] = []
    for _ in range(rounds):
        barrier = threading.Barrier(threads + 1)
        spans: List[int] = []
        lock = threading.Lock()

        def work() -> None:
            mint = target
            barrier.wait()
            start = time.perf_counter_ns()
            for _ in range(calls):
                mint()
            span = time.perf_counter_ns() - start
            with lock:
                spans.append(span)

        workers = [threading.Thread(target=work) for _ in range(threads)]
        for worker in workers:
            worker.start()
        wall_start = time.perf_counter_ns()
        barrier.wait()
        for worker in workers:
            worker.join()
        wall = time.perf_counter_ns() - wall_start
        latencies.append(sum(spans) / len(spans) / calls)
        aggregates.append(wall / (calls * threads))
    return min(latencies), statistics.median(latencies), min(aggregates)


def check(target: Callable[[], str]) -> None:
    """Every candidate must mint well-formed, unique ids that decode to the current millisecond."""
    ids = [target() for _ in range(5000)]
    assert len(set(ids)) == len(ids), target.__name__
    now = time.time_ns() // 1_000_000
    for value in ids:
        assert len(value) == 26 and ULID_Factory.is_ulid(value) and value[0] in "01234567", (target.__name__, value)
        assert abs(ULID_Factory.timestamp_ms(value) - now) < 5_000, (target.__name__, value)


def main() -> None:
    """Print the environment, then one line per case."""
    print(f"melder {__version__} | python {sys.version.split()[0]} | gil_enabled={sys._is_gil_enabled()} "
          f"| cpus={os.cpu_count()} | variants from {ulid_variants.__cached__ is not None and 'bytecode-capable'}")
    if sys.argv[2:] == ["miss"]:
        import ulid_plain_local2
        cases = [
            ("x4 miss, own table", ulid_plain_local2.x4_miss),
            ("x5 miss, shared", ulid_plain_local2.x5_miss_shared_table),
        ]
    elif sys.argv[2:] == ["toplevel"]:
        import ulid_plain_local2
        cases = [
            ("current new_ulid", new_ulid),
            ("x2 three reads", ulid_plain_local2.x2_three_reads),
            ("x3 cache tuple", ulid_plain_local2.x3_cache_tuple),
            ("x4 slotted box", ulid_plain_local2.x4_slotted_box),
            ("x4 miss every ms", ulid_plain_local2.x4_miss),
        ]
    elif sys.argv[2:] == ["plain"]:
        import ulid_plain_local
        cases = [
            ("current new_ulid", new_ulid),
            ("w1 no cache", ulid_plain_local.w1_no_cache),
            ("w2 cached, b256", ulid_plain_local.w2_cached_prefix),
            ("w2 cached, b64", ulid_plain_local.w2_batch_64),
            ("w2 cached, b1024", ulid_plain_local.w2_batch_1024),
            ("w miss every ms", ulid_plain_local.w_miss),
            ("plain local next", ulid_plain_local.plain_local_next),
        ]
    else:
        cases = [
            ("current new_ulid", new_ulid),
            ("v1 bytes buffer", ulid_variants.v1_bytes_buffer),
            ("v2 suffix buffer", ulid_variants.v2_suffix_buffer),
            ("v3 cached prefix", ulid_variants.v3_suffix_cached_prefix),
            ("v4 suffix + join", ulid_variants.v4_suffix_join),
            ("probe local read", ulid_variants.probe_local_read),
            ("probe local next", ulid_variants.probe_local_next),
        ]
    for name, target in cases:
        if name.startswith(("current", "v", "w", "x")):
            check(target)
        target()
        for threads, calls in ((1, 200_000), (16, 100_000)):
            best, median, aggregate = run(target, calls, threads, 5)
            print(f"{name:17} threads={threads:2}  latency/call best {best:6.0f} ns  median {median:6.0f} ns"
                  f"  | aggregate {aggregate:6.0f} ns/call")


main()
