"""
Integration tests - a loaded world keeps the consumers of a class whose version was removed before the save (#408).

A class annotation takes the class that it names, or another version from the same index. The record keeps the classes
each index has served, so a checkpoint load and a graft know them again, although the removed version is in neither.
"""
import json
import sys
import types
from typing import Any, Iterator, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.crystals.spell_index_crystal import SpellIndexCrystal
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration
from tests.integration.melder.crystallizer.test_crystallizer_restore_integration import (
    _activate_crystallizer,
    _fresh_boot,
    cache_root,
    reset_world_singletons,
)

SOURCES = {
    "kept_pools_one": "class Pool:\n    pass\n",
    "kept_pools_two": "class Pool:\n    pass\n",
    "kept_pools_host": "class Pool:\n    pass\n",
    "kept_stores": ("from kept_pools_one import Pool\nclass Store:\n    def __init__(self, *, pool: Pool):\n"
                    "        self.pool = pool\n"),
}


@pytest.fixture()
def programs(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[dict]:
    """The user's modules on disk, so a load can import them again."""
    monkeypatch.syspath_prepend(str(tmp_path))
    for name, source in SOURCES.items():
        (tmp_path / f"{name}.py").write_text(source, encoding="utf-8")
    loaded: dict = {name: __import__(name) for name in SOURCES}
    yield loaded
    for name in SOURCES:
        sys.modules.pop(name, None)


def _book(frame: str) -> Spellbook:
    """A dynamic Book in `frame`, its configuration finalized before any bind."""
    configuration = SpellbookConfiguration(aether_frame=frame)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def _replaced(programs: dict, frame: str) -> Tuple[Spellbook, Any, Any]:
    """
    Bind `Pool` and `Store`, replace `Pool` by the second module's class through a notch, and remove the first.

    Args:
        programs: The user's modules.
        frame: The frame to build in.

    Returns:
        Tuple[Spellbook, Any, Any]: The Book, its root conduit and the `Pool` index.
    """
    book = _book(frame)
    first = book.bind(spell=programs["kept_pools_one"].Pool, existence="many")
    book.bind(spell=programs["kept_stores"].Store, existence="many")
    root = book.conjure(dynamic=True, name="kept")
    index = book.find_spell_by_spell_id(first).spell_index
    second = root.bind_inactive(spell=programs["kept_pools_two"].Pool, spell_index=index, existence="many")
    root.notch_spell(spell_index=index, spell_id=second)
    root.cleanup_spell(spell_id=first)
    assert type(root.meld(spell=programs["kept_stores"].Store).pool) is programs["kept_pools_two"].Pool
    return book, root, index


def test_a_loaded_world_still_gives_the_consumer_the_new_version(cache_root: Any, programs: dict) -> None:
    """Regression: after loading, the consumer of the removed version's class was refused."""
    crystallizer = _activate_crystallizer()
    _replaced(programs, "kept-checkpoint")
    checkpoint_id = crystallizer.create_checkpoint(description="a replaced pool")
    crystallizer.flush_checkpoint(checkpoint_id)

    rebooted = _fresh_boot()
    rebooted.reload_cached_checkpoint(checkpoint_id)
    report = rebooted.load_checkpoint(checkpoint_id)

    assert report["status"] == "complete"
    root = Aether().get_conduit_by_name("kept", aetheric_frame_name="kept-checkpoint")
    store = programs["kept_stores"].Store
    assert type(root.meld(spell=store).pool) is programs["kept_pools_two"].Pool
    assert type(root.meld(spell=programs["kept_pools_one"].Pool)) is programs["kept_pools_two"].Pool


def test_a_world_loaded_twice_still_knows_the_removed_class(cache_root: Any, programs: dict) -> None:
    """What a loaded world records again holds the classes too."""
    crystallizer = _activate_crystallizer()
    _replaced(programs, "kept-twice")
    checkpoint_id = crystallizer.create_checkpoint(description="first")
    crystallizer.flush_checkpoint(checkpoint_id)
    for turn in range(2):
        rebooted = _fresh_boot()
        rebooted.reload_cached_checkpoint(checkpoint_id)
        assert rebooted.load_checkpoint(checkpoint_id)["status"] == "complete"
        checkpoint_id = rebooted.create_checkpoint(description=f"again {turn}")
        rebooted.flush_checkpoint(checkpoint_id)

    root = Aether().get_conduit_by_name("kept", aetheric_frame_name="kept-twice")

    assert type(root.meld(spell=programs["kept_stores"].Store).pool) is programs["kept_pools_two"].Pool


def test_a_restored_formation_keeps_the_consumer_of_the_removed_class(cache_root: Any, programs: dict) -> None:
    """A formation of one conduit takes the classes its index had served with it."""
    crystallizer = _activate_crystallizer()
    _, root, _ = _replaced(programs, "kept-formation")
    crystallizer.save_formation("kept-piece", conduit_id=root._id)

    rebooted = _fresh_boot()
    report = rebooted.restore_formation("kept-piece")

    assert report["status"] == "complete"
    loaded = Aether().get_conduit_by_name("kept", aetheric_frame_name="kept-formation")
    assert type(loaded.meld(spell=programs["kept_stores"].Store).pool) is programs["kept_pools_two"].Pool


def test_a_record_saved_before_the_classes_were_kept_still_grafts(cache_root: Any, programs: dict) -> None:
    """A 6.0 record holds no served classes: it grafts, and knows the classes of the versions it holds."""
    crystallizer = _activate_crystallizer()
    book, root, index = _replaced(programs, "kept-old-source")
    record = json.loads(json.dumps(crystallizer.capture_index_graft(index.id)))
    del record["index_payload"]["served_classes"]
    record["record_version"] = "6.0.0"
    root.cleanup()
    book.cleanup()

    host = _book("kept-old-host")
    host.bind(spell=programs["kept_stores"].Store, existence="many")
    host_root = host.conjure(dynamic=True, name="host")
    report = crystallizer.graft_index(record, host)

    assert report["status"] == "complete"
    assert type(host_root.meld(spell=programs["kept_pools_two"].Pool)) is programs["kept_pools_two"].Pool
    with pytest.raises(UnresolvedInputError):
        host_root.meld(spell=programs["kept_stores"].Store)


def test_a_grafted_index_keeps_the_consumer_of_the_removed_class(cache_root: Any, programs: dict) -> None:
    """A graft into a fresh index takes the classes the captured index had served with it."""
    crystallizer = _activate_crystallizer()
    book, root, index = _replaced(programs, "kept-graft-source")
    record = json.loads(json.dumps(crystallizer.capture_index_graft(index.id)))
    root.cleanup()
    book.cleanup()

    host = _book("kept-graft-host")
    host.bind(spell=programs["kept_stores"].Store, existence="many")
    host_root = host.conjure(dynamic=True, name="host")
    report = crystallizer.graft_index(record, host)

    assert report["status"] == "complete"
    store = programs["kept_stores"].Store
    assert type(host_root.meld(spell=store).pool) is programs["kept_pools_two"].Pool


@pytest.mark.parametrize("adopt", [True, False], ids=["the recorded version adopted", "the host's version kept"])
def test_a_merged_graft_keeps_the_consumers_of_the_removed_class(
        cache_root: Any, programs: dict, adopt: bool,
) -> None:
    """A graft merged into the host's own index brings what the captured index had served."""
    crystallizer = _activate_crystallizer()
    book, root, index = _replaced(programs, "kept-merge-source")
    record = json.loads(json.dumps(crystallizer.capture_index_graft(index.id)))
    root.cleanup()
    book.cleanup()

    host = _book("kept-merge-host")
    host_id = host.bind(spell=programs["kept_pools_host"].Pool, existence="many")
    host.bind(spell=programs["kept_stores"].Store, existence="many")
    host_root = host.conjure(dynamic=True, name="host")
    target = host.find_spell_by_spell_id(host_id).spell_index
    report = crystallizer.graft_index(record, host, merge_into_index=target, adopt_recorded_selection=adopt)

    assert report["status"] == "complete"
    store = programs["kept_stores"].Store
    if adopt:
        # The notch wakes the consumer that was refused while only the host's class was there.
        assert type(host_root.meld(spell=store).pool) is programs["kept_pools_two"].Pool
    else:
        # Parking wakes nobody; a consumer bound now asks for the removed class and gets the index's version.
        later = types.ModuleType("kept_later_stores")
        sys.modules[later.__name__] = later
        try:
            exec(SOURCES["kept_stores"].replace("class Store", "class Later"), later.__dict__)
            host.bind(spell=later.Later, existence="many")
            assert type(host_root.meld(spell=later.Later).pool) is programs["kept_pools_host"].Pool
        finally:
            sys.modules.pop(later.__name__, None)


def test_the_record_keeps_importable_classes_only(cache_root: Any, programs: dict) -> None:
    """A class made inside a function can't be found again after a load, so the record leaves it out."""

    class Made:
        """A class of this call only."""

    _activate_crystallizer()
    book = _book("kept-rows")
    made_id = book.bind(spell=Made, existence="unique")
    pool_id = book.bind(spell=programs["kept_pools_one"].Pool, existence="unique")

    made_rows = book.find_spell_by_spell_id(made_id).spell_index._served_classes_for_record()
    pool_rows = book.find_spell_by_spell_id(pool_id).spell_index._served_classes_for_record()

    assert made_rows == []
    assert pool_rows == [["kept_pools_one", "Pool", "pool"]]


@pytest.mark.parametrize("rows", [None, [["work", "Pool", "pool"]]], ids=["a record before 6.1", "with classes"])
def test_the_index_record_holds_the_classes_it_is_given(rows: Any) -> None:
    """A record without the classes reads as one that has none."""
    crystal = SpellIndexCrystal(index_id="i", spellbook_id="b", selected_spell_id="s", member_spell_ids=["s"],
                                served_classes=rows)

    assert crystal.describe()["served_classes"] == (rows or [])
    crystal.cleanup()
    assert crystal.cleaned
