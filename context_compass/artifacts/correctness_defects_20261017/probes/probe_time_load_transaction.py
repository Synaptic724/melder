"""
Timing probe (GitHub #209, C17): what the C17 load transaction costs a checkpoint load.

Records one world of eight frames, then alternates loads with the plane transaction (`_held_plane_claim`, as the
working tree has it) and without it (a no-op in its place), each on a freshly rebooted world, and prints the medians.
"""
import pathlib
import statistics
import sys
import time
from contextlib import contextmanager
from typing import Iterator, List

REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests" / "integration" / "melder" / "crystallizer"))

from melder.crystallizer.crystal_loader_system.crystal_loader_system import CrystalLoaderSystem
from test_load_plane_claims_integration import (  # the C17 tests' own world builders and fixtures
    _activate_crystallizer,
    _install_regime,
    _rebooted,
    _record,
    _tenant,
    cache_root,
    reset_world_singletons,
)


@contextmanager
def _no_plane_claim(self: CrystalLoaderSystem, *arguments: object, **keywords: object) -> Iterator[None]:
    """Stand-in for `_held_plane_claim` that claims nothing."""
    yield


def test_time_load_with_and_without_the_plane_transaction(cache_root: pathlib.Path) -> None:
    """Time 60 loads each way, interleaved, and print medians, quartiles and the difference."""
    _install_regime(False)
    crystallizer = _activate_crystallizer()
    for index in range(8):
        _tenant("tenant_{0}".format(index), "root_{0}".format(index))
    checkpoint_id = _record(crystallizer)
    original = CrystalLoaderSystem._held_plane_claim
    timings = {"with": [], "without": []}
    try:
        for round_index in range(61):
            for mode in ("with", "without"):
                CrystalLoaderSystem._held_plane_claim = original if mode == "with" else _no_plane_claim
                rebooted = _rebooted(checkpoint_id)
                started = time.perf_counter()
                report = rebooted.load_checkpoint(checkpoint_id)
                elapsed = time.perf_counter() - started
                assert report["status"] == "complete", report["status"]
                if round_index > 0:
                    timings[mode].append(elapsed)
    finally:
        CrystalLoaderSystem._held_plane_claim = original
    with_median = statistics.median(timings["with"]) * 1000.0
    without_median = statistics.median(timings["without"]) * 1000.0
    print("\nloads per mode: {0} (first round dropped as warm-up)".format(len(timings["with"])))
    print("median load, with the load transaction:    {0:.3f} ms".format(with_median))
    print("median load, without the load transaction: {0:.3f} ms".format(without_median))
    for mode in ("with", "without"):
        quartiles = statistics.quantiles(timings[mode], n=4)
        print("  {0} the load transaction: quartiles {1:.3f} / {2:.3f} / {3:.3f} ms".format(
            mode, quartiles[0] * 1000.0, quartiles[1] * 1000.0, quartiles[2] * 1000.0))
    print("difference: {0:+.1f} us ({1:+.2f}%)".format(
        (with_median - without_median) * 1000.0, (with_median - without_median) / without_median * 100.0))
