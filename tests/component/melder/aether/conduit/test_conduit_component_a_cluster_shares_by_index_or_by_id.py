"""
Component tests: a cluster shares by SpellIndex or by spell id (GitHub #599), and shares without parts reach the members
that are there (GitHub #610).

By index, the default, what the cluster shares follows its owner's versions. By spell id, a share by hand stays on the
version shared. What a cluster shares by itself, its cluster spells or everything, carries every change either way, and
what a member had before it joined is as it was after it leaves.
"""
from collections.abc import Iterator
from typing import Any, List, Optional

import pytest

from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from tests._linked_roots_support import World, pull, spell_id_of
from tests._threads_beside_changes_support import reset_aether

BOTH_WAYS = ["indexes", "spell_ids"]


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


class Team:
    """An owner of `Tool` with a member and a latecomer, both linked to it, and a cluster `team`."""

    def __init__(
            self,
            frame: str,
            share_by: Optional[str] = None,
            *,
            existence: str = "unique",
            share_everything: bool = False,
            gather: bool = True,
    ) -> None:
        """
        Make the three roots and the cluster.

        Args:
            frame: The world's frame name.
            share_by: The cluster's setting; None leaves it out.
            existence: How long `Tool` lives.
            share_everything: Whether the members share everything.
            gather: Whether the owner and the member join at once.
        """
        self.world: World = World(frame)
        self.existence: str = existence
        self.owner: Conduit = self.world.root(
            "owner", {"spell": self.world.make("Tool", version=1), "existence": existence, "permissions": "create"},
        )
        self.member: Conduit = self.world.root("member")
        self.late: Conduit = self.world.root("late")
        self.member.link(self.owner)
        self.late.link(self.owner)
        self.first: str = spell_id_of(self.owner, "Tool")
        self.index: SpellIndex = self.owner.get_spell_by_spell_id(self.first).spell_index
        self.cloud: Any = self.owner.get_conduit_cloud()
        options = {} if share_by is None else {"share_by": share_by}
        self.cloud.create_cluster("team", share_everything=share_everything, **options)
        self.cluster: Any = self.cloud.get_cluster("team")
        if gather:
            self.gather()

    def gather(self) -> None:
        """Let the owner and the member join."""
        self.cloud.add_conduit_to_cluster(self.owner, "team")
        self.cloud.add_conduit_to_cluster(self.member, "team")

    def join_late(self) -> None:
        """Let the latecomer join."""
        self.cloud.add_conduit_to_cluster(self.late, "team")

    def share(self, **options: Any) -> None:
        """Share the first version of `Tool` by hand."""
        self.cluster.add_and_share_spell(self.owner, self.owner.get_spell_by_spell_id(self.first), **options)

    def stop(self) -> None:
        """Stop sharing `Tool`."""
        self.cluster.remove_and_strip_spell(self.owner, self.owner.get_spell_by_spell_id(self.first))

    def next_version(self, number: int = 2, *, permissions: str = "create", takes: Optional[type] = None) -> str:
        """
        Add a later version of `Tool` to its index.

        Args:
            number: The version's number.
            permissions: Its permission.
            takes: A class that the version takes by its type.

        Returns:
            str: The new spell_id.
        """
        made = self.world.make("Tool", version=number)
        if takes is not None:
            def __init__(tool: Any, part: takes) -> None:
                """Keep the part."""
                tool.part = part

            made.__init__ = __init__
        return self.owner.bind_inactive(
            spell=made, spell_index=self.index, existence=self.existence, permissions=permissions,
        )

    def notch(self, spell_id: str) -> None:
        """Make a version the active one."""
        self.owner.notch_spell(spell_index=self.index, spell_id=spell_id)

    def held(self, conduit: Conduit, lender: Optional[Conduit] = None) -> List[int]:
        """Return the versions of `Tool` that a conduit has on loan."""
        lender = self.owner if lender is None else lender
        listing = conduit.get_all_spells_in_contracts(validate=False) or {}
        return sorted(
            entry.spell.version for _, entry in listing.get(lender.id, []) if entry.spell.__name__ == "Tool"
        )


def version_of(conduit: Conduit) -> int:
    """Return the version that a conduit's meld of `Tool` builds or finds."""
    return type(conduit.meld("Tool")).version


def test_a_cluster_shares_by_index_unless_asked() -> None:
    """The default is by SpellIndex; anything else than the two ways is refused."""
    team = Team("setting")
    assert team.cluster.share_by is BorrowAllWay.indexes
    assert team.cluster.describe()["share_by"] == "indexes"
    assert Team("setting-ids", "spell_ids").cluster.share_by is BorrowAllWay.spell_ids
    with pytest.raises(ValueError):
        team.cloud.create_cluster("other", share_by="names")


def test_a_share_by_hand_follows_a_notch_for_members_and_latecomers() -> None:
    """By index, the member melds the new version, so does one that joins after it, and a notch back returns."""
    team = Team("follows")
    team.share()
    second = team.next_version()

    team.notch(second)
    team.join_late()

    assert version_of(team.member) == 2
    assert version_of(team.late) == 2
    team.notch(team.first)
    assert version_of(team.member) == 1
    assert version_of(team.late) == 1


def test_a_blocked_version_never_comes_over_a_share() -> None:
    """While a blocked version is active the member has nothing, and a notch back brings the first one."""
    team = Team("blocked")
    team.share()
    second = team.next_version()
    team.owner.block_spells(spell_ids=[second])

    team.notch(second)

    with pytest.raises(KeyError):
        team.member.meld("Tool")
    team.notch(team.first)
    assert version_of(team.member) == 1


@pytest.mark.parametrize("way", ["stop", "leave", "delete"])
def test_a_followed_share_is_taken_back_whole(way: str) -> None:
    """After stopping the share, leaving or deleting, nothing of the index is lent, the followed version either."""
    team = Team(f"back-{way}")
    team.share()
    team.notch(team.next_version())

    if way == "stop":
        team.stop()
    elif way == "leave":
        team.cloud.remove_conduit_from_cluster(team.member, "team")
    else:
        team.cloud.delete_cluster("team")

    assert team.held(team.member) == []
    with pytest.raises(KeyError):
        team.member.meld("Tool")
    team.notch(team.first)
    assert team.held(team.member) == []


def test_a_borrow_by_id_from_before_the_join_is_as_it_was_after_a_leave() -> None:
    """While in, the member follows the index; after leaving it holds the one version it had borrowed by id."""
    team = Team("before-join", gather=False)
    pull(team.member, team.owner, "Tool")
    team.gather()
    team.share()
    team.notch(team.next_version())
    assert version_of(team.member) == 2

    team.cloud.remove_conduit_from_cluster(team.member, "team")

    assert team.held(team.member) == [1]
    with pytest.raises(KeyError):
        team.member.meld("Tool")
    team.notch(team.first)
    assert version_of(team.member) == 1


def test_unlinking_a_hand_borrowed_index_keeps_what_the_cluster_shares() -> None:
    """The member's own link goes; the cluster's share of the same index goes on following."""
    team = Team("own-link")
    team.share()
    team.member.add_index_to_contract(index=team.index, conduit=team.owner)

    team.member.remove_index_from_contract(index_id=team.index.id, conduit=team.owner)

    team.notch(team.next_version())
    assert version_of(team.member) == 2


def test_by_id_a_share_by_hand_stays_on_the_version_shared() -> None:
    """A member and a latecomer get the shared id, are refused while another is active, and get it back after."""
    team = Team("by-id", "spell_ids")
    team.share()
    team.notch(team.next_version())
    team.join_late()

    assert team.held(team.member) == [1]
    assert team.held(team.late) == [1]
    with pytest.raises(KeyError):
        team.member.meld("Tool")
    with pytest.raises(KeyError):
        team.late.meld("Tool")
    team.notch(team.first)
    assert version_of(team.member) == 1
    assert version_of(team.late) == 1


def test_by_id_stopping_a_share_takes_it_back() -> None:
    """Nothing of the tool stays lent."""
    team = Team("by-id-stop", "spell_ids")
    team.share()

    team.stop()

    assert team.held(team.member) == []


def cluster_spells(frame: str, share_by: str) -> Team:
    """A team whose `Tool` is a cluster spell, shared by the cluster itself, with the owner as leader."""
    team = Team(frame, share_by, existence="unique_per_conduit_cluster")
    team.cluster.elect_leader(team.owner.id)
    return team


@pytest.mark.parametrize("share_by", BOTH_WAYS)
def test_a_cluster_spell_follows_a_notch(share_by: str) -> None:
    """What the cluster shares by itself carries a notch in either setting, and to a latecomer too."""
    team = cluster_spells(f"auto-notch-{share_by}", share_by)
    assert version_of(team.member) == 1

    team.notch(team.next_version())
    team.join_late()

    assert version_of(team.member) == 2
    assert version_of(team.late) == 2


@pytest.mark.parametrize("share_by", BOTH_WAYS)
def test_a_cluster_spell_bound_after_the_join_reaches_the_members(share_by: str) -> None:
    """A later bind of a cluster spell is shared without a refresh; a spell of another kind is not."""
    team = cluster_spells(f"auto-bind-{share_by}", share_by)
    extra = team.world.make("Extra")
    plain = team.world.make("Plain")

    team.owner.bind(spell=extra, existence="unique_per_conduit_cluster", permissions="create")
    team.owner.bind(spell=plain, existence="unique", permissions="create")

    assert isinstance(team.member.meld("Extra"), extra)
    with pytest.raises(KeyError):
        team.member.meld("Plain")


@pytest.mark.parametrize("share_by", BOTH_WAYS)
def test_a_new_versions_part_comes_with_it(share_by: str) -> None:
    """A new version of a cluster spell that takes something new can be built by the members."""
    team = cluster_spells(f"auto-part-{share_by}", share_by)
    gear = team.world.make("Gear")
    team.owner.bind(spell=gear, existence="unique", permissions="create")

    team.notch(team.next_version(takes=gear))

    assert isinstance(team.member.meld("Tool").part, gear)


@pytest.mark.parametrize("share_by", BOTH_WAYS)
def test_leaving_takes_back_what_the_cluster_shared_by_itself(share_by: str) -> None:
    """Nothing of a cluster spell stays, its followed version and its part either."""
    team = cluster_spells(f"auto-leave-{share_by}", share_by)
    gear = team.world.make("Gear")
    team.owner.bind(spell=gear, existence="unique", permissions="create")
    team.notch(team.next_version(takes=gear))

    team.cloud.remove_conduit_from_cluster(team.member, "team")

    assert team.held(team.member) == []
    assert (team.member.get_all_spells_in_contracts(validate=False) or {}).get(team.owner.id, []) == []


@pytest.mark.parametrize("share_by", BOTH_WAYS)
def test_a_stripped_cluster_spell_stays_stripped_until_a_refresh(share_by: str) -> None:
    """Stopping takes it back, and a version added after it isn't lent."""
    team = cluster_spells(f"auto-strip-{share_by}", share_by)

    team.stop()
    team.notch(team.next_version())

    assert team.held(team.member) == []


@pytest.mark.parametrize("share_by", BOTH_WAYS)
def test_sharing_everything_carries_every_change(share_by: str) -> None:
    """A cluster that shares everything follows notches and takes later binds, in either setting."""
    team = Team(f"all-{share_by}", share_by, share_everything=True)
    team.notch(team.next_version())
    extra = team.world.make("Extra")
    team.owner.bind(spell=extra, existence="unique", permissions="create")

    assert version_of(team.member) == 2
    assert isinstance(team.member.meld("Extra"), extra)
    team.cloud.remove_conduit_from_cluster(team.member, "team")
    assert team.held(team.member) == []


@pytest.mark.parametrize("share_by", BOTH_WAYS)
@pytest.mark.parametrize("member_first", [True, False], ids=["heir outside", "heir inside"])
def test_what_a_cluster_shared_leaves_with_a_kept_transfer_and_a_leave(share_by: str, member_first: bool) -> None:
    """A transfer that keeps loans never turns the cluster's loan into the member's own."""
    team = Team(f"all-move-{share_by}-{member_first}", share_by, share_everything=True)
    heir = team.world.root("heir")
    if not member_first:
        team.cloud.add_conduit_to_cluster(heir, "team")

    team.owner.transfer_spell_ownership(spell=team.index, target_conduit=heir, force_unshare=False)
    team.cloud.remove_conduit_from_cluster(team.member, "team")

    assert team.held(team.member, heir) == []


class Machinery:
    """An owner whose `Machine` takes a `Gear`, a member linked to it, and a cluster of the two."""

    def __init__(self, frame: str, share_by: Optional[str] = None) -> None:
        """
        Make the roots and the cluster.

        Args:
            frame: The world's frame name.
            share_by: The cluster's setting; None leaves it out.
        """
        self.world: World = World(frame)
        gear = self.world.make("Gear")

        def __init__(machine: Any, part: gear) -> None:
            """Keep the gear."""
            machine.part = part

        machine: type = type("Machine", (), {"__module__": __name__, "__qualname__": "Machine",
                                             "__init__": __init__, "frame": frame})
        self.gear: type = gear
        self.owner: Conduit = self.world.root(
            "owner",
            {"spell": gear, "existence": "unique", "permissions": "create"},
            {"spell": machine, "existence": "unique", "permissions": "create"},
        )
        self.machine_id: str = spell_id_of(self.owner, "Machine")
        self.member: Conduit = self.world.root("member")
        self.member.link(self.owner)
        cloud = self.owner.get_conduit_cloud()
        options = {} if share_by is None else {"share_by": share_by}
        cloud.create_cluster("team", **options)
        self.cluster: Any = cloud.get_cluster("team")
        cloud.add_conduit_to_cluster(self.owner, "team")
        cloud.add_conduit_to_cluster(self.member, "team")

    def share(self, **options: Any) -> None:
        """Share the machine by hand."""
        self.cluster.add_and_share_spell(self.owner, self.owner.get_spell_by_spell_id(self.machine_id), **options)

    def names_on_loan(self) -> List[str]:
        """Return the class names that the member has on loan from the owner."""
        listing = self.member.get_all_spells_in_contracts(validate=False) or {}
        return sorted(entry.spell.__name__ for _, entry in listing.get(self.owner.id, []))


def parts_off(machinery: Machinery, way: str) -> None:
    """Share the machine without its parts, by the call or by the cluster's setting."""
    if way == "the call":
        machinery.share(link_dependencies=False)
    else:
        machinery.cluster.set_auto_link_dependencies(False)
        machinery.share()


@pytest.mark.parametrize("share_by", BOTH_WAYS)
@pytest.mark.parametrize("way", ["the call", "the cluster"])
def test_a_share_without_parts_reaches_the_members_that_are_there(way: str, share_by: str) -> None:
    """The member holds the class alone, its meld is refused naming the part, and it melds once it holds one."""
    machinery = Machinery(f"parts-off-{way}-{share_by}".replace(" ", "-"), share_by)

    parts_off(machinery, way)

    assert machinery.names_on_loan() == ["Machine"]
    with pytest.raises(SpellbookValidationError, match="Gear"):
        machinery.member.meld("Machine")
    pull(machinery.member, machinery.owner, "Gear")
    assert isinstance(machinery.member.meld("Machine").part, machinery.gear)


def test_stopping_a_share_without_parts_takes_the_class_back() -> None:
    """Nothing of the machine stays."""
    machinery = Machinery("parts-off-stop")
    parts_off(machinery, "the call")

    machinery.cluster.remove_and_strip_spell(
        machinery.owner, machinery.owner.get_spell_by_spell_id(machinery.machine_id))

    assert machinery.names_on_loan() == []


def test_a_share_with_parts_is_as_before() -> None:
    """With its parts the member builds the machine at once."""
    machinery = Machinery("parts-on")

    machinery.share()

    assert machinery.names_on_loan() == ["Gear", "Machine"]
    assert isinstance(machinery.member.meld("Machine").part, machinery.gear)


@pytest.mark.parametrize("force_unshare", [False, True], ids=["keeping loans", "default"])
def test_a_cluster_spell_bound_after_the_join_follows_a_transfer(force_unshare: bool) -> None:
    """
    It's lent over the cluster's switch without being listed. Moved to another member, a member linked to the old owner
    only gets it from the new one, and it still leaves with the cluster.
    """
    world = World(f"late-moved-{force_unshare}")
    owner, heir, member = world.root("owner"), world.root("heir"), world.root("member")
    member.link(owner)
    owner.link(heir)
    cloud = owner.get_conduit_cloud()
    cloud.create_cluster("team")
    for conduit in (owner, heir, member):
        cloud.add_conduit_to_cluster(conduit, "team")
    late = owner.bind(spell=world.make("Late"), existence="unique_per_conduit_cluster", permissions="create")

    report = owner.transfer_spell_ownership(spell=late, target_conduit=heir, force_unshare=force_unshare)

    assert report["cluster_members_without_it"] == []
    assert [spell.spell_id for _, spell in member.get_all_spells_in_contracts(validate=False)[heir.id]] == [late]
    cloud.remove_conduit_from_cluster(member, "team")
    assert member.find_contracted_spell(late) is None


def bind_late(team: Team, existence: str = "unique_per_conduit_cluster") -> str:
    """Bind a new spell on the owner after the join, and return its spell_id."""
    return team.owner.bind(spell=team.world.make("Later"), existence=existence, permissions="create")


def listed(team: Team, spell_id: str, owner: Conduit) -> bool:
    """Say whether the cluster lists the spell's index for that owner."""
    index = owner.get_spell_by_spell_id(spell_id).spell_index
    return index in team.cluster.get_shared_spells().get(owner.id, set())


@pytest.mark.parametrize("share_by", BOTH_WAYS)
def test_a_cluster_spell_bound_after_a_join_is_listed_at_once(share_by: str) -> None:
    """As a refresh would list it, and lent (#619)."""
    team = cluster_spells(f"listed-late-{share_by}", share_by)

    late = bind_late(team)

    assert listed(team, late, team.owner)
    assert team.member.find_contracted_spell(late) is not None


@pytest.mark.parametrize("share_everything", [False, True], ids=["another existence", "shares everything"])
def test_other_late_binds_are_not_listed(share_everything: bool) -> None:
    """A spell of another existence isn't listed, and a cluster that shares everything lists nothing (#619)."""
    team = Team(f"unlisted-{share_everything}", share_everything=share_everything)

    late = bind_late(team, "unique_per_conduit_cluster" if share_everything else "unique")

    assert not listed(team, late, team.owner)


def test_a_stopped_share_stays_off_the_list_when_another_spell_is_bound() -> None:
    """Only what was just bound is listed (#619)."""
    team = cluster_spells("stopped-late", "indexes")
    team.stop()

    late = bind_late(team)

    assert listed(team, late, team.owner)
    assert not listed(team, team.first, team.owner)


def test_a_cluster_spell_bound_late_is_listed_under_its_new_owner_after_a_transfer() -> None:
    """The listing moves with the spell (#619)."""
    team = cluster_spells("moved-listing", "indexes")
    team.join_late()
    late = bind_late(team)

    team.owner.transfer_spell_ownership(spell=late, target_conduit=team.late, force_unshare=False)

    assert listed(team, late, team.late)
    index = team.late.get_spell_by_spell_id(late).spell_index
    assert index not in team.cluster.get_shared_spells().get(team.owner.id, set())


def test_a_late_bind_passes_over_a_cluster_that_was_deleted_meanwhile(monkeypatch: pytest.MonkeyPatch) -> None:
    """The bind goes through, and the clusters that are still there list it (#619)."""
    team = cluster_spells("gone-cluster", "indexes")
    names = ConduitCloud.get_clusters_for_conduit
    monkeypatch.setattr(
        ConduitCloud, "get_clusters_for_conduit", lambda cloud, conduit_id: [*names(cloud, conduit_id), "gone"],
    )

    late = bind_late(team)

    assert listed(team, late, team.owner)
