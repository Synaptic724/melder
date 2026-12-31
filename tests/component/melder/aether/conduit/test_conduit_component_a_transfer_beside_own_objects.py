"""
Component: what a transfer does with the objects on both sides (wave 3 of #497; #458, #468, #478, D71).

Until 0.2.8357, everything that the new owner had built of the spell was dropped when the old owner's objects arrived,
and nobody closed it. A failed transfer dropped it, too. An object that is a dict stayed behind. And a transfer to a
child conduit was accepted, after which nobody could meld the spell.

Now an arriving object never replaces one. Where both sides have an object and there is room for one, the transfer is
refused before anything changes.
"""
from typing import Any, Callable, Dict, Iterator, List

import pytest

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_ward.transfer.transfer_of_ownership import TransferOfOwnership
from melder.aether.spellbook.spell import Spell
from tests._linked_roots_support import World, pull, spell_id_of
from tests._threads_beside_changes_support import reset_aether


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether."""
    reset_aether()
    yield
    reset_aether()


def old_and_new(world: World, existence: str) -> Dict[str, Conduit]:
    """
    Make the owner of an `Item`, and a root that borrows it and is going to own it.

    Args:
        world: The world to make them in.
        existence: How long an `Item` lives.

    Returns:
        Dict[str, Conduit]: "old" and "new".
    """
    old, new = world.lender("old", "Item", existence), world.root("new")
    pull(new, old, "Item")
    return {"old": old, "new": new}


def transfer(roots: Dict[str, Conduit], **options: Any) -> None:
    """
    Transfer `Item` from the old owner to the new one.

    Args:
        roots: What `old_and_new` made.
        **options: Handed on to `transfer_spell_ownership`.
    """
    roots["old"].transfer_spell_ownership(
        spell=spell_id_of(roots["old"], "Item"), target_conduit=roots["new"], **options,
    )


def end_both(roots: Dict[str, Conduit]) -> None:
    """End the new owner, and then the old one."""
    roots["new"].cleanup()
    roots["old"].cleanup()


# --- many: there is room for all of them


def test_the_new_owners_own_many_objects_stay_and_end_with_it() -> None:
    """Its own two and the one that arrives are each closed once."""
    world = World("own-many")
    roots = old_and_new(world, "many")
    own, arriving = [roots["new"].meld("Item") for _ in range(2)], roots["old"].meld("Item")

    transfer(roots)
    assert world.closings.objects == [], "a transfer closes nothing (D16)"
    roots["new"].cleanup()

    assert [world.closings.times(item) for item in (*own, arriving)] == [1, 1, 1]


def test_a_transfer_that_fails_late_leaves_the_new_owners_own_many_objects(monkeypatch: pytest.MonkeyPatch) -> None:
    """The objects had moved already. The way back takes home only what had come."""
    world = World("failed-late")
    roots = old_and_new(world, "many")
    own, arriving = [roots["new"].meld("Item") for _ in range(2)], roots["old"].meld("Item")

    def fails(transfer: TransferOfOwnership, borrowers: List[Dict[str, Any]], spell: Spell) -> None:
        """Stand in for a step after the objects have moved."""
        assert roots["new"]._creations.count_spell_creations(spell.spell_id) == 3
        raise RuntimeError("too late")

    monkeypatch.setattr(TransferOfOwnership, "_unshare_everywhere", fails)
    with pytest.raises(RuntimeError, match="too late"):
        transfer(roots)

    roots["new"].cleanup()
    assert [world.closings.times(item) for item in (*own, arriving)] == [1, 1, 0]
    roots["old"].cleanup()
    assert world.closings.times(arriving) == 1


# --- one place for one object


def test_a_transfer_is_refused_when_both_have_an_object_of_their_own() -> None:
    """Nothing has changed: both still meld their own, and the old owner still owns the spell."""
    world = World("taken")
    roots = old_and_new(world, "unique_per_conduit")
    arriving, own = roots["old"].meld("Item"), roots["new"].meld("Item")
    version = spell_id_of(roots["old"], "Item")

    with pytest.raises(RuntimeError) as refused:
        transfer(roots)

    text = str(refused.value)
    assert f"purge(spell_id='{version}') on conduit '{roots['old'].id}'" in text
    assert f"purge(spell_id='{version}') on conduit '{roots['new'].id}'" in text
    assert "move_creations=False" in text
    assert roots["old"].meld("Item") is arriving
    assert roots["new"].meld("Item") is own
    assert roots["old"].get_spell_by_spell_id(version)._owner_conduit_id == roots["old"].id
    end_both(roots)
    assert [world.closings.times(item) for item in (arriving, own)] == [1, 1]


@pytest.mark.parametrize("purged, kept", [("old", "new"), ("new", "old")])
def test_after_a_purge_on_either_side_the_transfer_goes_through(purged: str, kept: str) -> None:
    """The purge closes one object, and the new owner has the other one."""
    world = World(f"purge-{purged}")
    roots = old_and_new(world, "unique_per_conduit")
    items = {side: roots[side].meld("Item") for side in ("old", "new")}

    roots[purged].purge(spell_id=spell_id_of(roots["old"], "Item"))
    assert world.closings.times(items[purged]) == 1
    transfer(roots)

    assert roots["new"].meld("Item") is items[kept]
    end_both(roots)
    assert [world.closings.times(item) for item in items.values()] == [1, 1]


def test_without_the_objects_the_new_owner_keeps_its_own() -> None:
    """The error says it: nobody closes the old owner's object then."""
    world = World("without-objects")
    roots = old_and_new(world, "unique_per_conduit")
    arriving, own = roots["old"].meld("Item"), roots["new"].meld("Item")

    transfer(roots, move_creations=False)

    assert roots["new"].meld("Item") is own
    end_both(roots)
    assert [world.closings.times(item) for item in (arriving, own)] == [0, 1]


@pytest.mark.parametrize("side", ["old", "new"])
def test_a_transfer_goes_through_when_only_one_side_has_an_object(side: str) -> None:
    """There is room for it, whoever has it."""
    world = World(f"only-{side}")
    roots = old_and_new(world, "unique_per_conduit")
    item = roots[side].meld("Item")

    transfer(roots)

    assert roots["new"].meld("Item") is item
    end_both(roots)
    assert world.closings.times(item) == 1


def test_a_unique_that_comes_back_to_one_that_was_left_behind_is_refused() -> None:
    """
    The object of a parked version stays with the old owner, when the spell goes away without its objects.

    The new owner builds one of its own, and gives the spell back. Only the owner purges a `unique`, so the error names
    no other conduit.
    """
    world = World("left-behind")
    roots = old_and_new(world, "unique")
    old, new = roots["old"], roots["new"]
    first = spell_id_of(old, "Item")
    index = old.get_spell_by_spell_id(first).spell_index
    left_behind = old.meld("Item")
    second = old.bind_inactive(
        spell=world.make("Item", version=2), spell_index=index, existence="unique", permissions="create",
    )
    old.notch_spell(spell_index=index, spell_id=second)
    old.transfer_spell_ownership(spell=second, target_conduit=new, move_creations=False)
    new.notch_spell(spell_index=index, spell_id=first)
    built_anew = new.meld("Item")
    assert built_anew is not left_behind

    with pytest.raises(RuntimeError) as refused:
        new.transfer_spell_ownership(spell=first, target_conduit=old)

    assert f"on conduit '{new.id}', which closes the arriving one" in str(refused.value)
    assert "which closes its own" not in str(refused.value)
    assert new.meld("Item") is built_anew
    new.purge(spell_id=first)
    new.transfer_spell_ownership(spell=first, target_conduit=old)
    assert old.meld("Item") is left_behind
    end_both(roots)
    assert [world.closings.times(item) for item in (left_behind, built_anew)] == [1, 1]


def test_the_place_of_a_parked_version_counts_as_well() -> None:
    """All versions move. Both sides built version 1, and it isn't the active one any more."""
    world = World("parked-place")
    roots = old_and_new(world, "unique_per_conduit")
    first = spell_id_of(roots["old"], "Item")
    items = [roots["old"].meld("Item"), roots["new"].meld("Item")]
    index = roots["old"].get_spell_by_spell_id(first).spell_index
    second = roots["old"].bind_inactive(
        spell=world.make("Item", version=2), spell_index=index, existence="unique_per_conduit", permissions="create",
    )
    roots["old"].notch_spell(spell_index=index, spell_id=second)

    with pytest.raises(RuntimeError, match=f"an object of version '{first}' already"):
        transfer(roots)

    roots["new"].purge(spell_id=first)
    transfer(roots)
    end_both(roots)
    assert [world.closings.times(item) for item in items] == [1, 1]


def test_a_dependency_that_comes_along_is_looked_at_before_anything_moves() -> None:
    """Only the dependency's place is taken. The spell that is transferred stays, too."""
    world = World("dependency")
    part = world.make("Part")

    def __init__(self: Any, part: part) -> None:
        """Take a part by its type."""
        self.part = part

    whole = type("Whole", (), {"__module__": __name__, "__qualname__": "Whole", "__init__": __init__,
                               "frame": world.frame})
    old = world.root(
        "old",
        {"spell": part, "existence": "unique_per_conduit", "permissions": "create"},
        {"spell": whole, "existence": "unique_per_conduit", "permissions": "create"},
    )
    new = world.root("new")
    pull(new, old, "Part")
    before, own = old.meld("Whole"), new.meld("Part")

    with pytest.raises(RuntimeError, match="'Part'"):
        old.transfer_spell_ownership(
            spell=spell_id_of(old, "Whole"), target_conduit=new, include_dependencies=True,
        )

    assert old.meld("Whole") is before
    assert new.meld("Part") is own


def test_a_dependency_that_the_old_owner_only_borrows_doesnt_come_along() -> None:
    """It stays with its lender. So it doesn't matter that both roots have a Part of their own."""
    world = World("borrowed-dependency")
    part = world.make("Part")

    def __init__(self: Any, part: part) -> None:
        """Take a part by its type."""
        self.part = part

    whole = type("Whole", (), {"__module__": __name__, "__qualname__": "Whole", "__init__": __init__,
                               "frame": world.frame})
    lender = world.root("lender", {"spell": part, "existence": "unique_per_conduit", "permissions": "create"})
    old = world.root("old", {"spell": whole, "existence": "unique_per_conduit", "permissions": "create"})
    new = world.root("new")
    pull(old, lender, "Part")
    pull(new, lender, "Part")
    moving, own = old.meld("Whole"), new.meld("Part")
    assert moving.part is not own

    old.transfer_spell_ownership(spell=spell_id_of(old, "Whole"), target_conduit=new, include_dependencies=True)

    assert new.meld("Whole") is moving
    assert new.meld("Part") is own
    assert lender.get_spell_by_spell_id(spell_id_of(lender, "Part"))._owner_conduit_id == lender.id


def test_an_object_that_is_finished_while_the_spell_moves_makes_the_transfer_fail(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The look at the start couldn't see it. The transfer is taken back, and both sides keep their own object."""
    world = World("finished-late")
    roots = old_and_new(world, "unique_per_conduit")
    arriving = roots["old"].meld("Item")
    version = spell_id_of(roots["old"], "Item")
    item: Callable[[], object] = roots["old"].get_spell_by_spell_id(version).spell
    own = item()
    move: Callable[[TransferOfOwnership, Spell], None] = TransferOfOwnership._move_creations

    def move_after_a_meld(transfer: TransferOfOwnership, spell: Spell) -> None:
        """File an object at the new owner, as a meld does that has been running all the time, and then move."""
        place = next(iter(roots["old"]._creations.taken_places(version)))
        roots["new"]._creations.restore_spell_creations(
            version,
            [{"key": place, "scope": "unique", "disposable": True, "stored": own, "disposal_methods": ["close"]}],
        )
        move(transfer, spell)

    monkeypatch.setattr(TransferOfOwnership, "_move_creations", move_after_a_meld)
    with pytest.raises(RuntimeError, match="has another object already"):
        transfer(roots)

    assert roots["old"].meld("Item") is arriving
    end_both(roots)
    assert [world.closings.times(thing) for thing in (arriving, own)] == [1, 1]


def test_a_dependency_whose_place_is_taken_while_the_spells_move_stays_with_the_old_owner(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Only the dependency's own move is taken back. The spell moves, and the call returns as if both had.

    The old owner has an open incident about it. Both sides keep their own object, and each is closed once.
    """
    world = World("dependency-late")
    part = world.make("Part")

    def __init__(self: Any, part: part) -> None:
        """Take a part by its type."""
        self.part = part

    whole = type("Whole", (), {"__module__": __name__, "__qualname__": "Whole", "__init__": __init__,
                               "frame": world.frame})
    old = world.root(
        "old",
        {"spell": part, "existence": "unique_per_conduit", "permissions": "create"},
        {"spell": whole, "existence": "unique_per_conduit", "permissions": "create"},
    )
    new = world.root("new")
    pull(new, old, "Part")
    arriving = old.meld("Whole").part
    part_id, whole_id, own = spell_id_of(old, "Part"), spell_id_of(old, "Whole"), part()
    move: Callable[[TransferOfOwnership, Spell], None] = TransferOfOwnership._move_creations

    def move_after_a_meld(transfer: TransferOfOwnership, spell: Spell) -> None:
        """File a part at the new owner, as a meld does that has been running all the time, and then move the part."""
        if spell.spell_id == part_id:
            place = next(iter(old._creations.taken_places(part_id)))
            new._creations.restore_spell_creations(
                part_id,
                [{"key": place, "scope": "unique", "disposable": True, "stored": own, "disposal_methods": ["close"]}],
            )
        move(transfer, spell)

    monkeypatch.setattr(TransferOfOwnership, "_move_creations", move_after_a_meld)
    report = old.transfer_spell_ownership(spell=whole_id, target_conduit=new, include_dependencies=True)

    assert spell_id_of(new, "Whole") == whole_id
    assert spell_id_of(old, "Part") == part_id, "it stays with the old owner"
    assert report["dependencies"] == [part_id], "the report doesn't say that it stayed"
    assert [(record.kind, record.status) for record in old._list_incidents(None)] == [
        ("ownership_transfer_failed", "open"),
    ]
    assert old.meld("Part") is arriving
    new.cleanup()
    old.cleanup()
    assert [world.closings.times(thing) for thing in (arriving, own)] == [1, 1]


# --- objects that don't move


def test_two_teams_keep_their_own_object_when_the_spell_moves() -> None:
    """A cluster's object is in the cluster's store, so no place is taken there."""
    world = World("two-teams")
    roots = old_and_new(world, "unique_per_conduit_cluster")
    cloud = roots["old"]._aetheric_frame._conduit_cloud
    for side in ("old", "new"):
        cloud.create_cluster(side)
        cloud.add_conduit_to_cluster(roots[side], side)
        cloud.get_cluster(side).elect_leader(roots[side].id)
    pull(roots["new"], roots["old"], "Item")
    items = {side: roots[side].meld("Item") for side in ("old", "new")}
    assert items["old"] is not items["new"]

    transfer(roots)

    assert roots["new"].meld("Item") is items["new"]
    world.frame_ends(roots["old"])
    assert [world.closings.times(item) for item in items.values()] == [1, 1]


def test_each_lineage_keeps_its_own_object_when_the_spell_moves() -> None:
    """Both stores have one under the same key, and that's no clash: neither of them moves."""
    world = World("lineages")
    roots = old_and_new(world, "unique_per_conduit_lineage")
    items = {side: roots[side].meld("Item") for side in ("old", "new")}

    transfer(roots)

    assert roots["new"].meld("Item") is items["new"]
    end_both(roots)
    assert [world.closings.times(item) for item in items.values()] == [1, 1]


def test_a_spell_moves_while_a_space_is_open_on_each_side() -> None:
    """What a SpellSpace holds is its own, and ends with it."""
    world = World("spaces")
    roots = old_and_new(world, "unique_per_spell_space")
    with roots["old"].enter_spellspace() as one, roots["new"].enter_spellspace() as two:
        items = [one.meld("Item"), two.meld("Item")]
        transfer(roots)
        assert two.meld("Item") is items[1]
        assert world.closings.objects == []

    assert [world.closings.times(item) for item in items] == [1, 1]


# --- #468: an object that is a dict


def test_an_object_that_is_a_dict_moves_like_any_other() -> None:
    """The function isn't called again, and a class that is built on `dict` is closed once."""
    world = World("dict")
    calls: List[str] = []

    def settings() -> Dict[str, int]:
        """Build a plain dict."""
        calls.append("settings")
        return {"answer": 42}

    old = world.root(
        "old",
        {"spell": settings, "existence": "unique", "permissions": "create"},
        {"spell": world.make("Config", base=dict), "existence": "unique", "permissions": "create"},
    )
    new = world.root("new")
    ids = [spell_id_of(old, "settings"), spell_id_of(old, "Config")]
    before = [old.meld(spell_id=spell_id) for spell_id in ids]

    for spell_id in ids:
        old.transfer_spell_ownership(spell=spell_id, target_conduit=new)

    after = [new.meld(spell_id=spell_id) for spell_id in ids]
    assert [one is other for one, other in zip(before, after)] == [True, True]
    assert calls == ["settings"]
    old.cleanup()
    assert world.closings.objects == []
    new.cleanup()
    assert world.closings.times(before[1]) == 1


def test_a_dict_that_was_built_on_a_borrowed_thing_is_built_anew_after_another_pull() -> None:
    """The old one stayed in the store, and came back at the next meld."""
    world = World("dict-pull")
    lender = world.lender("lender", "Store")
    borrower = world.root(
        "borrower", {"spell": world.make("Table", takes="Store", base=dict), "existence": "unique"},
    )
    pull(borrower, lender, "Store")
    before = borrower.meld("Table")

    borrower.sever_link(lender)
    pull(borrower, lender, "Store")

    assert borrower.meld("Table") is not before


# --- #478: who can own a spell


def test_a_transfer_to_a_child_conduit_is_refused_and_the_old_owner_still_melds() -> None:
    """Only a root owns spells. The error names the child, and says where to transfer instead."""
    world = World("child")
    roots = old_and_new(world, "unique")
    child = roots["new"].create_lesser_conduit(name="child")

    with pytest.raises(RuntimeError, match="only a root conduit owns spells") as refused:
        roots["old"].transfer_spell_ownership(spell=spell_id_of(roots["old"], "Item"), target_conduit=child)

    assert child.id in str(refused.value)
    item = roots["old"].meld("Item")
    assert roots["new"].meld("Item") is item


def test_a_transfer_to_the_owner_itself_is_refused_and_the_spell_stays() -> None:
    """It was accepted before, and took the spell out of its owner's Book."""
    world = World("itself")
    roots = old_and_new(world, "unique")
    item = roots["old"].meld("Item")

    with pytest.raises(RuntimeError, match="owns the spell already"):
        roots["old"].transfer_spell_ownership(spell=spell_id_of(roots["old"], "Item"), target_conduit=roots["old"])

    assert roots["old"].meld("Item") is item


def test_a_transfer_to_a_root_that_has_ended_is_refused() -> None:
    """With Melder's own error for something that has ended, and nothing has moved."""
    world = World("ended")
    roots = old_and_new(world, "unique")
    roots["new"].cleanup()

    with pytest.raises(RuntimeError, match="clean"):
        transfer(roots)

    assert roots["old"].meld("Item") is not None
