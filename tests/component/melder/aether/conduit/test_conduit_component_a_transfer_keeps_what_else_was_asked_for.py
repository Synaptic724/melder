"""
Component tests: a transfer that keeps loans keeps what else had asked for a version of a borrowed index (GitHub #612).

A borrower holds a SpellIndex link and, beside it, a borrow by hand or a pulled class's part. After the transfer the
loans are at the new owner for the same reasons, so unlinking the index there takes only what the index alone brought.
"""
from collections.abc import Iterator
from typing import Any, List

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.spellbook.bind.spell_index import SpellIndex
from tests._linked_roots_support import World, pull, spell_id_of
from tests._threads_beside_changes_support import reset_aether


class Moving:
    """A lender with `Tool`, a `Machine` that takes it, an heir, and a borrower linked to the lender."""

    def __init__(self, frame: str) -> None:
        """
        Make the three roots.

        Args:
            frame: The world's frame name.
        """
        self.world: World = World(frame)
        tool = self.world.make("Tool", version=1)

        def __init__(made: Any, tool: tool) -> None:
            """Take the tool by its type."""

        self.machine: type = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine",
                                                  "__init__": __init__, "frame": frame})
        self.owner: Conduit = self.world.root(
            "owner",
            {"spell": tool, "existence": "unique", "permissions": "create"},
            {"spell": self.machine, "existence": "unique", "permissions": "create"},
        )
        self.heir: Conduit = self.world.root("heir")
        self.borrower: Conduit = self.world.root("borrower")
        self.borrower.link(self.owner)
        self.first: str = spell_id_of(self.owner, "Tool")
        self.index: SpellIndex = self.owner.get_spell_by_spell_id(self.first).spell_index

    def borrow_index(self) -> None:
        """Borrow the whole index of `Tool`."""
        self.borrower.add_index_to_contract(index=self.index, conduit=self.owner)

    def transfer(self, *, keep_loans: bool = True) -> None:
        """
        Transfer the index of `Tool` to the heir.

        Args:
            keep_loans: Whether the borrowers' loans move along.
        """
        self.owner.transfer_spell_ownership(spell=self.index, target_conduit=self.heir, force_unshare=not keep_loans)

    def unlink_index(self, lender: Conduit) -> None:
        """
        Unlink the index from whoever lends it.

        Args:
            lender: The lender.
        """
        self.borrower.remove_index_from_contract(index_id=self.index.id, conduit=lender)

    def on_loan(self, lender: Conduit) -> List[int]:
        """Return the versions of `Tool` on loan from a lender."""
        listing = self.borrower.get_all_spells_in_contracts(validate=False) or {}
        return sorted(
            spell.spell.version for _, spell in listing.get(lender.id, []) if spell.spell.__name__ == "Tool"
        )


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


@pytest.mark.parametrize("when", ["before the index link", "after the index link"])
def test_a_borrow_by_hand_moves_to_the_new_owner_with_the_link(when: str) -> None:
    """After unlinking at the heir, the borrow by hand is still there, and it can be given back there."""
    moving = Moving(f"hand-{when}".replace(" ", "-"))
    if when == "before the index link":
        pull(moving.borrower, moving.owner, "Tool")
    moving.borrow_index()
    if when == "after the index link":
        pull(moving.borrower, moving.owner, "Tool")

    moving.transfer()
    moving.unlink_index(moving.heir)

    assert moving.on_loan(moving.heir) == [1]
    assert moving.borrower.meld("Tool") is moving.heir.meld("Tool")
    with moving.borrower.transaction("link", conduits=[moving.borrower, moving.heir]):
        moving.borrower.remove_spell_from_contract(spell_id=moving.first, conduit=moving.heir)
    assert moving.on_loan(moving.heir) == []


def test_a_pulled_class_keeps_its_part_after_the_move_and_the_unlink() -> None:
    """The part stays on loan from the heir for the pulled class, and releasing the class gives it back."""
    moving = Moving("part")
    pull(moving.borrower, moving.owner, "Machine", link_dependencies=True)
    moving.borrow_index()

    moving.transfer()
    moving.unlink_index(moving.heir)

    assert moving.on_loan(moving.heir) == [1]
    assert moving.borrower.meld("Tool") is moving.heir.meld("Tool")
    with moving.borrower.transaction("link", conduits=[moving.borrower, moving.owner, moving.heir]):
        moving.borrower.remove_root_from_contracts(root_spell_id=spell_id_of(moving.owner, "Machine"))
    assert moving.on_loan(moving.heir) == []


def test_a_version_the_link_does_not_hand_over_moves_with_its_borrow_by_hand() -> None:
    """A `read` version borrowed by hand beside a `create` link is still on loan at the heir."""
    moving = Moving("read-version")
    second = moving.owner.bind_inactive(spell=moving.world.make("Tool", version=2), spell_index=moving.index,
                                        existence="unique", permissions="read")
    with moving.borrower.transaction("link", conduits=[moving.borrower, moving.owner]):
        moving.borrower.add_spell_to_contract(spell_id=second, conduit=moving.owner, permissions="read")
    moving.borrow_index()

    moving.transfer()

    assert moving.on_loan(moving.heir) == [1, 2]


def test_a_transfer_that_ends_loans_is_as_before() -> None:
    """The default takes every loan, the one by hand included."""
    moving = Moving("ended")
    pull(moving.borrower, moving.owner, "Tool")
    moving.borrow_index()

    moving.transfer(keep_loans=False)

    assert moving.on_loan(moving.heir) == []
    assert moving.on_loan(moving.owner) == []


def test_a_failed_transfer_leaves_the_loans_with_the_old_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    """Whatever had moved comes back, and the borrow by hand still survives an unlink there."""
    moving = Moving("failed")
    pull(moving.borrower, moving.owner, "Tool")
    moving.borrow_index()

    def fails(transfer: TransferOfOwnership, *taken: Any) -> None:
        """Fail after the loans have moved."""
        raise RuntimeError("stopped after the move")

    monkeypatch.setattr(TransferOfOwnership, "_take_back_cluster_shares", fails)
    with pytest.raises(RuntimeError, match="stopped after the move"):
        moving.transfer()

    assert moving.on_loan(moving.heir) == []
    moving.unlink_index(moving.owner)
    assert moving.on_loan(moving.owner) == [1]
    assert moving.borrower.meld("Tool") is moving.owner.meld("Tool")


def test_a_transfer_stopped_before_the_link_moves_takes_the_lent_reason_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """The reason was lent from the heir first; when the link can't move, that loan comes back too."""
    moving = Moving("stopped-early")
    pull(moving.borrower, moving.owner, "Tool")
    moving.borrow_index()
    link = ConduitWard._add_index_to_contract

    def fails_for_the_heir(ward: ConduitWard, **asked: Any) -> bool:
        """Refuse the move of the index link to the heir, and nothing else."""
        if asked.get("conduit") is moving.heir:
            raise RuntimeError("the heir takes no link")
        return link(ward, **asked)

    monkeypatch.setattr(ConduitWard, "_add_index_to_contract", fails_for_the_heir)
    with pytest.raises(RuntimeError, match="takes no link"):
        moving.transfer()

    assert moving.on_loan(moving.heir) == []
    assert moving.on_loan(moving.owner) == [1]
    assert moving.borrower.meld("Tool") is moving.owner.meld("Tool")
