"""
Component tests: a transfer moves or ends an index link also when none of the index's versions is lent (GitHub #607).

`smith` owns `Tool`; `w` follows its index but holds no version, since the active one is `read` and the link asked for
`create`. The new owner's next version that may be lent reaches `w` only when the link moved with the index.
"""
from collections.abc import Iterator
from typing import Any

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.spellbook.bind.spell_index import SpellIndex
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Held:
    """An owner whose `Tool` index a borrower follows with no version on loan."""

    def __init__(self, frame: str, heir_policy: Policies = Policies.default) -> None:
        """
        Make the roots, link the borrower and leave the link without a version.

        Args:
            frame: The world's frame name.
            heir_policy: The new owner's link policy.
        """
        self.world: World = World(frame)
        self.smith: Conduit = self.world.root(
            "smith", {"spell": self.world.make("Tool", version=1), "existence": "unique", "permissions": "create"},
        )
        self.heir: Conduit = self.world.root("heir")
        self.heir.set_new_policy(heir_policy.name)
        self.w: Conduit = self.world.root("w")
        self.w.link(self.smith)
        first = spell_id_of(self.smith, "Tool")
        self.index: SpellIndex = self.smith.get_spell_by_spell_id(first).spell_index
        self.w.add_index_to_contract(index=self.index, conduit=self.smith)
        second = self.add(self.smith, 2, permissions="read")
        self.smith.notch_spell(spell_index=self.index, spell_id=second)
        self.smith.cleanup_spell(spell_id=first)

    def add(self, owner: Conduit, number: int, *, permissions: str = "create") -> str:
        """
        Bind a version of `Tool` into the index, in the owner's Book.

        Args:
            owner: Who owns the index now.
            number: The version's number.
            permissions: Its permission.

        Returns:
            str: The spell_id.
        """
        return owner.bind_inactive(
            spell=self.world.make("Tool", version=number), spell_index=self.index, existence="unique",
            permissions=permissions,
        )

    def newer(self, owner: Conduit) -> None:
        """Have the owner notch to a version that may be lent."""
        owner.notch_spell(spell_index=self.index, spell_id=self.add(owner, 3))

    def transfer(self, *, keep_loans: bool) -> None:
        """Transfer the index from `smith` to `heir`."""
        self.smith.transfer_spell_ownership(spell=self.index, target_conduit=self.heir,
                                            force_unshare=not keep_loans)

    def sees(self) -> int:
        """Return the version that `w` melds."""
        return type(self.w.meld("Tool")).version


def test_the_link_holds_no_version() -> None:
    """The starting point: `w` follows the index and has nothing of it."""
    held = Held("start")

    with pytest.raises(KeyError):
        held.sees()


def test_a_kept_transfer_moves_the_link_so_the_new_owner_reaches_the_borrower() -> None:
    """The heir's next lendable version reaches `w`."""
    held = Held("kept")

    held.transfer(keep_loans=True)
    held.newer(held.heir)

    assert held.sees() == 3


def test_a_transfer_that_ends_loans_ends_the_link_too() -> None:
    """Given back to `smith`, the index reaches `w` no more."""
    held = Held("ended")

    held.transfer(keep_loans=False)
    held.heir.transfer_spell_ownership(spell=held.index, target_conduit=held.smith)
    held.newer(held.smith)

    with pytest.raises(KeyError):
        held.sees()


def test_a_kept_transfer_the_new_owner_cant_serve_is_refused_and_changes_nothing() -> None:
    """A new owner that takes no link refuses, and the link stays with `smith`."""
    held = Held("refused", Policies.outbound_only)

    with pytest.raises(RuntimeError, match="can't lend"):
        held.transfer(keep_loans=True)
    held.newer(held.smith)

    assert held.sees() == 3


def test_a_failed_transfer_puts_the_link_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """After the failure the link follows `smith` again."""
    held = Held("failed")

    def fails(transfer: TransferOfOwnership, *taken: Any) -> None:
        """Fail after the loans have moved."""
        raise RuntimeError("stopped after the move")

    monkeypatch.setattr(TransferOfOwnership, "_lend_cluster_shares", fails)
    with pytest.raises(RuntimeError, match="stopped after the move"):
        held.transfer(keep_loans=True)
    held.newer(held.smith)

    assert held.sees() == 3
