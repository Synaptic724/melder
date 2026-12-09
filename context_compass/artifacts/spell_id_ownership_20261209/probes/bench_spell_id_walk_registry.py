"""How "is this spell_id taken?" costs once the spell-id registry answers it (GitHub #361). Scratch benchmark, not a
test.
The registry-era twin of bench_spell_id_walk.py: the same worlds, the same checkpoints. One frame: Books of 5 unique
classes each are conjured one by one; at checkpoints the bind guard's registry read (`Aether._check_for_spell`, a bool
since #361) is timed for a miss (an unknown id - every new bind's case) and for a hit on the newest Book's id, and the
Book's own test (`Spellbook._spell_id_registered`, which `registered_spell_id` and the bind guard read) for a miss.
Conjure's whole-set read (`Aether._get_all_spell_ids`) is retired with the conjure preflight. Many frames: one such
Book per frame, process-wide ids, the miss timed from the first frame. Best of 5 batches, per call.
Usage: python bench_spell_id_walk_registry.py <repo root>
"""
import sys
import time

sys.path.insert(0, sys.argv[1])

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._frame_posture_test_support import apply_automatic_defaults_for_spellbook_configuration

MISSING = "f" * 64


def fresh_aether() -> Aether:
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(True)
    aether._configuration = configuration
    return aether


def conjured_book(frame: str, number: int) -> tuple:
    configuration = SpellbookConfiguration(frame)
    apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    book = Spellbook(aetheric_frame=frame, configuration=configuration)
    ids = [book.bind(spell=type(f"B{number}C{i}", (), {"__module__": "bench", "value": (number, i)}),
                     existence=Existence.many, permissions="create") for i in range(5)]
    book.conjure(dynamic=False, name=f"root_{number}")
    return book, ids


def per_call_us(call: object, repeat: int) -> float:
    best = float("inf")
    for _ in range(5):
        start = time.perf_counter_ns()
        for _ in range(repeat):
            call()
        best = min(best, (time.perf_counter_ns() - start) / repeat)
    return best / 1000.0


print(sys.version.split()[0], "gil_enabled=", sys._is_gil_enabled())
aether = fresh_aether()
newest_book = None
newest_ids: list = []
books = 0
print("one frame: conjured Books | miss us | hit (newest Book) us | Book's own test, miss us | "
      "conjure's whole-set read")
for checkpoint in (1, 10, 100, 300):
    while books < checkpoint:
        newest_book, newest_ids = conjured_book("default", books)
        books += 1
    assert aether._check_for_spell(newest_ids[-1], "default") is True
    assert aether._check_for_spell(MISSING, "default") is False
    miss = per_call_us(lambda: aether._check_for_spell(MISSING, "default"), 2000)
    hit = per_call_us(lambda: aether._check_for_spell(newest_ids[-1], "default"), 2000)
    own = per_call_us(lambda: newest_book._spell_id_registered(MISSING), 2000)
    print(f"  {books:4d} | {miss:8.3f} | {hit:8.3f} | {own:8.3f} | retired")

print("many frames, one Book each, process-wide ids: frames | miss from the first frame us | hit (last frame's id) us")
for frames in (1, 10, 50):
    aether = fresh_aether()
    last_ids: list = []
    for number in range(frames):
        _, last_ids = conjured_book(f"f{number}", number)
    assert aether._check_for_spell(last_ids[-1], "f0") is True
    miss = per_call_us(lambda: aether._check_for_spell(MISSING, "f0"), 2000)
    hit = per_call_us(lambda: aether._check_for_spell(last_ids[-1], "f0"), 2000)
    print(f"  {frames:4d} | {miss:8.3f} | {hit:8.3f}")
