"""
Integration tests - after a load, a borrower builds a borrowed spell without its owner building it first (#580).

A load binds a Book's spells before it lends, so a spell that needs a borrowed dependency always waits for its check
after a load, and whoever melds first runs it. Both load drivers.
"""
from pathlib import Path

import pytest

from tests._linked_roots_support import spell_id_of
from tests.integration.melder.crystallizer.test_restore_link_policies_integration import (
    _activate,
    _book,
    _saved_and_loaded,
    cache_root,
    parallel,
    reset_world_singletons,
)


class Part:
    """What the lender borrows."""


class Press:
    """The lender's spell. It needs a `Part`."""

    def __init__(self, part: Part) -> None:
        """Keep the part, which is somebody else's to end."""
        self._cleaned = False
        self.part = part

    def cleanup(self) -> None:
        """Let go of the borrowed part. It can run twice."""
        if self._cleaned:
            return
        del self.part
        self._cleaned = True


@pytest.mark.parametrize("existence", ["unique", "many"])
def test_the_borrower_melds_first_after_a_load(cache_root: Path, parallel: bool, existence: str) -> None:
    """The load's order is the one that failed: the lender's spell is bound before the loan it needs."""
    crystallizer = _activate(parallel)
    books = {"parts": _book(), "machines": _book(), "borrower": _book()}
    world = {name: book.conjure(dynamic=True, name=name) for name, book in books.items()}
    world["parts"].bind(spell=Part, existence="unique", permissions="create")
    machines = world["machines"]
    machines.link(world["parts"])
    machines.add_spell_to_contract(spell_id=spell_id_of(world["parts"], "Part"), conduit=world["parts"])
    machines.bind(spell=Press, existence=existence, permissions="create")
    world["borrower"].link(machines)
    world["borrower"].add_spell_to_contract(spell_id=spell_id_of(machines, "Press"), conduit=machines)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert type(loaded["borrower"].meld(spell=Press).part) is Part
    assert type(loaded["machines"].meld(spell=Press).part) is Part
