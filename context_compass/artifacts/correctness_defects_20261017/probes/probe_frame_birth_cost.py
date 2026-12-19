"""Measure a frame birth, a lookup and the plane's FRAME_CREATE admission alone (scratch probe, not committed)."""
import statistics
import sys
import time

from melder.aether.aether import Aether
from melder.aether.aetheric_mediator.identity import Identity
from melder.aether.aetheric_mediator.transaction_type import TransactionType


def per_call_us(samples_ns: list) -> str:
    """Render the median and p90 of nanosecond samples as microseconds."""
    ordered = sorted(samples_ns)
    return "median {0:.1f} us, p90 {1:.1f} us, n={2}".format(
        statistics.median(ordered) / 1000.0, ordered[int(len(ordered) * 0.9)] / 1000.0, len(ordered))


aether = Aether()
mediator = aether._aetheric_mediator
births: list = []
for index in range(300):
    start = time.perf_counter_ns()
    aether._ensure_frame("birth_{0}".format(index))
    births.append(time.perf_counter_ns() - start)
lookups: list = []
for index in range(300):
    start = time.perf_counter_ns()
    aether._ensure_frame("birth_{0}".format(index))
    lookups.append(time.perf_counter_ns() - start)
plane: list = []
identity = Identity(kind="aether", identity_id="probe", label="probe")
for index in range(300):
    start = time.perf_counter_ns()
    session = mediator.begin(transaction_type=TransactionType.FRAME_CREATE, submitter=identity,
                             metadata={"frame_name": "plane_only_{0}".format(index)})
    session.leave()
    mediator.commit(session)
    plane.append(time.perf_counter_ns() - start)
identity.cleanup()
print("frame birth (claim + seal + AethericFrame + insert):", per_call_us(births[20:]))
print("lookup of an existing frame (no claim):", per_call_us(lookups[20:]))
print("plane FRAME_CREATE begin+leave+commit alone:", per_call_us(plane[20:]))
aether.cleanup()
