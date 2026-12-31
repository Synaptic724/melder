"""
Component: an unlink of an index beside its lender handing a new version of it to the borrower (GitHub #623).

The lender records the loan on the link, then gives the borrower its copy. It did that after its change-control
transaction had ended, so nothing ordered it against an unlink: an unlink in between found a loan and no copy, raised
`RuntimeError`, and the borrower kept a copy of what it had unlinked. The hand-over is inside the transaction now, and
the unlink waits for it. These tests run the unlink from inside the hand-over.
"""
import threading
from collections.abc import Iterator
from typing import Optional

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from tests._linked_roots_support import World, spell_id_of
from tests._threads_beside_changes_support import Threads, reset_aether

UNLINKS = ["its own change", "inside a link change"]


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


class Shared:
    """A lender of `Thing` and a root that borrows its SpellIndex."""

    def __init__(self, frame: str) -> None:
        """
        Make the two roots, link them and lend the index.

        Args:
            frame: The world's frame name.
        """
        self.world: World = World(frame)
        self.lender: Conduit = self.world.root(
            "lender", {"spell": self.world.make("Thing", version=1), "existence": "unique", "permissions": "create"},
        )
        self.borrower: Conduit = self.world.root("borrower")
        self.borrower.link(self.lender)
        self.index: SpellIndex = self.lender.get_spell_by_spell_id(spell_id_of(self.lender, "Thing")).spell_index
        self.borrower.add_index_to_contract(index=self.index, conduit=self.lender)

    def next_version(self) -> str:
        """Bind a second version onto the shared index, not active, and return its spell_id."""
        return self.lender.bind_inactive(
            spell=self.world.make("Thing", version=2), spell_index=self.index, existence="unique",
            permissions="create",
        )

    def unlink(self, how: str) -> None:
        """
        Give the index back.

        Args:
            how: "its own change", or inside a link change that the borrower opens.
        """
        if how == "its own change":
            self.borrower.remove_index_from_contract(index_id=self.index.id, conduit=self.lender)
            return
        with self.borrower.transaction("link", conduits=[self.borrower, self.lender]):
            self.borrower.remove_index_from_contract(index_id=self.index.id, conduit=self.lender)

    def assert_holds_nothing_of(self, version: str) -> None:
        """
        Check that nothing of the lender's is left at the borrower, the given version included.

        Args:
            version: The version that was being handed over.
        """
        assert self.borrower.find_contracted_spell(version) is None
        assert (self.borrower.get_all_spells_in_contracts(validate=False) or {}).get(self.lender.id, []) == []
        self.lender.notch_spell(spell_index=self.index, spell_id=version)
        with pytest.raises(KeyError):
            self.borrower.meld("Thing")


class UnlinkDuringHandOver:
    """
    Run an unlink on a thread of its own just before the borrower is given its next copy.

    The unlink gets a second to end. The copy is given after it, whether it has ended or still waits.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch, threads: Threads, shared: Shared, how: str) -> None:
        """
        Watch for the next copy that any ward gives.

        Args:
            monkeypatch: Replaces the ward's method for one call.
            threads: Run and end the unlink.
            shared: The lender and the borrower.
            how: How the borrower unlinks (`Shared.unlink`).
        """
        self.thread: Optional[threading.Thread] = None
        self.still_waiting: Optional[bool] = None
        give_copy = ConduitWard._give_copy

        def give_copy_after_an_unlink(ward: ConduitWard, book: Spellbook, spell: Spell) -> None:
            """Start the unlink, give it a second, then give the copy."""
            monkeypatch.setattr(ConduitWard, "_give_copy", give_copy)
            self.thread = threads.start(lambda: shared.unlink(how), "the unlink")
            self.thread.join(1.0)
            self.still_waiting = self.thread.is_alive()
            give_copy(ward, book, spell)

        monkeypatch.setattr(ConduitWard, "_give_copy", give_copy_after_an_unlink)


@pytest.mark.parametrize("how", UNLINKS)
def test_an_unlink_during_a_new_versions_hand_over_waits_and_leaves_no_copy(
        monkeypatch: pytest.MonkeyPatch, how: str,
) -> None:
    """A parked bind hands its version over before an unlink can run."""
    shared = Shared(f"unlink-beside-a-bind-{UNLINKS.index(how)}")

    with Threads() as threads:
        hand_over = UnlinkDuringHandOver(monkeypatch, threads, shared, how)
        version = shared.next_version()

    assert hand_over.still_waiting is True
    shared.assert_holds_nothing_of(version)


@pytest.mark.parametrize("how", UNLINKS)
def test_an_unlink_during_an_index_moves_hand_over_waits_and_leaves_no_copy(
        monkeypatch: pytest.MonkeyPatch, how: str,
) -> None:
    """A version moved into the index is handed over before an unlink can run."""
    shared = Shared(f"unlink-beside-a-move-{UNLINKS.index(how)}")
    version = shared.next_version()
    shared.lender.remove_from_spell_index(spell_id=version, source_index=shared.index)

    with Threads() as threads:
        hand_over = UnlinkDuringHandOver(monkeypatch, threads, shared, how)
        shared.lender.add_to_spell_index(spell_id=version, target_index=shared.index)

    assert hand_over.still_waiting is True
    shared.assert_holds_nothing_of(version)


def test_a_new_version_reaches_the_borrower_and_a_later_unlink_takes_it_back() -> None:
    """Without a race, the hand-over lends the version as before, and the unlink takes everything."""
    shared = Shared("hand-over-then-unlink")

    version = shared.next_version()
    assert shared.borrower.find_contracted_spell(version) is not None
    shared.unlink("its own change")

    shared.assert_holds_nothing_of(version)
