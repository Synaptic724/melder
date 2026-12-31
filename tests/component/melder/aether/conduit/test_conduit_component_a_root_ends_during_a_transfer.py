"""
Component: another root ends on a second thread, in the middle of a transfer (GitHub #545).

Until then, the transfer went through the owner's links and the frame's roots while they changed. So it could raise an
internal error, or let another borrower keep its share with the old owner, without a word.

The world: one dynamic frame with an owner of one spell, two borrowers and a target. The neighbor is linked to the
owner and has borrowed nothing, and the stranger isn't linked at all. Each test holds the transfer at one point until
the other root has ended on a thread of its own, so nothing here depends on luck.
"""
from typing import Dict, Iterator, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident import Incident
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.conduit.conduit_ward.contract.contract import Contract
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from tests._threads_beside_changes_support import Threads, ends_at, reset_aether


class Shared:
    """The spell that is lent and transferred."""


class World:
    """An owner of one spell, its borrowers, a target, a linked neighbor and a stranger, each with a Book of its own."""

    def __init__(self, frame: str, borrowers: Tuple[str, ...] = ("first", "second")) -> None:
        """
        Build the roots, and lend the spell to the borrowers.

        Args:
            frame: The frame's name.
            borrowers: The names of those that borrow the spell.
        """
        self.frame: str = frame
        self.roots: Dict[str, Conduit] = {}
        book = self._book()
        self.spell_id: str = book.bind(spell=Shared, existence="unique", permissions="create")
        self.owner: Conduit = book.conjure(dynamic=True, name="owner")
        # The neighbor's link comes first, so a walk over the owner's links meets it before the borrowers.
        self.owner.link(self._root("neighbor"))
        self.borrowers: Tuple[str, ...] = borrowers
        for name in borrowers:
            borrower = self._root(name)
            self.owner.link(borrower)
            borrower.add_spell_to_contract(spell_id=self.spell_id, conduit=self.owner)
        self.target: Conduit = self._root("target")
        self.owner.link(self.target)
        self._root("stranger")
        self.built: object = self.owner.meld("Shared")

    def _book(self) -> Spellbook:
        """
        Make an empty Book whose configuration is final, as an active Crystallizer asks for.

        Returns:
            Spellbook: The Book.
        """
        return Spellbook(
            aetheric_frame=self.frame, configuration=SpellbookConfiguration(self.frame).with_defaults().finalize(),
        )

    def _root(self, name: str) -> Conduit:
        """
        Conjure one more root, and remember it by its name.

        Args:
            name: The root's name.

        Returns:
            Conduit: The root.
        """
        self.roots[name] = self._book().conjure(dynamic=True, name=name)
        return self.roots[name]

    def transfer(self) -> None:
        """Transfer the spell to the target, with the options that the call has by itself."""
        self.owner.transfer_spell_ownership(spell=self.spell_id, target_conduit=self.target)

    def incidents(self) -> List[Incident]:
        """
        List the incidents of failed transfers in this frame.

        Returns:
            List[Incident]: The incidents.
        """
        return Aether()._get_incident_manager(self.frame).list_incidents(kind="ownership_transfer_failed")

    def has_moved(self) -> None:
        """Check that the target has the spell with its object, and that nobody else can meld it any more."""
        assert self.target.meld("Shared") is self.built
        living = [self.owner] + [self.roots[name] for name in self.borrowers if not self.roots[name].cleaned]
        for root in living:
            with pytest.raises(KeyError, match="No spell found"):
                root.meld("Shared")
        assert self.incidents() == []


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Give each test an Aether of its own."""
    reset_aether()
    yield
    reset_aether()


@pytest.mark.parametrize("name", ["neighbor", "second"])
def test_a_transfer_raised_because_a_root_ended_while_it_looked_for_the_borrowers(
        name: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It raised "dictionary changed size during iteration", before anything had changed. Now it goes through."""
    world = World("ends-while-it-looks")
    ended = ends_at(monkeypatch, Contract, "_get_peer", "_enumerate_borrowers", world.roots[name])

    world.transfer()

    assert ended == [name]
    world.has_moved()


@pytest.mark.parametrize(("name", "borrowers"), [
    ("neighbor", ("first",)), ("neighbor", ("first", "second")), ("second", ("first", "second")),
])
def test_a_borrower_kept_its_share_because_another_root_ended(
        name: str, borrowers: Tuple[str, ...], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    The walk that takes the shares away broke off when a linked root ended, and the last borrower wasn't reached.

    It went on melding the spell from the old owner, which didn't own it any more. Once the new owner had changed
    something, those melds raised an internal error.
    """
    world = World("ends-while-it-takes", borrowers)
    ended = ends_at(monkeypatch, Contract, "_check_if_exists", "_unshare_everywhere", world.roots[name])

    world.transfer()

    assert ended == [name]
    world.has_moved()


@pytest.mark.parametrize("name", ["neighbor", "second", "stranger"])
def test_a_transfer_was_taken_back_because_a_root_ended_at_its_last_step(
        name: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The last step looks at every root of the frame, also at one that isn't linked. An ended one has no Book."""
    world = World("ends-at-the-last-step")
    ended = ends_at(
        monkeypatch, TransferOfOwnership, "_conduit_has_impacted_lineage", "_collect_impacted_conduit_ids",
        world.roots[name], about=world.roots[name],
    )

    world.transfer()

    assert ended == [name]
    world.has_moved()


def test_a_root_that_ends_right_before_the_marks_leaves_no_state_behind(monkeypatch: pytest.MonkeyPatch) -> None:
    """It was looked up as concerned, and it's gone when its mark is due. A mark would bring its state back for good."""
    world = World("ends-before-the-marks")
    neighbor = world.roots["neighbor"]
    neighbor_id = neighbor.id
    ended = ends_at(monkeypatch, TransferOfOwnership, "_gate_transfer_impacts", "execute", neighbor)

    world.transfer()

    assert ended == ["neighbor"]
    world.has_moved()
    states = world.target._spellbook._spell_system_states
    assert states.get_conduit_resolution_state(neighbor_id) is None


def test_a_transfer_that_had_gone_through_raised_while_it_wrote_its_records(monkeypatch: pytest.MonkeyPatch) -> None:
    """With the Crystallizer on, the transfer records each link that is left, and one of them had just ended."""
    Aether().crystallizer.activate(
        CrystallizerConfiguration().with_defaults().with_auto_flush_checkpoints(False).activate()
    )
    world = World("ends-while-it-records")
    neighbor = world.roots["neighbor"]
    link = world.owner._conduit_ward._find_contract(neighbor)
    ended = ends_at(monkeypatch, ConduitWard, "_emit_contract_record", "execute", neighbor, about=link)

    world.transfer()

    assert ended == ["neighbor"]
    world.has_moved()


def test_an_incident_stayed_open_for_a_borrower_that_had_ended(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    A transfer failed, and one of its borrowers had ended after its share was taken.

    The undo counted that share as owed, and the incident could never close. Now nothing is owed to a root that is gone,
    and the other borrower has its share again.
    """
    world = World("ends-before-the-undo")

    def fail(self: TransferOfOwnership, **marks: object) -> None:
        """End the first borrower on a thread of its own, and fail in place of the last step."""
        with Threads() as threads:
            threads.start(world.roots["first"].cleanup)
        raise RuntimeError("forced: the last step fails")

    monkeypatch.setattr(TransferOfOwnership, "_gate_transfer_impacts", fail)
    with pytest.raises(RuntimeError, match="forced: the last step fails") as raised:
        world.transfer()

    assert getattr(raised.value, "__notes__", []) == [], "nothing is left to repair"
    assert world.owner.meld("Shared") is world.built
    assert world.roots["second"].meld("Shared") is world.built
    [incident] = world.incidents()
    assert incident.details["rollback_failures"] == [] and incident.details["left_in_target"] == []
    world.owner.validate_resolution()
    assert incident.status is IncidentStatus.resolved
