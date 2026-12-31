"""
Integration: a saved world that hot-swapped a class from a file loads again (GitHub #621).

A save keeps a file class's module and name, so a load rebuilds every saved version of one name from the one class that
the file holds. Only one of them can be bound. The one that the file holds is, the others are left out and named in the
report, and everything else loads. When the selected version is the one left out, the version built from the file is
selected. A graft of such an index does the same.
"""

import hashlib
import importlib
import json
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, cast

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.synthetic_module import SyntheticModule
from melder.nexus.nexus import Nexus
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration

WIDGET_SOURCE: str = "class Widget:\n    def run(self) -> int:\n        return {0}\n"

DRIVERS = pytest.mark.parametrize("in_parallel", [False, True], ids=["one thread", "parallel"])


class Neighbour:
    """A class beside the swapped one, which every load must still give back."""


class Program:
    """One module of a user's program that the test rewrites, as the user edits theirs."""

    def __init__(self, root: Path) -> None:
        """
        Name a module that no other test has imported.

        Args:
            root: The folder that holds the program's source.
        """
        self.root: Path = root
        self.name: str = f"hot_swapped_{uuid.uuid4().hex}"
        self.path: Path = root / f"{self.name}.py"

    def write(self, number: int) -> Any:
        """
        Write version `number` of `Widget` into the module and import it, as an edit and a reload do.

        Args:
            number: What `Widget().run()` returns in this version.

        Returns:
            Any: The module.
        """
        return self.write_source(WIDGET_SOURCE.format(number))

    def write_source(self, source: str) -> Any:
        """
        Put `source` into the module's file and import it, or reload it when it is imported already.

        Args:
            source: The module's whole text.

        Returns:
            Any: The module.
        """
        self.path.write_text(source, encoding="utf-8")
        importlib.invalidate_caches()
        module = sys.modules.get(self.name)
        return importlib.import_module(self.name) if module is None else importlib.reload(module)

    def forget(self) -> None:
        """Drop the imported module, so that the next import reads the file, as a new process does."""
        sys.modules.pop(self.name, None)


def _fresh_world() -> None:
    """Reset the runtime's singletons, as a new process would."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def isolated_world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Give each test fresh singletons and a checkpoint folder of its own."""
    from melder.crystallizer.asset_management import crystallizer_cache

    cache = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: cache),
    )
    _fresh_world()
    yield
    _fresh_world()


@pytest.fixture()
def program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Program]:
    """A program of one module in a folder on the path, with no compiled files that could be read for an edit."""
    root = tmp_path / "userland"
    root.mkdir()
    monkeypatch.syspath_prepend(str(root))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    made = Program(root)
    yield made
    made.forget()


def _activate(program: Program, in_parallel: bool = True, retain: bool = False) -> Crystallizer:
    """
    Activate the crystallizer with the program's folder as its user source.

    Args:
        program: The program whose folder counts as user source.
        in_parallel: Whether a load builds on several threads.
        retain: Whether a save keeps the source text.

    Returns:
        Crystallizer: The activated crystallizer.
    """
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.with_user_source_root_paths((program.root,))
    configuration.with_retain_user_sources(retain)
    configuration.set_property("restore_parallel_enabled", in_parallel)
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _book(frame: str = "default") -> Spellbook:
    """
    Build one dynamic Spellbook, its configuration finalized before any bind.

    Args:
        frame: The frame it binds in.

    Returns:
        Spellbook: The Book, not conjured.
    """
    configuration = SpellbookConfiguration(aether_frame=frame)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def _root(name: str, *bindings: Tuple[type, str], frame: str = "default") -> Tuple[Conduit, List[str]]:
    """
    Conjure a dynamic root whose own Book binds each class under its spellframe.

    Args:
        name: The root's name.
        *bindings: Each class with the spellframe it is bound under.
        frame: The frame.

    Returns:
        Tuple[Conduit, List[str]]: The root and the spell ids, in the order of the bindings.
    """
    book = _book(frame)
    ids = [
        book.bind(spell=thing, spellframe=spellframe, existence=Existence.unique, permissions="create")
        for thing, spellframe in bindings
    ]
    return book.conjure(dynamic=True, name=name), ids


def _swapped(program: Program, versions: int, selected: int) -> Tuple[Spellbook, Conduit, List[str]]:
    """
    Bind `Widget`, then edit, reload and stage it until the index holds `versions` of it, and select one.

    Args:
        program: The program whose module holds `Widget`.
        versions: How many versions the index gets.
        selected: The number of the version that is selected when the world is saved.

    Returns:
        Tuple[Spellbook, Conduit, List[str]]: The Book, its root "root" and the spell ids, by version.
    """
    book = _book()
    ids = [book.bind(spell=program.write(1).Widget, spellframe="widget", existence=Existence.unique,
                     permissions="create")]
    root = book.conjure(dynamic=True, name="root")
    index = root.get_spell_by_spell_id(ids[0]).spell_index
    for number in range(2, versions + 1):
        ids.append(root.bind_inactive(
            spell=program.write(number).Widget, spell_index=index, spellframe="widget", existence=Existence.unique,
            permissions="create",
        ))
    if selected != 1:
        root.notch_spell(spell_index=index, spell_id=ids[selected - 1])
    return book, root, ids


def _saved() -> str:
    """Save the live world and return its checkpoint id."""
    recorder = Aether().crystallizer
    checkpoint = recorder.create_checkpoint()
    recorder.flush_checkpoint(checkpoint)
    return checkpoint


def _loaded(program: Program, checkpoint: str, in_parallel: bool = True, retain: bool = False) -> Dict[str, object]:
    """
    Load the checkpoint as a new process would.

    Args:
        program: The program, whose module the load imports again.
        checkpoint: What `_saved` returned.
        in_parallel: Whether the load builds on several threads.
        retain: Whether the loading crystallizer keeps source text.

    Returns:
        Dict[str, object]: The load report.
    """
    program.forget()
    _fresh_world()
    recorder = _activate(program, in_parallel, retain)
    recorder.reload_cached_checkpoint(checkpoint)
    return recorder.load_checkpoint(checkpoint)


def _rows(report: Dict[str, object], reason: str) -> List[str]:
    """The keys of the report's shortfalls whose reason starts with `reason`, sorted."""
    rows = cast(List[Dict[str, str]], report["shortfalls"])
    return sorted(row["key"] for row in rows if row["reason"].startswith(reason))


def _named(name: str, frame: str = "default") -> Conduit:
    """The live conduit of that name."""
    return cast(Conduit, Aether().get_conduit_by_name(name, frame))


@DRIVERS
@pytest.mark.parametrize("versions, selected", [(2, 2), (2, 1), (3, 3), (3, 2), (3, 1)])
def test_the_version_the_file_holds_loads_and_the_others_are_left_out(
        program: Program, versions: int, selected: int, in_parallel: bool,
) -> None:
    """The index comes back with the file's version alone, selected, and the report names every other one."""
    _activate(program)
    _, _, ids = _swapped(program, versions, selected)

    report = _loaded(program, _saved(), in_parallel)

    assert report["status"] == "complete"
    root = _named("root")
    assert root.meld(spellframe="widget").run() == versions
    index = root.get_spell_by_spell_id(ids[-1]).spell_index
    assert index.selected_spell_id == ids[-1]
    assert set(index.spells_in_index()) == {ids[-1]}
    assert _rows(report, "version_left_out") == sorted(ids[:-1])
    assert bool(_rows(report, "selected_version_left_out")) is (selected != versions)


@DRIVERS
def test_a_file_edited_after_the_save_builds_the_selected_version_from_it(program: Program, in_parallel: bool) -> None:
    """No saved version is the file's, so the selected one's binding is built from it and keeps the selection."""
    _activate(program)
    _, _, ids = _swapped(program, 2, 1)
    checkpoint = _saved()
    program.write(3)

    report = _loaded(program, checkpoint, in_parallel)

    root = _named("root")
    assert root.meld(spellframe="widget").run() == 3
    live = cast(Dict[str, str], report["identity_map"])[ids[0]]
    assert root.get_spell_by_spell_id(live).spell_index.selected_spell_id == live
    assert _rows(report, "version_left_out") == [ids[1]]
    assert _rows(report, "selected_version_left_out") == []


@DRIVERS
def test_a_deleted_file_comes_back_as_the_selected_version(program: Program, in_parallel: bool) -> None:
    """With the source kept and the file gone, the selected version's text is what rebuilds the module."""
    _activate(program, retain=True)
    _, _, ids = _swapped(program, 2, 1)
    checkpoint = _saved()
    program.path.unlink()

    report = _loaded(program, checkpoint, in_parallel, retain=True)

    assert _named("root").meld(spellframe="widget").run() == 1
    assert _rows(report, "version_left_out") == [ids[1]]


@DRIVERS
def test_a_book_that_holds_the_files_version_keeps_it_over_an_earlier_book(
        program: Program, in_parallel: bool,
) -> None:
    """Two Books bound the class before and after the edit: the second one's is the file's and is the one built."""
    _activate(program)
    _, first_ids = _root("first", (Neighbour, "neighbour"), (program.write(1).Widget, "widget"))
    _root("second", (program.write(2).Widget, "newer"))

    report = _loaded(program, _saved(), in_parallel)

    assert report["status"] == "complete"
    assert _named("second").meld(spellframe="newer").run() == 2
    assert isinstance(_named("first").meld(spellframe="neighbour"), Neighbour)
    assert _rows(report, "version_left_out") == [first_ids[1]]


@DRIVERS
def test_with_per_frame_spell_ids_each_frame_keeps_its_own_version(program: Program, in_parallel: bool) -> None:
    """Two frames may each bind the class, so neither version is left out."""
    _activate(program)
    Aether().activate(AetherConfiguration().with_defaults().with_process_wide_unique_spell_ids(False).activate())
    _root("one", (program.write(1).Widget, "widget"), frame="one")
    _root("two", (program.write(2).Widget, "widget"), frame="two")

    report = _loaded(program, _saved(), in_parallel)

    assert _rows(report, "version_left_out") == []
    assert _named("one", "one").meld(spellframe="widget").run() == 2
    assert _named("two", "two").meld(spellframe="widget").run() == 2


@DRIVERS
@pytest.mark.parametrize("lent", [(1,), (1, 2)], ids=["the left-out version", "both versions"])
def test_a_borrower_of_a_left_out_version_gets_the_files_version(
        program: Program, lent: Sequence[int], in_parallel: bool,
) -> None:
    """A loan made of the old version goes to the file's version; one made of both keeps the file version's own."""
    _activate(program)
    _, lender, ids = _swapped(program, 2, 1)
    borrower, _ = _root("borrower")
    borrower.link(lender)
    with borrower.transaction("link", conduits=[lender, borrower]):
        for number in lent:
            borrower.add_spell_to_contract(
                spell_id=ids[number - 1], conduit=lender, permissions="create" if number == 1 else "read",
            )

    report = _loaded(program, _saved(), in_parallel)

    assert report["status"] == "complete"
    assert _named("borrower").meld(spellframe="widget").run() == 2


@DRIVERS
def test_a_cluster_share_of_a_left_out_version_lends_the_files_version(program: Program, in_parallel: bool) -> None:
    """A share made by hand of the old version reaches the member as the file's version."""
    _activate(program)
    _, lender, ids = _swapped(program, 2, 1)
    member, _ = _root("member")
    member.link(lender)
    cloud = lender.get_conduit_cloud()
    cloud.create_cluster("team")
    for conduit in (lender, member):
        cloud.add_conduit_to_cluster(conduit, "team")
    cloud.get_cluster("team").add_and_share_spell(lender, lender.get_spell_by_spell_id(ids[0]))

    report = _loaded(program, _saved(), in_parallel)

    assert report["status"] == "complete"
    assert _named("member").meld(spellframe="widget").run() == 2


@DRIVERS
def test_versions_that_keep_their_own_code_load_as_before(program: Program, in_parallel: bool) -> None:
    """Versions made as synthetic modules are all rebuilt: none is left out."""
    names = [f"synthetic_{uuid.uuid4().hex}" for _ in range(2)]
    made: List[type] = []
    for number, name in enumerate(names, start=1):
        source = WIDGET_SOURCE.format(number)
        module = SyntheticModule(
            module_name=name, spell_crystal_id="unbound_codegen", source_text=source,
            source_sha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),
            binding_signature="codegen_materialized", parent_name=None, is_package=False,
        )
        module.materialize(install_import_hook=True)
        made.append(module.Widget)
    _activate(program)
    root, ids = _root("root", (made[0], "widget"))
    index = root.get_spell_by_spell_id(ids[0]).spell_index
    ids.append(root.bind_inactive(
        spell=made[1], spell_index=index, spellframe="widget", existence=Existence.unique, permissions="create",
    ))
    checkpoint = _saved()
    for name in names:
        sys.modules.pop(name, None)

    try:
        report = _loaded(program, checkpoint, in_parallel)

        assert _rows(report, "version_left_out") == []
        assert set(_named("root").get_spell_by_spell_id(ids[0]).spell_index.spells_in_index()) == set(ids)
        assert _named("root").meld(spellframe="widget").run() == 1
    finally:
        for name in names:
            sys.modules.pop(name, None)


@DRIVERS
def test_versions_under_other_class_names_load_as_before(program: Program, in_parallel: bool) -> None:
    """A later version with a name of its own is its own class in the file, so both are rebuilt."""
    module = program.write_source(WIDGET_SOURCE.format(1) + "\n\nclass Gadget:\n    def run(self) -> int:\n"
                                  "        return 2\n")
    _activate(program)
    root, ids = _root("root", (module.Widget, "widget"))
    index = root.get_spell_by_spell_id(ids[0]).spell_index
    ids.append(root.bind_inactive(
        spell=module.Gadget, spell_index=index, spellframe="widget", existence=Existence.unique, permissions="create",
    ))
    root.notch_spell(spell_index=index, spell_id=ids[1])

    report = _loaded(program, _saved(), in_parallel)

    assert _rows(report, "version_left_out") == []
    assert set(_named("root").get_spell_by_spell_id(ids[1]).spell_index.spells_in_index()) == set(ids)
    assert _named("root").meld(spellframe="widget").run() == 2


def _captured_and_released(program: Program, selected: int) -> Tuple[Dict[str, object], List[str]]:
    """
    Capture the graft record of a two-version index, then clean up the world that recorded it.

    Args:
        program: The program whose module holds `Widget`.
        selected: The number of the version selected at the capture.

    Returns:
        Tuple[Dict[str, object], List[str]]: The record, through JSON, and the spell ids by version.
    """
    recorder = _activate(program)
    book, root, ids = _swapped(program, 2, selected)
    index_id = root.get_spell_by_spell_id(ids[selected - 1]).spell_index.id
    record = json.loads(json.dumps(recorder.capture_index_graft(index_id)))
    root.cleanup()
    book.cleanup()
    program.forget()
    return record, ids


def _graft_rows(report: Dict[str, object], reason: str) -> List[str]:
    """The members named by the graft report's shortfalls whose reason starts with `reason`."""
    rows = cast(List[Dict[str, str]], report["shortfalls"])
    return [row["member"] for row in rows if row["reason"].startswith(reason)]


@pytest.mark.parametrize("selected", [1, 2])
def test_a_graft_binds_the_files_version_and_leaves_the_other_out(program: Program, selected: int) -> None:
    """A fresh graft anchors on the file's version whichever one was selected."""
    record, ids = _captured_and_released(program, selected)
    host = _book("host")
    conduit = host.conjure(dynamic=True, name="host")

    report = Aether().crystallizer.graft_index(record, host)

    assert (report["members_bound"], report["members_parked"]) == (1, 0)
    assert conduit.meld(spellframe="widget").run() == 2
    assert _graft_rows(report, "version_left_out") == [ids[0]]
    assert _graft_rows(report, "selected_version_left_out") == ([ids[0]] if selected == 1 else [])


def test_a_merge_that_adopts_a_left_out_selection_adopts_the_files_version(program: Program) -> None:
    """Merged into the host's own index, the recorded selection is the version built from the file."""
    record, ids = _captured_and_released(program, 1)
    host = _book("host")
    host_id = host.bind(spell=Neighbour, spellframe="widget", existence=Existence.unique, permissions="create")
    conduit = host.conjure(dynamic=True, name="host")
    target = conduit.get_spell_by_spell_id(host_id).spell_index

    report = Aether().crystallizer.graft_index(record, host, merge_into_index=target, adopt_recorded_selection=True)

    assert (report["members_parked"], report["selection_adopted"]) == (1, True)
    assert conduit.meld(spellframe="widget").run() == 2
    assert _graft_rows(report, "version_left_out") == [ids[0]]


def test_a_merge_into_an_index_that_holds_the_files_version_adds_nothing(program: Program) -> None:
    """The host holds the file's version already, so the old one is left out and the rest is skipped as resident."""
    record, ids = _captured_and_released(program, 2)
    host = _book("host")
    host_id = host.bind(
        spell=program.write(2).Widget, spellframe="widget", existence=Existence.unique, permissions="create",
    )
    conduit = host.conjure(dynamic=True, name="host")
    target = conduit.get_spell_by_spell_id(host_id).spell_index

    report = Aether().crystallizer.graft_index(record, host, merge_into_index=target, skip_resident=True)

    assert (report["members_parked"], report["skipped_resident"]) == (0, [ids[1]])
    assert _graft_rows(report, "version_left_out") == [ids[0]]


@DRIVERS
def test_a_file_that_no_longer_has_the_class_is_reported_once(program: Program, in_parallel: bool) -> None:
    """Nothing can be built when the class is gone: the selected version's import failure is one row, not two."""
    _activate(program)
    _, _, ids = _swapped(program, 2, 1)
    checkpoint = _saved()
    program.write_source("class Renamed:\n    pass\n")

    report = _loaded(program, checkpoint, in_parallel)

    assert _rows(report, "hydration_failed") == [ids[0]]
    assert _rows(report, "version_left_out") == []


@DRIVERS
def test_a_loan_of_a_version_another_book_replaced_is_left_out_and_named(
        program: Program, in_parallel: bool,
) -> None:
    """The file's version is another Book's, so the lender has nothing to lend in the old one's place."""
    _activate(program)
    lender, first_ids = _root("first", (program.write(1).Widget, "widget"))
    _root("second", (program.write(2).Widget, "newer"))
    borrower, _ = _root("borrower")
    borrower.link(lender)
    with borrower.transaction("link", conduits=[lender, borrower]):
        borrower.add_spell_to_contract(spell_id=first_ids[0], conduit=lender)

    report = _loaded(program, _saved(), in_parallel)

    assert report["status"] == "complete"
    assert len(_rows(report, "loan_of_left_out_version")) == 1
    assert _named("second").meld(spellframe="newer").run() == 2


def test_a_graft_from_a_deleted_file_is_built_from_the_selected_versions_kept_source(program: Program) -> None:
    """The selected version's kept text rebuilds the module, so that version is the one grafted."""
    recorder = _activate(program, retain=True)
    book, root, ids = _swapped(program, 2, 1)
    index_id = root.get_spell_by_spell_id(ids[0]).spell_index.id
    record = json.loads(json.dumps(recorder.capture_index_graft(index_id)))
    root.cleanup()
    book.cleanup()
    program.forget()
    program.path.unlink()
    host = _book("host")
    conduit = host.conjure(dynamic=True, name="host")

    report = Aether().crystallizer.graft_index(record, host)

    assert conduit.meld(spellframe="widget").run() == 1
    assert _graft_rows(report, "version_left_out") == [ids[1]]
    assert _graft_rows(report, "user_module_kept_ready") == [ids[0]]


def test_a_graft_of_versions_that_cannot_be_imported_is_refused_as_before(program: Program) -> None:
    """With no file and no kept source there is no anchor, and the graft says so."""
    record, _ = _captured_and_released(program, 1)
    program.path.unlink()
    host = _book("host")
    host.conjure(dynamic=True, name="host")

    with pytest.raises(ValueError, match="could not hydrate"):
        Aether().crystallizer.graft_index(record, host)
