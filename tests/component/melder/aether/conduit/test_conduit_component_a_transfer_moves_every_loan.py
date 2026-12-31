"""
Component: a transfer moves or ends every loan of the spell it takes (#552, #557).

Before #552, `transfer_spell_ownership(force_unshare=False)` asked the new owner to borrow from each borrower and passed
over the refusal, so every borrower kept its loan from the old owner, which no longer owned the spell. A borrower of a
whole index or of a parked version kept it with the default `force_unshare=True` too.

Now every loan moves to the new owner, or ends. A borrower that the new owner can't lend to refuses the transfer before
anything changes, and a cluster lends the spell again from its new owner. Since #559 a cluster does so with the default
`force_unshare=True` too: until then the old owner stayed on the cluster's list, and the members lost the spell until
they joined again, although the new owner was a member.
"""
import threading
import time
from typing import Any, Dict, Iterator, List

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.conduit_ward import ConduitWard
from melder.aether.conduit.conduit_ward.contract.contract import Contract
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from tests._linked_roots_support import World, names_of_links, pull, spell_id_of
from tests._threads_beside_changes_support import ends_at, reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Dial:
    """A part that a Panel needs."""


class Panel:
    """A part that needs a Dial."""

    def __init__(self, dial: Dial) -> None:
        """Keep the dial."""
        self.dial = dial


class Lent:
    """
    An owner of a `Thing`, a borrower and a conduit that is going to own the `Thing`.

    Contract:
        - `lender`, `borrower` and `target` are dynamic roots of one world; nothing is linked yet.
        - `thing` is the active version's spell_id, `index` its SpellIndex.
    """

    def __init__(self, frame: str, existence: str = "unique") -> None:
        """
        Make the three roots.

        Args:
            frame: The world's frame name.
            existence: How long a `Thing` lives.
        """
        self.world: World = World(frame)
        self.lender: Conduit = self.world.root(
            "lender", {"spell": self.world.make("Thing", version=1), "existence": existence, "permissions": "create"},
        )
        self.borrower: Conduit = self.world.root("borrower")
        self.target: Conduit = self.world.root("target")
        self.thing: str = spell_id_of(self.lender, "Thing")
        self.index: Any = self.lender.get_spell_by_spell_id(self.thing).spell_index

    def next_version(self, owner: Conduit) -> str:
        """
        Bind a second version and make it the active one.

        Args:
            owner: Who owns the index now.

        Returns:
            str: The new version's spell_id.
        """
        second = owner.bind_inactive(
            spell=self.world.make("Thing", version=2), spell_index=self.index, existence="unique", permissions="create",
        )
        owner.notch_spell(spell_index=self.index, spell_id=second)
        return second

    def move(self, **options: Any) -> Dict[str, Any]:
        """
        Transfer the `Thing` to `target`, keeping the loans unless an option says otherwise.

        Args:
            **options: Handed on to `transfer_spell_ownership`.

        Returns:
            Dict[str, Any]: The transfer's report.
        """
        options.setdefault("force_unshare", False)
        return self.lender.transfer_spell_ownership(spell=self.thing, target_conduit=self.target, **options)


def holders(borrower: Conduit, spell_id: str, *lenders: Conduit) -> List[str]:
    """
    Name which of these conduits lend a conduit a version, a parked one too.

    Read from the contracts: the public listings leave a parked loan out.

    Args:
        borrower: Who may hold it.
        spell_id: The version.
        *lenders: Who to ask about.

    Returns:
        List[str]: Their names, in the order given.
    """
    found: List[str] = []
    for lender in lenders:
        contract = borrower._conduit_ward._find_contract(lender)
        if contract is not None and spell_id in contract._get_detail_map(lender._conduit_ward):
            found.append(lender.name)
    return found


def permission(borrower: Conduit, lender: Conduit, spell_id: str) -> Permissions:
    """
    Read the permission of a loan.

    Args:
        borrower: Who holds it.
        lender: Who lends it.
        spell_id: The version.

    Returns:
        Permissions: The loan's permission.
    """
    contract = borrower._conduit_ward._find_contract(lender)
    return contract._get_detail_map(lender._conduit_ward)[spell_id].permissions


@pytest.mark.parametrize("asked", ["create", "read"])
def test_a_borrower_holds_the_moved_spell_from_its_new_owner(asked: str) -> None:
    """With the same permission; the old owner's end takes nothing from it."""
    lent = Lent(f"moved-{asked}")
    pull(lent.borrower, lent.lender, "Thing", permissions=asked)
    built = lent.lender.meld("Thing")

    lent.move()

    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == ["target"]
    assert permission(lent.borrower, lent.target, lent.thing) is Permissions[asked]
    lent.lender.cleanup()
    assert lent.borrower.meld("Thing") is built


def test_a_borrower_no_longer_melds_a_spell_that_the_new_owner_disposed() -> None:
    """The disposal ends the loan, as for any borrower; until then the meld raised an AttributeError."""
    lent = Lent("disposed")
    pull(lent.borrower, lent.lender, "Thing")

    lent.move()
    lent.target.cleanup_spell(spell_id=lent.thing)

    with pytest.raises(KeyError, match="No spell found"):
        lent.borrower.meld("Thing")


def test_a_borrower_of_the_whole_index_follows_the_new_owner() -> None:
    """It holds the index from the new owner, so the new owner's notch reaches it."""
    lent = Lent("index-moved")
    lent.borrower.link(lent.lender)
    lent.borrower.add_index_to_contract(index=lent.index, conduit=lent.lender, permissions="create")

    lent.move()

    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == ["target"]
    second = lent.next_version(lent.target)
    assert holders(lent.borrower, second, lent.lender, lent.target) == ["target"]
    assert type(lent.borrower.meld("Thing")).version == 2


def test_a_borrower_of_a_parked_version_holds_exactly_that_version_from_the_new_owner() -> None:
    """The new owner's notch back to it brings it to the borrower again."""
    lent = Lent("parked-moved")
    pull(lent.borrower, lent.lender, "Thing")
    second = lent.next_version(lent.lender)

    lent.lender.transfer_spell_ownership(spell=second, target_conduit=lent.target, force_unshare=False)

    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == ["target"]
    assert holders(lent.borrower, second, lent.lender, lent.target) == []
    lent.target.notch_spell(spell_index=lent.index, spell_id=lent.thing)
    assert type(lent.borrower.meld("Thing")).version == 1


def test_a_borrowers_own_objects_stay_through_the_move() -> None:
    """A loan moves; what the borrower built of it stays, and isn't closed."""
    lent = Lent("built-stays", existence="unique_per_conduit")
    pull(lent.borrower, lent.lender, "Thing")
    built = lent.borrower.meld("Thing")

    lent.move()

    assert lent.borrower.meld("Thing") is built
    assert lent.world.closings.times(built) == 0


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
@pytest.mark.parametrize("whole_index", [False, True], ids=["one version", "whole index"])
def test_the_new_owner_keeps_no_loan_of_its_own_spell(force_unshare: bool, whole_index: bool) -> None:
    """A target that had borrowed it before holds it as the owner only."""
    lent = Lent(f"own-{force_unshare}-{whole_index}")
    if whole_index:
        lent.target.link(lent.lender)
        lent.target.add_index_to_contract(index=lent.index, conduit=lent.lender, permissions="create")
    else:
        pull(lent.target, lent.lender, "Thing")

    lent.move(force_unshare=force_unshare)

    assert holders(lent.target, lent.thing, lent.lender) == []
    assert type(lent.target.meld("Thing")).version == 1


def test_a_default_transfer_takes_back_a_whole_index_loan() -> None:
    """#557: the borrower held on to the index, and its meld raised an AttributeError once the spell was disposed."""
    lent = Lent("index-taken-back")
    lent.borrower.link(lent.lender)
    lent.borrower.add_index_to_contract(index=lent.index, conduit=lent.lender, permissions="create")

    lent.move(force_unshare=True)

    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == []
    lent.target.cleanup_spell(spell_id=lent.thing)
    with pytest.raises(KeyError, match="No spell found"):
        lent.borrower.meld("Thing")


def test_a_default_transfer_takes_back_a_parked_version_loan() -> None:
    """A borrower of a version that is parked holds nothing from the old owner afterward."""
    lent = Lent("parked-taken-back")
    pull(lent.borrower, lent.lender, "Thing")
    second = lent.next_version(lent.lender)

    lent.lender.transfer_spell_ownership(spell=second, target_conduit=lent.target)

    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == []
    assert holders(lent.borrower, second, lent.lender, lent.target) == []


def test_a_failed_transfer_gives_every_loan_back_to_the_old_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    """A late step fails: both kinds of borrower hold it from the old owner again, which still owns it."""
    lent = Lent("failed-late")
    indexed = lent.world.root("indexed")
    pull(lent.borrower, lent.lender, "Thing")
    indexed.link(lent.lender)
    indexed.add_index_to_contract(index=lent.index, conduit=lent.lender, permissions="create")

    def fail(self: TransferOfOwnership, **kwargs: Any) -> None:
        """Fail after every loan has moved."""
        raise RuntimeError("late failure")

    monkeypatch.setattr(TransferOfOwnership, "_gate_transfer_impacts", fail)
    with pytest.raises(RuntimeError, match="late failure"):
        lent.move()

    for borrower in (lent.borrower, indexed):
        assert holders(borrower, lent.thing, lent.lender, lent.target) == ["lender"]
        assert borrower.meld("Thing") is lent.lender.meld("Thing")
        assert names_of_links(borrower) == ["lender"]


def _refused_setup(lent: Lent, way: str) -> None:
    """
    Make a borrower whom the new owner can't lend to, in one of four ways.

    Args:
        lent: The three roots.
        way: Which policy refuses, and who had made the link.
    """
    if way in ("the old owner made the link, the target starts none", "the old owner made it, the borrower takes none"):
        lent.lender.link(lent.borrower)
    pull(lent.borrower, lent.lender, "Thing")
    if way == "the target takes no loans":
        lent.target.set_new_policy("block_all")
    elif way == "the target takes no link":
        lent.target.set_new_policy("outbound_only")
    elif way == "the old owner made the link, the target starts none":
        lent.target.set_new_policy("inbound_only")
    else:
        lent.borrower.set_new_policy("outbound_only")


@pytest.mark.parametrize("way", [
    "the target takes no loans",
    "the target takes no link",
    "the old owner made the link, the target starts none",
    "the old owner made it, the borrower takes none",
])
def test_a_transfer_is_refused_when_the_new_owner_cannot_reach_a_borrower(way: str) -> None:
    """Refused before anything moves, naming the borrower; the loan and the ownership stay."""
    lent = Lent("refused")
    _refused_setup(lent, way)

    with pytest.raises(RuntimeError, match="borrower"):
        lent.move()

    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == ["lender"]
    assert lent.borrower.meld("Thing") is lent.lender.meld("Thing")


def test_a_refusal_names_every_borrower_that_cannot_be_reached() -> None:
    """Two borrowers the target takes no link from; the error names both, and nothing moved."""
    lent = Lent("refused-both")
    other = lent.world.root("other")
    pull(lent.borrower, lent.lender, "Thing")
    pull(other, lent.lender, "Thing")
    lent.target.set_new_policy("outbound_only")

    with pytest.raises(RuntimeError) as refused:
        lent.move()

    assert "'borrower'" in str(refused.value) and "'other'" in str(refused.value)
    assert holders(other, lent.thing, lent.lender, lent.target) == ["lender"]


def test_a_dependencys_borrower_that_cannot_be_reached_refuses_the_whole_transfer() -> None:
    """With `include_dependencies`, the dependency's borrowers count too; nothing moves."""
    world = World("refused-dependency")
    lender = world.root(
        "lender",
        {"spell": Dial, "existence": "unique", "permissions": "create"},
        {"spell": Panel, "existence": "unique", "permissions": "create"},
    )
    borrower, target = world.root("borrower"), world.root("target")
    pull(borrower, lender, "Dial")
    target.set_new_policy("outbound_only")

    with pytest.raises(RuntimeError, match="borrower"):
        lender.transfer_spell_ownership(
            spell=spell_id_of(lender, "Panel"), target_conduit=target, force_unshare=False, include_dependencies=True,
        )

    assert holders(borrower, spell_id_of(lender, "Dial"), lender, target) == ["lender"]
    assert lender.meld("Panel").dial is borrower.meld("Dial")


class Cluster:
    """
    A cluster whose leader owns a `Bus` for the cluster, with a member and a later owner.

    Contract:
        - `lender` leads and owns `Bus`; `borrower` is a member; `target` is a member unless it is left out.
        - The members link to the leader only, so the cluster lends between the leader and each of them.
    """

    def __init__(self, frame: str, target_is_member: bool = True) -> None:
        """
        Make the roots, the links and the cluster.

        Args:
            frame: The world's frame name.
            target_is_member: Whether `target` joins.
        """
        self.world: World = World(frame)
        self.lender: Conduit = self.world.root(
            "lender",
            {"spell": self.world.make("Bus"), "existence": "unique_per_conduit_cluster", "permissions": "create"},
        )
        self.borrower: Conduit = self.world.root("borrower")
        self.target: Conduit = self.world.root("target")
        self.lender.link(self.borrower)
        self.lender.link(self.target)
        self.cloud: Any = self.lender.get_conduit_cloud()
        self.cloud.create_cluster("team")
        members = [self.lender, self.borrower] + ([self.target] if target_is_member else [])
        for conduit in members:
            self.cloud.add_conduit_to_cluster(conduit, "team")
        self.cloud.get_cluster("team").elect_leader(self.lender.id)
        self.bus: str = spell_id_of(self.lender, "Bus")

    def move(self, force_unshare: bool = False) -> Dict[str, Any]:
        """
        Transfer the `Bus` to `target`.

        Args:
            force_unshare: True for the default, which ends the loans made by hand; False keeps them.

        Returns:
            Dict[str, Any]: The transfer's report.
        """
        return self.lender.transfer_spell_ownership(
            spell=self.bus, target_conduit=self.target, force_unshare=force_unshare,
        )

    def shared_by(self) -> List[str]:
        """
        Name who the cluster says shares something.

        Returns:
            List[str]: Those conduit ids, sorted.
        """
        return sorted(owner for owner, spells in self.cloud.get_cluster("team").get_shared_spells().items() if spells)


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_cluster_lends_the_moved_spell_from_its_new_owner(force_unshare: bool) -> None:
    """Members linked to the old owner only hold it from the new one, and the old owner borrows it too."""
    team = Cluster(f"cluster-moved-{force_unshare}")
    built = team.borrower.meld("Bus")

    report = team.move(force_unshare)

    assert report["cluster_members_without_it"] == []
    assert team.shared_by() == [team.target.id]
    for member in (team.borrower, team.lender):
        assert holders(member, team.bus, team.lender, team.target) == ["target"]
        assert member.meld("Bus") is built
    assert team.target.meld("Bus") is built


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_cluster_ends_its_loans_when_the_new_owner_is_outside_it(force_unshare: bool) -> None:
    """The members no longer have it, the cluster forgets the old owner, and the report names them."""
    team = Cluster(f"cluster-outside-{force_unshare}", target_is_member=False)
    team.borrower.meld("Bus")

    report = team.move(force_unshare)

    assert report["cluster_members_without_it"] == [team.borrower.id]
    assert team.shared_by() == []
    assert holders(team.borrower, team.bus, team.lender, team.target) == []
    with pytest.raises(KeyError, match="No spell found"):
        team.borrower.meld("Bus")


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
@pytest.mark.parametrize("by_hand", [False, True], ids=["from the cluster only", "by hand too"])
def test_a_leave_takes_back_what_the_cluster_lends_from_the_new_owner(by_hand: bool, force_unshare: bool) -> None:
    """The cluster's loan carries the new owner's mark; a loan by hand moves only when the loans are kept."""
    team = Cluster(f"cluster-leave-{by_hand}-{force_unshare}")
    if by_hand:
        pull(team.borrower, team.lender, "Bus")
    team.move(force_unshare)
    assert holders(team.borrower, team.bus, team.lender, team.target) == ["target"]

    team.cloud.remove_conduit_from_cluster(team.borrower, "team")

    kept = by_hand and not force_unshare
    assert holders(team.borrower, team.bus, team.lender, team.target) == (["target"] if kept else [])


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_member_who_joins_after_the_move_gets_it_from_the_new_owner(force_unshare: bool) -> None:
    """The cluster's list names the new owner, so a later join lends from there."""
    team = Cluster(f"cluster-late-{force_unshare}")
    team.move(force_unshare)
    late = team.world.root("late")
    late.link(team.target)
    late.link(team.lender)

    team.cloud.add_conduit_to_cluster(late, "team")

    assert team.shared_by() == [team.target.id]
    assert holders(late, team.bus, team.lender, team.target) == ["target"]
    assert late.meld("Bus") is team.target.meld("Bus")


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_member_that_the_cluster_cannot_lend_to_is_named_and_left_unlinked(
        force_unshare: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its loan from the new owner is refused: the transfer goes through, the report names it, no new link stays."""
    team = Cluster(f"cluster-unlendable-{force_unshare}")
    lend = ConduitWard._lend_version

    def refusing(self: ConduitWard, contract: Any, lender_ward: ConduitWard, *args: Any) -> None:
        """Refuse the loan that the cluster would make to `borrower` from the new owner."""
        if self is team.borrower._conduit_ward and lender_ward is team.target._conduit_ward:
            raise RuntimeError("refused for the test")
        lend(self, contract, lender_ward, *args)

    monkeypatch.setattr(ConduitWard, "_lend_version", refusing)

    report = team.move(force_unshare)

    assert report["cluster_members_without_it"] == [team.borrower.id]
    assert names_of_links(team.borrower) == ["lender"]
    assert team.lender.meld("Bus") is team.target.meld("Bus")


@pytest.mark.parametrize("fails", [False, True], ids=["goes through", "fails late"])
@pytest.mark.parametrize("whole_index", [False, True], ids=["one version", "whole index"])
def test_a_link_that_the_old_owner_made_is_made_by_the_new_owner(
        whole_index: bool, fails: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An `inbound_only` borrower starts no link, so only the side that made the old one can make the new one."""
    lent = Lent(f"owner-linked-{whole_index}-{fails}")
    lent.lender.link(lent.borrower)
    if whole_index:
        lent.borrower.add_index_to_contract(index=lent.index, conduit=lent.lender, permissions="create")
    else:
        pull(lent.borrower, lent.lender, "Thing")
    lent.borrower.set_new_policy("inbound_only")
    if fails:
        def fail(self: TransferOfOwnership, **marks: Any) -> None:
            """Fail after every loan has moved."""
            raise RuntimeError("late failure")

        monkeypatch.setattr(TransferOfOwnership, "_gate_transfer_impacts", fail)
        with pytest.raises(RuntimeError, match="late failure"):
            lent.move()
    else:
        lent.move()

    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == (["lender"] if fails else ["target"])
    assert type(lent.borrower.meld("Thing")).version == 1
    # The old link stays, made with link(); a failed move leaves no link to the new owner (#598).
    assert names_of_links(lent.borrower) == (["lender"] if fails else ["lender", "target"])


@pytest.mark.parametrize(("kind", "method", "caller", "whole_index"), [
    (Contract, "_get_peer", "_unreachable_borrowers", False),
    (Contract, "_get_peer", "_borrowing_contracts", False),
    (ConduitWard, "_remove_spell_from_contract", "_move_share", False),
    (ConduitWard, "_remove_index_from_contract", "_end_index_loan", True),
], ids=["while it looks", "while it resolves them", "while its loan moves", "while its index loan moves"])
def test_a_borrower_that_ends_during_the_transfer_does_not_fail_it(
        kind: type, method: str, caller: str, whole_index: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its root ends on a thread of its own at that step; the other borrower holds it from the new owner."""
    lent = Lent(f"ends-{caller}")
    gone = lent.world.root("gone")
    for borrower in (gone, lent.borrower):
        if whole_index:
            borrower.link(lent.lender)
            borrower.add_index_to_contract(index=lent.index, conduit=lent.lender, permissions="create")
        else:
            pull(borrower, lent.lender, "Thing")
    ended = ends_at(monkeypatch, kind, method, caller, gone)

    lent.move()

    assert ended == ["gone"]
    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == ["target"]


def test_a_dependency_that_the_old_owner_borrows_stays_where_it_is() -> None:
    """With `include_dependencies`, only what the old owner owns moves; the borrower's loan of the spell moves."""
    world = World("borrowed-dependency")
    depot = world.root("depot", {"spell": Dial, "existence": "unique", "permissions": "create"})
    lender = world.root("lender", {"spell": Panel, "existence": "unique", "permissions": "create"})
    borrower, target = world.root("borrower"), world.root("target")
    pull(lender, depot, "Dial")
    pull(borrower, lender, "Panel")
    panel = spell_id_of(lender, "Panel")

    lender.transfer_spell_ownership(
        spell=panel, target_conduit=target, force_unshare=False, include_dependencies=True,
    )

    assert holders(borrower, panel, lender, target) == ["target"]
    assert holders(lender, spell_id_of(depot, "Dial"), depot) == ["depot"]


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_failed_transfer_gives_the_cluster_its_loans_back(
        force_unshare: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A late step fails after the cluster has lent from the new owner: every member holds it from the old one."""
    team = Cluster(f"cluster-failed-{force_unshare}")
    built = team.borrower.meld("Bus")

    def fail(self: TransferOfOwnership, **marks: Any) -> None:
        """Fail after every loan has moved."""
        raise RuntimeError("late failure")

    monkeypatch.setattr(TransferOfOwnership, "_gate_transfer_impacts", fail)
    with pytest.raises(RuntimeError, match="late failure"):
        team.move(force_unshare)

    assert team.shared_by() == [team.lender.id]
    assert holders(team.borrower, team.bus, team.lender, team.target) == ["lender"]
    assert holders(team.lender, team.bus, team.target) == []
    assert team.borrower.meld("Bus") is built


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_cluster_loan_that_cannot_be_taken_back_fails_the_transfer(
        force_unshare: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The ward reports a failure: the transfer raises it and nothing has moved."""
    team = Cluster(f"cluster-stuck-{force_unshare}")

    def stuck(self: ConduitWard, **options: Any) -> Dict[str, Any]:
        """Report that the contract couldn't be changed."""
        return {"success": [], "failed": {"contract": "stuck for the test"}}

    monkeypatch.setattr(ConduitWard, "_remove_root_from_contracts", stuck)

    with pytest.raises(RuntimeError, match="stuck for the test"):
        team.move(force_unshare)

    assert team.lender.meld("Bus") is team.borrower.meld("Bus")
    assert holders(team.borrower, team.bus, team.lender, team.target) == ["lender"]


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_member_linked_to_nobody_is_named(force_unshare: bool) -> None:
    """The cluster lends over links only; a member without one to the new owner is named in the report."""
    team = Cluster(f"cluster-lone-{force_unshare}")
    lone = team.world.root("lone")
    team.cloud.add_conduit_to_cluster(lone, "team")

    report = team.move(force_unshare)

    assert report["cluster_members_without_it"] == [lone.id]
    assert holders(team.borrower, team.bus, team.lender, team.target) == ["target"]


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_member_whose_cleanup_waits_for_the_transfer_is_passed_over(
        force_unshare: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It's marked ended and waits for the transfer's claim to leave: the transfer goes through, and doesn't name it."""
    team = Cluster(f"cluster-ends-{force_unshare}")
    ending = threading.Thread(target=team.borrower.cleanup, daemon=True)
    take_back = TransferOfOwnership._take_back_cluster_loans

    def held(self: TransferOfOwnership, cluster: Any, spell_obj: Any) -> Any:
        """Let the member's cleanup begin, on a thread of its own, before the cluster's loans are taken back."""
        ending.start()
        deadline = time.monotonic() + 10
        while not team.borrower.cleaned and time.monotonic() < deadline:
            time.sleep(0.01)
        return take_back(self, cluster, spell_obj)

    monkeypatch.setattr(TransferOfOwnership, "_take_back_cluster_loans", held)

    report = team.move(force_unshare)
    ending.join(10)

    assert not ending.is_alive()
    assert report["cluster_members_without_it"] == []
    assert team.target.meld("Bus") is team.lender.meld("Bus")


def test_a_borrower_already_linked_with_the_new_owner_is_not_asked_its_policies_again() -> None:
    """The policies gate new links only: with the link there, an `outbound_only` target still lends."""
    lent = Lent("linked-already")
    pull(lent.borrower, lent.lender, "Thing")
    lent.borrower.link(lent.target)
    lent.target.set_new_policy("outbound_only")

    lent.move()

    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == ["target"]


def test_a_failed_transfer_owes_nothing_to_a_borrower_that_has_ended(monkeypatch: pytest.MonkeyPatch) -> None:
    """Its root ends after its loan moved; the rollback gives the other loans back and reports nothing undone."""
    lent = Lent("failed-ended")
    gone = lent.world.root("gone")
    gone.link(lent.lender)
    gone.add_index_to_contract(index=lent.index, conduit=lent.lender, permissions="create")
    pull(lent.borrower, lent.lender, "Thing")

    def end_and_fail(self: TransferOfOwnership, **marks: Any) -> None:
        """End one borrower on a thread of its own, then fail after every loan has moved."""
        ending = threading.Thread(target=gone.cleanup, daemon=True)
        ending.start()
        deadline = time.monotonic() + 10
        while not gone.cleaned and time.monotonic() < deadline:
            time.sleep(0.01)
        raise RuntimeError("late failure")

    monkeypatch.setattr(TransferOfOwnership, "_gate_transfer_impacts", end_and_fail)
    with pytest.raises(RuntimeError, match="late failure") as failed:
        lent.move()

    assert "rollback was incomplete" not in "".join(getattr(failed.value, "__notes__", []))
    assert holders(lent.borrower, lent.thing, lent.lender, lent.target) == ["lender"]


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_the_new_owner_leaving_takes_the_spell_off_the_cluster_list(force_unshare: bool) -> None:
    """The list named the new owner; its leave takes it off, and the members lose the spell."""
    team = Cluster(f"cluster-heir-leaves-{force_unshare}")
    team.move(force_unshare)
    assert team.shared_by() == [team.target.id]

    team.cloud.remove_conduit_from_cluster(team.target, "team")

    assert team.shared_by() == []
    with pytest.raises(KeyError, match="No spell found"):
        team.borrower.meld("Bus")


def test_the_sharer_leaving_the_cluster_comes_off_its_list() -> None:
    """Without a transfer, as before: what a leaver shared isn't listed any more."""
    team = Cluster("cluster-sharer-leaves")

    team.cloud.remove_conduit_from_cluster(team.lender, "team")

    assert team.shared_by() == []


def test_a_member_that_the_new_owner_cannot_reach_is_named_under_the_default() -> None:
    """The default asks no policies before it moves: the member loses the spell, and the report names it."""
    team = Cluster("cluster-unreachable")
    team.borrower.set_new_policy("outbound_only")

    report = team.move(force_unshare=True)

    assert report["cluster_members_without_it"] == [team.borrower.id]
    with pytest.raises(KeyError, match="No spell found"):
        team.borrower.meld("Bus")
    assert team.lender.meld("Bus") is team.target.meld("Bus")


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_spell_that_the_cluster_does_not_share_leaves_its_list_alone(force_unshare: bool) -> None:
    """A member moves a spell of its own that isn't for the cluster: the list and the names stay as they were."""
    team = Cluster(f"cluster-other-spell-{force_unshare}")
    team.lender.bind(spell=team.world.make("Desk"), existence="unique", permissions="create")
    desk = spell_id_of(team.lender, "Desk")

    report = team.lender.transfer_spell_ownership(
        spell=desk, target_conduit=team.target, force_unshare=force_unshare,
    )

    assert report["cluster_members_without_it"] == []
    assert team.shared_by() == [team.lender.id]
    assert team.borrower.meld("Bus") is team.lender.meld("Bus")
