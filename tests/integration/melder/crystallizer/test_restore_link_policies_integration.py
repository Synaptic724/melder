"""
Integration tests - a saved world comes back with the link policies it had (#575).

`set_new_policy` recorded nothing, so a load gave back whatever the conduit was recorded with when it last linked,
severed or took a transfer. And once a narrower one-way policy was recorded that way, the load replayed the links
against it and failed as a whole. Every case runs through both load drivers.
"""
from pathlib import Path
from typing import Callable, ClassVar, Dict, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration
from tests._linked_roots_support import spell_id_of
from tests.integration.melder.crystallizer.test_crystallizer_restore_integration import (
    cache_root,
    reset_world_singletons,
)


class SavedWorld:
    """What these tests share about the worlds they save: the one frame every conduit lives in."""

    FRAME: ClassVar[str] = "policies"


class Pool:
    """What the lender has to lend, bound so anybody with the right policy may borrow it."""


class Readable:
    """Lent for `create` only by a `whitelist_all` conduit, because it is bound for `read`."""


class Held:
    """What the lender keeps to itself: bound `block`, so only `whitelist_all` lends it."""


class Desk:
    """The borrower's own spell."""


class Extra:
    """A third conduit's spell."""


class Store:
    """A third conduit's spell, which the lender borrows and `Report` needs."""


class Report:
    """The lender's spell that its cluster shares. It borrows the `Store` it is built with."""

    def __init__(self, store: Store) -> None:
        """Keep the store, which is somebody else's to end."""
        self._cleaned = False
        self.store = store

    def cleanup(self) -> None:
        """Let go of the borrowed store. It can run twice."""
        if self._cleaned:
            return
        del self.store
        self._cleaned = True


def _activate(parallel: bool) -> Crystallizer:
    """Activate the crystallizer with the parallel load driver on or off."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.set_property("restore_parallel_enabled", parallel)
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _reboot(parallel: bool) -> Crystallizer:
    """A fresh process, as the restore tests make one."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    return _activate(parallel)


def _book(*spells: type) -> Spellbook:
    """A dynamic Book in the shared frame, made before any Book there conjures, with these spells bound."""
    configuration = SpellbookConfiguration(aether_frame=SavedWorld.FRAME)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    book = Spellbook(aetheric_frame=SavedWorld.FRAME, configuration=configuration)
    for spell in spells:
        book.bind(spell=spell, existence="unique", permissions="block" if spell is Held else "create")
    return book


def _world() -> Dict[str, Conduit]:
    """A lender of `Pool` and `Held`, a borrower and a third conduit, not linked."""
    books = {"lender": _book(Pool, Held), "borrower": _book(Desk), "extra": _book(Extra)}
    return {name: book.conjure(dynamic=True, name=name) for name, book in books.items()}


def _conduit(name: str) -> Conduit:
    """A conduit of the shared frame by its name."""
    return Aether().get_conduit_by_name(name, aetheric_frame_name=SavedWorld.FRAME)


def _lend(world: Dict[str, Conduit], spell: type) -> None:
    """Hand one of the lender's spells to the borrower over their link."""
    lender = world["lender"]
    world["borrower"].add_spell_to_contract(spell_id=spell_id_of(lender, spell.__name__), conduit=lender)


def _borrower_links_and_borrows(world: Dict[str, Conduit]) -> None:
    """The borrower starts the link and borrows `Pool`."""
    world["borrower"].link(world["lender"])
    _lend(world, Pool)


def _borrower_inbound_only(world: Dict[str, Conduit]) -> None:
    """The one that started the link narrows to inbound only."""
    _borrower_links_and_borrows(world)
    world["borrower"].set_new_policy("inbound_only")


def _lender_outbound_only(world: Dict[str, Conduit]) -> None:
    """The one that was linked to narrows to outbound only."""
    _borrower_links_and_borrows(world)
    world["lender"].set_new_policy("outbound_only")


def _borrower_recorded_again(world: Dict[str, Conduit]) -> None:
    """Narrowed to inbound only, then recorded again by a third conduit's link and sever."""
    _borrower_inbound_only(world)
    world["extra"].link(world["borrower"])
    world["extra"].sever_link(world["borrower"])


def _lender_recorded_again(world: Dict[str, Conduit]) -> None:
    """Narrowed to outbound only, then recorded again by its own link and sever."""
    _lender_outbound_only(world)
    world["lender"].link(world["extra"])
    world["lender"].sever_link(world["extra"])


def _loosened_again(world: Dict[str, Conduit]) -> None:
    """Narrowed and set back: the last word counts."""
    _borrower_inbound_only(world)
    world["borrower"].set_new_policy("default")


def _checkpointed(crystallizer: Crystallizer) -> str:
    """Save what is recorded now and return the checkpoint's id."""
    checkpoint_id = crystallizer.create_checkpoint(description="policies")
    crystallizer.flush_checkpoint(checkpoint_id)
    return checkpoint_id


def _saved_and_loaded(
        crystallizer: Crystallizer, parallel: bool, names: Tuple[str, ...] = ("lender", "borrower", "extra"),
) -> Dict[str, Conduit]:
    """Checkpoint the world, start afresh, load it and return its conduits by name."""
    checkpoint_id = _checkpointed(crystallizer)
    rebooted = _reboot(parallel)
    rebooted.reload_cached_checkpoint(checkpoint_id)
    report = rebooted.load_checkpoint(checkpoint_id)
    assert report["status"] == "complete"
    assert not [row for row in report["shortfalls"] if row["kind"] in ("link", "conduit")]
    return {name: _conduit(name) for name in names}


def _state(world: Dict[str, Conduit]) -> Dict[str, Tuple[str, List[str]]]:
    """Each conduit's policy and the names it links to."""
    return {name: (str(conduit.policy), sorted(peer.name for peer in conduit.get_links()))
            for name, conduit in world.items()}


@pytest.fixture(params=[True, False], ids=["parallel load", "sequential load"])
def parallel(request: pytest.FixtureRequest) -> bool:
    """Both load drivers."""
    return request.param


@pytest.mark.parametrize(
    "narrow",
    [_borrower_inbound_only, _lender_outbound_only, _borrower_recorded_again, _lender_recorded_again, _loosened_again],
    ids=["borrower inbound only", "lender outbound only", "inbound only, recorded again",
         "outbound only, recorded again", "narrowed and set back"],
)
def test_a_loaded_world_has_the_policies_and_links_it_was_saved_with(
        cache_root: Path, parallel: bool, narrow: Callable[[Dict[str, Conduit]], None],
) -> None:
    """A policy change is saved, and a one-way policy doesn't stop the links it was set after from coming back."""
    crystallizer = _activate(parallel)
    world = _world()
    narrow(world)
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel)

    assert _state(loaded) == saved
    assert loaded["borrower"].meld(spell=Pool).__class__ is Pool


def test_a_world_loaded_twice_keeps_its_policies(cache_root: Path, parallel: bool) -> None:
    """What a loaded world records holds the policies again."""
    crystallizer = _activate(parallel)
    world = _world()
    _lender_outbound_only(world)
    saved = _state(world)
    first = _state(_saved_and_loaded(crystallizer, parallel))

    again = _saved_and_loaded(Crystallizer(), parallel)

    assert first == _state(again) == saved


def test_block_all_comes_back(cache_root: Path, parallel: bool) -> None:
    """A conduit narrowed to block all, which can have no link, is rebuilt as block all."""
    crystallizer = _activate(parallel)
    world = _world()
    world["extra"].set_new_policy("block_all")

    loaded = _saved_and_loaded(crystallizer, parallel)

    assert str(loaded["extra"].policy) == "block_all"


def test_a_loan_that_only_whitelist_all_makes_comes_back_under_whitelist_all(
        cache_root: Path, parallel: bool,
) -> None:
    """The lender still whitelists everything, so the `read` spell is lent for `create` again; a blocked one never."""
    crystallizer = _activate(parallel)
    world = _world()
    world["lender"].bind(spell=Readable, existence="unique", permissions="read")
    world["lender"].set_new_policy("whitelist_all")
    world["borrower"].link(world["lender"])
    with pytest.raises(RuntimeError, match="blocks"):
        _lend(world, Held)
    _lend(world, Readable)

    loaded = _saved_and_loaded(crystallizer, parallel)

    assert str(loaded["lender"].policy) == "whitelist_all"
    assert loaded["borrower"].meld(spell=Readable).__class__ is Readable


def test_a_loan_the_saved_policy_no_longer_lends_is_left_out_and_named(cache_root: Path, parallel: bool) -> None:
    """Back to `default` after lending a `read` spell for `create`: the load leaves that loan out and says so (D90)."""
    crystallizer = _activate(parallel)
    world = _world()
    world["lender"].bind(spell=Readable, existence="unique", permissions="read")
    world["lender"].set_new_policy("whitelist_all")
    world["lender"].link(world["borrower"])
    _lend(world, Readable)
    world["lender"].set_new_policy("default")
    checkpoint_id = _checkpointed(crystallizer)

    rebooted = _reboot(parallel)
    rebooted.reload_cached_checkpoint(checkpoint_id)
    report = rebooted.load_checkpoint(checkpoint_id)

    assert report["status"] == "complete"
    reasons: List[str] = [row["reason"] for row in report["shortfalls"]]
    assert any(reason.startswith("loan_blocked_left_out:") for reason in reasons)
    assert str(_conduit("lender").policy) == "default"
    assert [peer.name for peer in _conduit("borrower").get_links()] == ["lender"]
    with pytest.raises(KeyError):
        _conduit("borrower").meld(spell=Readable)


def _cluster_with_a_pull() -> Dict[str, Conduit]:
    """
    A cluster of three with an inbound-only borrower.

    Sharing the lender's `Report` with the borrower needs a `Store` from the third conduit, so the share would have to
    start a link from the borrower, which an inbound-only conduit can't.
    """
    books = {"stock": _book(), "lender": _book(), "borrower": _book(Desk)}
    world = {name: book.conjure(dynamic=True, name=name) for name, book in books.items()}
    lender, borrower = world["lender"], world["borrower"]
    world["stock"].bind(spell=Store, existence="unique_per_conduit_cluster", permissions="create")
    lender.link(world["stock"])
    lender.add_spell_to_contract(spell_id=spell_id_of(world["stock"], "Store"), conduit=world["stock"])
    lender.bind(spell=Report, existence="unique_per_conduit_cluster", permissions="create")
    borrower.set_new_policy("inbound_only")
    lender.link(borrower)
    cloud = Aether().get_conduit_cloud(SavedWorld.FRAME)
    cloud.create_cluster("team")
    for member in (world["stock"], lender, borrower):
        cloud.add_conduit_to_cluster(member, "team")
    return world


def test_a_load_pulls_no_link_that_an_inbound_only_cluster_member_never_had(
        cache_root: Path, parallel: bool,
) -> None:
    """A share that could not pull for an inbound-only member doesn't pull for it in a load either."""
    crystallizer = _activate(parallel)
    world = _cluster_with_a_pull()
    saved = _state(world)
    assert saved["borrower"] == ("inbound_only", ["lender"])

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved


def test_conduits_conjured_one_way_come_back_with_the_links_made_around_them(
        cache_root: Path, parallel: bool,
) -> None:
    """Conjured one-way, each is linked only from the side its policy allows, and is rebuilt that way."""
    crystallizer = _activate(parallel)
    books = {"lender": _book(Pool, Held), "borrower": _book(Desk), "extra": _book(Extra)}
    policies = {"lender": "inbound_only", "borrower": "outbound_only", "extra": "default"}
    world = {name: book.conjure(dynamic=True, name=name, policy=policies[name]) for name, book in books.items()}
    _borrower_links_and_borrows(world)
    world["extra"].link(world["lender"])
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel)

    assert _state(loaded) == saved
    assert loaded["borrower"].meld(spell=Pool).__class__ is Pool


def test_a_named_child_of_a_one_way_conduit_comes_back_under_it(cache_root: Path, parallel: bool) -> None:
    """The child is made while its parent is held at `default`, which is what a child gets anyway."""
    crystallizer = _activate(parallel)
    world = _world()
    _borrower_links_and_borrows(world)
    world["borrower"].create_lesser_conduit(name="bench")
    world["borrower"].set_new_policy("inbound_only")
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel)

    assert _state(loaded) == saved
    assert str(_conduit("bench").policy) == "default"
    assert _conduit("bench").meld(spell=Pool).__class__ is Pool


def test_a_cluster_member_narrowed_after_it_joined_comes_back_narrowed(cache_root: Path, parallel: bool) -> None:
    """The cluster is joined again under `default`, and the member is narrowed after that."""
    crystallizer = _activate(parallel)
    books = {"lender": _book(), "borrower": _book(Desk)}
    world = {name: book.conjure(dynamic=True, name=name) for name, book in books.items()}
    world["lender"].bind(spell=Pool, existence="unique_per_conduit_cluster", permissions="create")
    world["borrower"].link(world["lender"])
    cloud = Aether().get_conduit_cloud(SavedWorld.FRAME)
    cloud.create_cluster("team")
    for member in (world["lender"], world["borrower"]):
        cloud.add_conduit_to_cluster(member, "team")
    cloud.get_cluster("team").elect_leader(world["lender"].id)
    world["borrower"].set_new_policy("inbound_only")
    saved = _state(world)

    loaded = _saved_and_loaded(crystallizer, parallel, names=tuple(world))

    assert _state(loaded) == saved
    # A leader is elected at run time and isn't part of a saved world.
    Aether().get_conduit_cloud(SavedWorld.FRAME).get_cluster("team").elect_leader(loaded["lender"].id)
    assert loaded["borrower"].meld(spell=Pool).__class__ is Pool


@pytest.mark.parametrize("policy", ["inbound_only", "outbound_only", "block_all"])
def test_a_saved_formation_keeps_a_policy_set_before_it_was_saved(
        cache_root: Path, parallel: bool, policy: str,
) -> None:
    """The other way of loading takes the same last step."""
    crystallizer = _activate(parallel)
    conduit = _book(Desk).conjure(dynamic=True, name="keeper")
    conduit.set_new_policy(policy)
    crystallizer.save_formation("keeper-formation", conduit_id=conduit.id, description="keeper")

    report = _reboot(parallel).restore_formation("keeper-formation")

    assert report["status"] == "complete"
    assert str(_conduit("keeper").policy) == policy


def test_a_load_that_cannot_set_a_held_policy_fails_and_takes_back_what_it_built(
        cache_root: Path, parallel: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The last step is part of the load: all or nothing, and the stage is named."""
    crystallizer = _activate(parallel)
    world = _world()
    _borrower_inbound_only(world)
    checkpoint_id = _checkpointed(crystallizer)
    rebooted = _reboot(parallel)
    rebooted.reload_cached_checkpoint(checkpoint_id)

    def refuse(conduit: Conduit, policy: str) -> None:
        """Refuse every policy change."""
        raise RuntimeError("no policy today")

    monkeypatch.setattr(Conduit, "set_new_policy", refuse)

    with pytest.raises(RuntimeError, match="link_policies"):
        rebooted.load_checkpoint(checkpoint_id)

    with pytest.raises(ValueError, match="does not exist"):
        Aether().get_conduit_cloud(SavedWorld.FRAME)
