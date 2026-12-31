"""
Integration: threads that each bind, lend, meld and clean up a definition of their own don't disturb each other.

The script from the report of GitHub #391, short enough for the suite. Eight threads work on one root, and no thread
touches another thread's definition. Until 0.2.8350 about one run in ten failed at this length, and three in four with
ten times the rounds: a check on one thread went over a copy of the Book's spells while another thread took one of them
apart. The tests that put the cleanup at exactly that moment, and fail every time without the fix, are in
`tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_beside_running_checks.py`.
"""
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Iterator, List

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._codegen_system_support import reset_runtime_singletons


class Seed:
    """The definition that the lender is conjured with. It stays lent, so the contract is never empty."""


class Other:
    """The definition that the borrower is conjured with."""


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate the test behind fresh singletons."""
    reset_runtime_singletons()
    yield
    reset_runtime_singletons()


def _root(definition: type, name: str) -> Conduit:
    """
    Conjure a root with one definition, in the dynamic frame "threads" with caching off.

    Args:
        definition: The class to bind first.
        name: The root's name.

    Returns:
        Conduit: The root.
    """
    book = Spellbook(aetheric_frame="threads")
    if definition is Seed:
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
    book.bind(spell=definition, existence=Existence.many, spellframe="thing", binding_name=name)
    return book.conjure(name=name)


@pytest.mark.parametrize("lends", [False, True])
def test_threads_with_a_definition_each_dont_disturb_each_other(lends: bool) -> None:
    """Each thread binds a class, lends it when asked to, melds it with an override, and cleans it up again."""
    threads, rounds = 8, 40
    lender = _root(Seed, "lender")
    borrower = _root(Other, "borrower")
    scope = lender.create_lesser_conduit(name="scope")
    borrower.link(lender)
    seed = lender.get_spell_by_spell_id(lender.find_spell_id("thing", "", "lender"), "threads")
    borrower.add_spell_to_contract(spell=seed, conduit=lender, aetheric_frame="threads")
    start = threading.Barrier(threads, timeout=30)

    def work(number: int) -> int:
        """
        Do the rounds of one thread.

        Args:
            number: The thread's number, which its definitions are named after.

        Returns:
            int: How many rounds went through.
        """
        start.wait()
        for turn in range(rounds):
            name = f"t{number}-{turn}"

            class Thing:
                """A class of its own for each registration. It takes any name."""

                identity = name

                def __init__(self, **values: object) -> None:
                    """Keep what the meld overrides."""
                    self.values = values

            spell_id = lender.bind(spell=Thing, existence=Existence.many, spellframe="thing", binding_name=name)
            spell = lender.get_spell_by_spell_id(spell_id, "threads")
            if lends:
                borrower.add_spell_to_contract(spell=spell, conduit=lender, aetheric_frame="threads")
            made = scope.meld(spellframe="thing", binding_name=name, override={"marker": name})
            assert made.values == {"marker": name}
            if lends:
                with borrower.transaction("link", conduits=[borrower, lender]):
                    borrower.remove_spell_from_contract(spell=spell, conduit=lender, aetheric_frame="threads")
            lender.cleanup_spell(spell=spell)
        return rounds

    with ThreadPoolExecutor(max_workers=threads) as pool:
        working = [pool.submit(work, number) for number in range(threads)]
        failures: List[str] = [
            f"{type(error).__name__}: {error}"[:300]
            for error in (each.exception(timeout=120) for each in working)
            if error is not None
        ]

    assert failures == []
