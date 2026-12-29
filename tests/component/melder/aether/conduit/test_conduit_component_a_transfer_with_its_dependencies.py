"""
Component: a transfer that takes the dependencies along (GitHub #546).

Each dependency moves with a transfer of its own, and the undo of the outer one can't take that back. Until then, the
transfer looked up who is concerned only after they had moved. That look goes over every root of the frame. When it
failed, the spell went back to its old owner, its dependencies stayed with the new one, and nothing said so.
"""
from typing import Any, Iterator, List, Set

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._threads_beside_changes_support import Threads, ends_at, new_book, reset_aether


class First:
    """A dependency of `Both`."""


class Second:
    """The other dependency of `Both`."""


class Both:
    """The spell that is transferred."""

    def __init__(self, first: First, second: Second) -> None:
        """
        Keep the two injected parts.

        Args:
            first: The first dependency.
            second: The second dependency.
        """
        self.first = first
        self.second = second


class World:
    """An owner of `Both` and its two dependencies, a target that is linked to it, and a root that isn't."""

    def __init__(self, frame: str, existence: str = "many") -> None:
        """
        Build the roots.

        Args:
            frame: The frame's name.
            existence: How long the objects of all three classes live.
        """
        book = new_book(frame)
        for cls in (First, Second, Both):
            self.spell_id: str = book.bind(spell=cls, existence=existence, permissions="create")
        self.owner: Conduit = book.conjure(dynamic=True, name="owner")
        self.target: Conduit = new_book(frame).conjure(dynamic=True, name="target")
        self.stranger: Conduit = new_book(frame).conjure(dynamic=True, name="stranger")
        self.owner.link(self.target)
        self.owner.meld("Both")

    def transfer(self) -> None:
        """Transfer `Both` to the target, together with what it depends on."""
        self.owner.transfer_spell_ownership(
            spell=self.spell_id, target_conduit=self.target, include_dependencies=True,
        )


def spells_of(conduit: Conduit) -> List[str]:
    """
    Name the spells that a root owns.

    Args:
        conduit: The root.

    Returns:
        List[str]: The classes' names, sorted.
    """
    return sorted(spell.spell.__name__ for spell in conduit._spellbook._spells.values())


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Give each test an Aether of its own."""
    reset_aether()
    yield
    reset_aether()


def test_a_failed_transfer_left_the_dependencies_with_the_new_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    """The look at who is concerned fails, so all three are with the old owner, which builds them as before."""
    world = World("goes-back-with-its-dependencies")
    look = TransferOfOwnership._collect_impacted_conduit_ids

    def fail(self: TransferOfOwnership, **found: Any) -> Set[str]:
        """Fail for the transfer of `Both`, and look as always for those of its dependencies."""
        if self.include_dependencies:
            raise RuntimeError("forced: nobody can say who is concerned")
        return look(self, **found)

    monkeypatch.setattr(TransferOfOwnership, "_collect_impacted_conduit_ids", fail)
    with pytest.raises(RuntimeError, match="forced: nobody can say who is concerned") as raised:
        world.transfer()

    assert spells_of(world.owner) == ["Both", "First", "Second"]
    assert spells_of(world.target) == []
    assert getattr(raised.value, "__notes__", []) == [], "nothing is left to repair"
    assert isinstance(world.owner.meld("Both"), Both)


def test_a_root_that_ended_at_the_last_step_left_the_dependencies_with_the_new_owner(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """This is how a program met it (GitHub #545). Now the transfer goes through, and all three have moved."""
    world = World("moves-with-its-dependencies")
    stranger = world.stranger
    ended = ends_at(
        monkeypatch, TransferOfOwnership, "_conduit_has_impacted_lineage", "_collect_impacted_conduit_ids", stranger,
        about=stranger,
    )

    world.transfer()

    assert ended == ["stranger"]
    assert spells_of(world.owner) == []
    assert spells_of(world.target) == ["Both", "First", "Second"]
    assert isinstance(world.target.meld("Both"), Both)


@pytest.mark.parametrize("existence", ["many", "unique"])
@pytest.mark.parametrize("moved_before", [0, 1, 2])
def test_a_meld_beside_the_moving_dependencies_leaves_nothing_behind(
        moved_before: int, existence: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    A second thread melds the spell at the new owner while its dependencies move.

    The guide says to hold such a meld back, and it can raise for a dependency that hasn't come yet. Once the transfer
    is through, the new owner builds the spell all the same, without a check of the whole Spellbook.
    """
    world = World("meld-beside-the-move", existence)
    move = TransferOfOwnership.execute
    moved: List[object] = []

    def early() -> None:
        """Meld at the new owner. It may lack a dependency, and nothing else may go wrong."""
        try:
            world.target.meld("Both")
        except UnresolvedInputError:
            pass

    def execute(self: TransferOfOwnership) -> None:
        """Move as always. Before or after one of the dependencies, the other thread melds."""
        if self.include_dependencies:
            move(self)
            return
        if len(moved) == moved_before:
            with Threads() as threads:
                threads.start(early)
        move(self)
        moved.append(self.spell)
        if len(moved) == moved_before == 2:
            with Threads() as threads:
                threads.start(early)

    monkeypatch.setattr(TransferOfOwnership, "execute", execute)
    world.transfer()

    assert len(moved) == 2
    assert isinstance(world.target.meld("Both"), Both)
    assert isinstance(world.target.meld("Both"), Both), "and it stays that way"
