"""
Component: after a failed ownership transfer everybody has what they had, and the call leaves no helper behind
(GitHub #475 and #490, wave 1 of #497).

Until then a transfer that failed late took the spell from its borrowers for good, for three reasons. The undo gave a
share back before the spell had its old owner again, and that was refused. Taking away the last share had removed the
link as well, and nothing made it again. And the undo registered the spell without its owner, so the registry kept the
target's Book: the incident went there, nothing was owed there, and it closed at once.

The worlds: one dynamic frame with an owner that has one spell, a borrower and a target, each a root with its own
Book. Most transfers here fail at their last step (`TransferOfOwnership._gate_transfer_impacts` raises), when
everything has moved already. The last test goes through all the steps (GitHub #514).
"""
from typing import Iterator, List, NamedTuple, Optional, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident import Incident
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward import conduit_ward as ward_module
from melder.aether.conduit.conduit_ward.transfer import transfer_of_ownership as transfer_module
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Shared:
    """The spell that is borrowed and transferred."""


class Part:
    """A spell that `Whole` is built from."""


class Whole:
    """A spell with a dependency, so that its transfer makes a second helper."""

    def __init__(self, part: Part) -> None:
        """
        Keep the injected part.

        Args:
            part: The dependency.
        """
        self.part = part


class Share(NamedTuple):
    """What one borrower has of one spell: its permission, why, for which roots, and who had made the link."""

    permission: str
    reason: str
    roots: Tuple[str, ...]
    linked_by_owner: bool


class World:
    """An owner with one bound class, a borrower and a target, as three roots of one dynamic frame."""

    def __init__(self, frame: str, bound: Tuple[type, ...] = (Shared,), existence: str = "unique") -> None:
        """
        Build the three roots.

        Args:
            frame: The frame's name.
            bound: The classes that the owner binds; the last one is transferred.
            existence: The existence they are bound with.
        """
        self.frame = frame
        self.spell_id = ""
        book = self._book()
        for cls in bound:
            self.spell_id = book.bind(spell=cls, existence=existence, permissions="create")
        self.name = bound[-1].__name__
        self.owner: Conduit = book.conjure(dynamic=True, name="owner")
        self.borrower: Conduit = self._book().conjure(dynamic=True, name="borrower")
        self.target: Conduit = self._book().conjure(dynamic=True, name="target")

    def _book(self) -> Spellbook:
        """
        Build one empty Book of the frame.

        Returns:
            Spellbook: The Book.
        """
        return Spellbook(
            aetheric_frame=self.frame, configuration=SpellbookConfiguration(self.frame).with_defaults(),
        )

    def share_of(self, borrower: Conduit) -> Optional[Share]:
        """
        Read what a conduit borrows of the owner's spell.

        Args:
            borrower: The borrowing conduit.

        Returns:
            Optional[Share]: The share, or None when there is no link or no share.
        """
        contract = borrower._conduit_ward._find_contract_by_id(self.owner._id)
        if contract is None:
            return None
        detail = contract._get_detail_map(self.owner._conduit_ward).get(self.spell_id)
        if detail is None:
            return None
        return Share(
            permission=detail.permissions.name,
            reason=detail.reason.name,
            roots=tuple(sorted(detail.sources)),
            linked_by_owner=borrower._id in self.owner._conduit_ward._initiated_index,
        )

    def fail_a_transfer(self) -> RuntimeError:
        """
        Transfer the owner's spell to the target, which the fixture makes fail, and return the error.

        Returns:
            RuntimeError: What the transfer raised.
        """
        with pytest.raises(RuntimeError, match="forced: the last step fails") as raised:
            self.owner.transfer_spell_ownership(spell=self.spell_id, target_conduit=self.target)
        return raised.value

    def incident(self) -> Incident:
        """
        Return the frame's one incident of a failed transfer.

        Returns:
            Incident: The incident.
        """
        incidents = Aether()._get_incident_manager(self.frame).list_incidents(kind="ownership_transfer_failed")
        assert len(incidents) == 1
        return incidents[0]


def _reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    _reset_world()
    yield
    _reset_world()


@pytest.fixture
def last_step_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every transfer fail at its last step, after everything has moved."""

    def _fail(self: TransferOfOwnership, **impacts: object) -> None:
        """Fail in place of the step that marks what the transfer touched."""
        raise RuntimeError("forced: the last step fails")

    monkeypatch.setattr(TransferOfOwnership, "_gate_transfer_impacts", _fail)


@pytest.mark.parametrize("linked_by", ["owner", "borrower"])
@pytest.mark.parametrize("permission", ["create", "read"])
def test_a_borrower_melds_the_same_object_again_after_a_failed_transfer(
        last_step_fails: None, linked_by: str, permission: str,
) -> None:
    """The share and the link are back as they were - permission, reason, roots and who linked - and serve again."""
    world = World("failed-transfer-borrower")
    if linked_by == "owner":
        world.owner.link(world.borrower)
    else:
        world.borrower.link(world.owner)
    world.owner.link(world.target)
    world.borrower.add_spell_to_contract(spell_id=world.spell_id, conduit=world.owner, permissions=permission)
    built = world.owner.meld(world.name)
    before = world.share_of(world.borrower)
    assert before is not None and before.permission == permission
    assert before.linked_by_owner is (linked_by == "owner")

    error = world.fail_a_transfer()

    assert world.share_of(world.borrower) == before
    assert world.borrower.meld(world.name) is built
    assert world.owner.meld(world.name) is built
    assert not [note for note in getattr(error, "__notes__", []) if "rollback was incomplete" in note]


def test_two_borrowers_both_have_their_share_again(last_step_fails: None) -> None:
    """Each borrower gets its own share back, not only the first one."""
    world = World("failed-transfer-two-borrowers")
    second = world._book().conjure(dynamic=True, name="second")
    for borrower, permission in ((world.borrower, "create"), (second, "read")):
        world.owner.link(borrower)
        borrower.add_spell_to_contract(spell_id=world.spell_id, conduit=world.owner, permissions=permission)
    before = (world.share_of(world.borrower), world.share_of(second))

    world.fail_a_transfer()

    assert (world.share_of(world.borrower), world.share_of(second)) == before
    assert None not in before


def test_a_target_that_borrowed_the_spell_borrows_it_again(last_step_fails: None) -> None:
    """The target's own share is taken away before the move; a failed transfer gives that one back as well."""
    world = World("failed-transfer-target")
    world.target.link(world.owner)
    world.target.add_spell_to_contract(spell_id=world.spell_id, conduit=world.owner, permissions="read")
    built = world.owner.meld(world.name)
    before = world.share_of(world.target)
    assert before is not None

    world.fail_a_transfer()

    assert world.share_of(world.target) == before
    assert world.target.meld(world.name) is built


def test_a_share_that_came_from_a_cluster_is_a_cluster_share_again(last_step_fails: None) -> None:
    """A cluster member keeps the reason of its share, and the cluster still serves one object."""
    world = World("failed-transfer-cluster", existence="unique_per_conduit_cluster")
    world.owner.link(world.borrower)
    world.owner.link(world.target)
    cloud = world.owner.get_conduit_cloud()
    cloud.create_cluster("workers")
    cloud.add_conduit_to_cluster(world.owner, "workers")
    cloud.get_cluster("workers").elect_leader(world.owner.id)
    cloud.add_conduit_to_cluster(world.borrower, "workers")
    before = world.share_of(world.borrower)
    assert before is not None

    world.fail_a_transfer()

    assert world.share_of(world.borrower) == before
    assert world.borrower.meld(world.name) is world.owner.meld(world.name)


def test_the_incident_is_in_the_old_owners_book_until_the_spell_has_passed_its_check(last_step_fails: None) -> None:
    """After a complete undo the incident is open where the spell is, and the next check that passes closes it."""
    world = World("failed-transfer-incident")
    world.owner.link(world.borrower)
    world.borrower.add_spell_to_contract(spell_id=world.spell_id, conduit=world.owner)

    world.fail_a_transfer()

    incident = world.incident()
    assert incident.spellbook_id == world.owner._spellbook.id
    assert incident.status is IncidentStatus.open
    world.owner.meld(world.name)
    world.owner.validate_resolution()
    assert incident.status is IncidentStatus.resolved
    assert incident.resolved_by == "validated"


def test_the_incident_stays_open_while_a_share_was_not_given_back(
        last_step_fails: None, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A passed check doesn't bring the share back, so it doesn't close the incident; the spell's end does."""
    world = World("failed-transfer-incomplete")
    world.owner.link(world.borrower)
    world.borrower.add_spell_to_contract(spell_id=world.spell_id, conduit=world.owner)

    def _refuse(self: TransferOfOwnership, **share: object) -> None:
        """Fail in place of the step that gives a share back."""
        raise RuntimeError("forced: the share can't be given back")

    monkeypatch.setattr(TransferOfOwnership, "_restore_contract_entry_with_fallback", _refuse)
    error = world.fail_a_transfer()

    assert any("rollback was incomplete" in note for note in error.__notes__)
    incident = world.incident()
    world.owner.meld(world.name)
    world.owner.validate_resolution()
    assert incident.status is IncidentStatus.open
    world.owner.cleanup_spell(spell_id=world.spell_id)
    assert incident.status is IncidentStatus.resolved
    assert incident.resolved_by == "removed"


@pytest.fixture
def helpers(monkeypatch: pytest.MonkeyPatch) -> List[TransferOfOwnership]:
    """Record every transfer helper that is made, by whichever module makes it."""
    made: List[TransferOfOwnership] = []

    class _Recorded(TransferOfOwnership):
        """The real helper, which puts itself on the test's list."""

        def __init__(self, **options: object) -> None:
            """
            Build the real helper and record it.

            Args:
                options: The constructor's own options.
            """
            super().__init__(**options)
            made.append(self)

    monkeypatch.setattr(transfer_module, "TransferOfOwnership", _Recorded)
    monkeypatch.setattr(ward_module, "TransferOfOwnership", _Recorded)
    return made


def test_a_transfer_cleans_up_its_helpers_and_hands_back_its_whole_plan(helpers: List[TransferOfOwnership]) -> None:
    """The helper of the call and the one of its dependency are ended, and the plan isn't emptied with them."""
    world = World("transfer-helpers", bound=(Part, Whole))
    world.owner.link(world.target)
    world.owner.meld(world.name)

    plan = world.owner.transfer_spell_ownership(
        spell=world.spell_id, target_conduit=world.target, include_dependencies=True,
    )

    assert len(helpers) == 3, "the look ahead, the transfer and the one of its dependency"
    assert all(helper.cleaned for helper in helpers)
    assert plan["spell_id"] == world.spell_id
    assert plan["source"] == world.owner.id and plan["target"] == world.target.id
    assert len(plan["dependencies"]) == 1
    assert isinstance(world.target.meld(world.name), Whole)


def test_a_failed_transfer_cleans_up_its_helpers_too(
        helpers: List[TransferOfOwnership], last_step_fails: None,
) -> None:
    """The call that failed leaves no helper behind that still holds both conduits."""
    world = World("failed-transfer-helpers")

    world.fail_a_transfer()

    assert len(helpers) == 2
    assert all(helper.cleaned for helper in helpers)


def _steps() -> List[Tuple[str, bool, bool]]:
    """
    List the steps of a transfer, for each way in which it can be called.

    Returns:
        List[Tuple[str, bool, bool]]: The method that is the step, and the call's `force_unshare` and `move_creations`.
    """
    steps: List[Tuple[str, bool, bool]] = []
    for force_unshare in (True, False):
        for move_creations in (True, False):
            names = ["_mark_lineage_disabled", "_flip_registry_and_spellbooks", "_migrate_inactive_members"]
            names.append("_move_creations" if move_creations else "_teardown_creations")
            names.extend(["_unshare_target_conduit_contract", "_unshare_everywhere"] if force_unshare
                         else ["_repoint_borrowers"])
            names.extend(["_find_concerned_conduits", "_gate_transfer_impacts"])
            steps.extend((name, force_unshare, move_creations) for name in names)
    return steps


@pytest.mark.parametrize("has_run", [False, True], ids=["before", "after"])
@pytest.mark.parametrize(("step", "force_unshare", "move_creations"), _steps())
def test_a_transfer_that_fails_at_any_step_leaves_everybody_with_what_they_had(
        step: str, force_unshare: bool, move_creations: bool, has_run: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The step fails before it has done anything, or right after its work. The owner, the share and the object stay."""
    world = World("failed-transfer-any-step")
    world.owner.link(world.borrower)
    world.owner.link(world.target)
    world.borrower.add_spell_to_contract(spell_id=world.spell_id, conduit=world.owner, permissions="read")
    built = world.owner.meld(world.name)
    before = world.share_of(world.borrower)
    original = getattr(TransferOfOwnership, step)

    def fail(self: TransferOfOwnership, *arguments: object, **options: object) -> None:
        """Fail in place of the step, or as its last act."""
        if has_run:
            original(self, *arguments, **options)
        raise RuntimeError("forced: this step fails")

    monkeypatch.setattr(TransferOfOwnership, step, fail)
    with pytest.raises(RuntimeError, match="forced: this step fails") as raised:
        world.owner.transfer_spell_ownership(
            spell=world.spell_id, target_conduit=world.target, force_unshare=force_unshare,
            move_creations=move_creations,
        )

    assert getattr(raised.value, "__notes__", []) == [], "nothing is left to repair"
    assert before is not None and world.share_of(world.borrower) == before
    assert world.owner.meld(world.name) is built
    assert world.borrower.meld(world.name) is built
    with pytest.raises(KeyError, match="No spell found"):
        world.target.meld(world.name)
