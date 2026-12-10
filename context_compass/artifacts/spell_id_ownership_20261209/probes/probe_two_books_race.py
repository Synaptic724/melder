"""Can two Books register one object at the same moment? Two conjured dynamic Books race to register the same fresh
class each round, the threads released together by a barrier. A round where both calls register it leaves one
spell_id owned by two Books - the duplicate the guard exists to refuse. Scratch probe, not a test.

Usage: python probe_two_books_race.py <repo root> <rounds>
"""
import collections
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, sys.argv[1])

from melder.aether.aether import Aether  # imported after the repo root is put on sys.path
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration

ROUNDS = int(sys.argv[2])


def fresh_aether(process_wide: bool) -> None:
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(process_wide)
    aether._configuration = configuration


def book(frame: str) -> Spellbook:
    configuration = SpellbookConfiguration(frame)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def attempt(target_book: Spellbook, target: type, mode: str, binding_name: str, barrier: threading.Barrier) -> str:
    barrier.wait(timeout=30)
    try:
        if mode == "bind":
            target_book.bind(spell=target, existence=Existence.many, permissions="create", binding_name=binding_name)
            return "registered"
        _, bound = target_book.ensure_bound(spell=target, existence=Existence.many, permissions="create",
                                            binding_name=binding_name)
        return "registered" if bound else "found"
    except SpellIdCollisionError:
        return "collision"
    except RuntimeError as error:  # name any other refusal bind raises
        return f"{type(error).__name__}: {str(error)[:70]}"


def run(label: str, frames: tuple, mode: str, names: tuple, process_wide: bool = True) -> None:
    fresh_aether(process_wide)
    book_a, book_b = book(frames[0]), book(frames[1])
    book_a.conjure(dynamic=True, name="root_a")
    book_b.conjure(dynamic=True, name="root_b")
    tally = collections.Counter()
    duplicates_confirmed = 0
    for n in range(ROUNDS):
        target = type(f"Shared{n}", (), {"__module__": __name__})
        barrier = threading.Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            fa = pool.submit(attempt, book_a, target, mode, names[0], barrier)
            fb = pool.submit(attempt, book_b, target, mode, names[1], barrier)
            outcome = tuple(sorted((fa.result(timeout=60), fb.result(timeout=60))))
        tally[outcome] += 1
        if outcome == ("registered", "registered"):
            spell_id = book_a.registered_spell_id(target)
            if (spell_id is not None and book_a.find_spell_by_spell_id(spell_id) is not None
                    and book_b.find_spell_by_spell_id(spell_id) is not None):
                duplicates_confirmed += 1
    print(f"{label}: {dict(tally)} | both Books own the spell_id in {duplicates_confirmed} of {ROUNDS} rounds")


print(sys.version.split()[0], "gil_enabled=", sys._is_gil_enabled(), "rounds per case", ROUNDS)
run("same frame, plain bind, different binding names", ("default", "default"), "bind", ("via_a", "via_b"))
run("same frame, ensure_bound, different binding names", ("default", "default"), "ensure", ("via_a", "via_b"))
run("two frames, process-wide ids, plain bind", ("tenant_a", "tenant_b"), "bind", ("via_a", "via_b"))
run("same frame, plain bind, same binding name (control)", ("default", "default"), "bind", ("same", "same"))
