"""How often the naive probe-then-bind (check_if_bound, then bind, no shared window) meets SpellIdCollisionError
when eight threads race on one Book, against ensure_bound, which shares the window. Scratch probe, not a test."""
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError


def run(mode: str, rounds: int) -> int:
    collided_rounds = 0
    for n in range(rounds):
        Aether._reset_singleton_for_tests()
        aether = Aether()
        Spellbook._aether = aether
        Conduit._aether = aether
        book = Spellbook()
        target = type(f"Raced{n}", (), {})
        barrier = threading.Barrier(8)

        def naive() -> str:
            barrier.wait(timeout=30)
            if book.check_if_bound(target):
                return "found"
            try:
                book.bind(spell=target, existence=Existence.many, permissions="create")
                return "bound"
            except SpellIdCollisionError:
                return "collided"

        def ensured() -> str:
            barrier.wait(timeout=30)
            return "bound" if book.ensure_bound(spell=target, existence=Existence.many)[1] else "found"

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = [f.result(timeout=60) for f in [pool.submit(naive if mode == "naive" else ensured)
                                                       for _ in range(8)]]
        collided_rounds += "collided" in outcomes
        assert outcomes.count("bound") == 1, outcomes
    return collided_rounds


print(sys.version.split()[0], "gil_enabled=", sys._is_gil_enabled())
print("naive probe-then-bind: rounds with a collision", run("naive", 50), "of 50")
print("ensure_bound: rounds with a collision", run("ensure", 50), "of 50")
