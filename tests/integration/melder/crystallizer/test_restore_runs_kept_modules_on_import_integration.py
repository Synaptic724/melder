"""
Integration: a load runs only the kept modules that the program would have run (GitHub #539), and a saved text runs only
when it matches its recorded hash.

Each test writes a small package, binds a class of it with source retention on, saves, deletes files and loads. A module
that runs appends its name to the environment variable KEPT_RAN, so the order of what ran can be read.
"""

import importlib
import json
import os
import shutil
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Dict, List, Optional, cast

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_loader_system.restore_engine import RestoreEngine
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.synthetic_module import SyntheticModule
from melder.nexus.nexus import Nexus
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration

MARK: str = "import os\nos.environ['KEPT_RAN'] = os.environ.get('KEPT_RAN', '') + {0!r}\n"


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
    """Give each test fresh singletons, its own checkpoint folder and an empty run marker."""
    from melder.crystallizer.asset_management import crystallizer_cache

    cache = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: cache),
    )
    monkeypatch.setenv("KEPT_RAN", "")
    monkeypatch.delenv("KEPT_FAIL", raising=False)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    _fresh_world()
    yield
    _fresh_world()


class Program:
    """A package of the user's program, written into a folder on the path."""

    def __init__(self, root: Path, files: Dict[str, str]) -> None:
        """
        Write the files under a package name that no other test has used.

        Args:
            root: The user source folder.
            files: File name inside the package -> text, with "{pkg}" standing for the package name.
        """
        self.root: Path = root
        self.name: str = f"kept_{uuid.uuid4().hex}"
        self.folder: Path = root / self.name
        self.folder.mkdir()
        for file_name, text in files.items():
            (self.folder / file_name).parent.mkdir(exist_ok=True)
            (self.folder / file_name).write_text(text.replace("{pkg}", self.name), encoding="utf-8")
        importlib.invalidate_caches()

    def module(self, short_name: str) -> str:
        """The full name of one module of the package."""
        return f"{self.name}.{short_name}"

    def forget(self) -> None:
        """Drop the package's modules, so that nothing is imported as in a new process."""
        for name in [name for name in sys.modules if name == self.name or name.startswith(self.name + ".")]:
            sys.modules.pop(name)


WIDGETS: str = (
    "from {pkg} import top\n" + MARK.format("widgets;") + "\n\n"
    "class Widget:\n"
    "    def run(self) -> str:\n"
    "        from {pkg} import late\n"
    "        return late.ANSWER\n"
)

PACKAGE: Dict[str, str] = {
    "__init__.py": "NAME = '{pkg}'\n",
    "top.py": MARK.format("top;") + "if os.environ.get('KEPT_FAIL'):\n    raise RuntimeError('top failed')\n",
    "late.py": MARK.format("late;") + "ANSWER = 'late ran'\n",
    "widgets.py": WIDGETS,
}


@pytest.fixture()
def user_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The user source folder, on the path."""
    root = tmp_path / "userland"
    root.mkdir()
    monkeypatch.syspath_prepend(str(root))
    return root


@pytest.fixture()
def program(user_root: Path) -> Iterator[Program]:
    """The package with a top import and a late one."""
    made = Program(user_root, PACKAGE)
    yield made
    made.forget()


def _activate(user_root: Path) -> Crystallizer:
    """Activate the crystallizer with source retention on and `user_root` as user source."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.with_user_source_root_paths((user_root,))
    configuration.with_retain_user_sources(True)
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _book(frame: str = "default") -> Spellbook:
    """A dynamic Book in `frame`, its configuration finalized before any bind."""
    configuration = SpellbookConfiguration(aether_frame=frame)
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    return Spellbook(aetheric_frame=frame, configuration=configuration)


def _save(user_root: Path, program: Program) -> str:
    """Bind the package's Widget, save the world, then run nothing of it in this process any more."""
    _activate(user_root)
    widgets = importlib.import_module(program.module("widgets"))
    book = _book()
    book.bind(spell=widgets.Widget, existence=Existence.unique, permissions="create", spellframe="widget")
    book.conjure(dynamic=True, name="root")
    checkpoint = Aether().crystallizer.create_checkpoint()
    Aether().crystallizer.flush_checkpoint(checkpoint)
    program.forget()
    os.environ["KEPT_RAN"] = ""
    return checkpoint


def _load(user_root: Path, checkpoint: str) -> Dict[str, object]:
    """Load the checkpoint in a new world."""
    _fresh_world()
    loader = _activate(user_root)
    loader.reload_cached_checkpoint(checkpoint)
    return loader.load_checkpoint(checkpoint)


def _reasons(report: Dict[str, object]) -> List[str]:
    """The reasons of a load report's shortfalls."""
    return [row["reason"] for row in cast(List[Dict[str, str]], report["shortfalls"])]


def _widget() -> object:
    """A Widget from the loaded root."""
    return Aether().get_conduit_by_name("root").meld(spellframe="widget")


def test_a_late_import_does_not_run_during_the_load_and_runs_at_its_first_use(
        user_root: Path, program: Program,
) -> None:
    """The load runs the bound class's module and what it imports at the top; the late one waits for its use."""
    checkpoint = _save(user_root, program)
    shutil.rmtree(program.folder)

    report = _load(user_root, checkpoint)

    assert report["status"] == "complete"
    assert os.environ["KEPT_RAN"] == "top;widgets;"
    assert program.module("late") not in sys.modules
    assert f"user_module_kept_ready_from_retained_source: {program.module('late')}" in _reasons(report)
    assert _widget().run() == "late ran"
    assert os.environ["KEPT_RAN"] == "top;widgets;late;"


def test_a_package_that_is_still_on_disk_is_not_replaced_by_a_shell(user_root: Path, program: Program) -> None:
    """Only the deleted module comes from the kept text; its package is the real one."""
    checkpoint = _save(user_root, program)
    (program.folder / "widgets.py").unlink()
    importlib.invalidate_caches()

    report = _load(user_root, checkpoint)

    assert report["status"] == "complete"
    assert sys.modules[program.name].NAME == program.name
    assert Path(sys.modules[program.name].__file__) == program.folder / "__init__.py"
    assert _widget().run() == "late ran"


def test_a_folder_without_an_init_that_is_still_on_disk_gets_no_shell(user_root: Path) -> None:
    """A namespace folder of another package is found on disk, so only its deleted module comes from the kept text."""
    library = Program(user_root, {
        "__init__.py": "NAME = '{pkg}'\n",
        "parts/helper.py": "ANSWER = 'from the kept text'\n",
        "parts/other.py": "OTHER = 1\n",
    })
    shop = Program(user_root, {
        "__init__.py": "NAME = '{pkg}'\n",
        "widgets.py": "class Widget:\n    def run(self) -> str:\n        from "
                      + library.name + ".parts import helper\n        return helper.ANSWER\n",
    })
    try:
        _activate(user_root)
        widgets = importlib.import_module(shop.module("widgets"))
        book = _book()
        book.bind(spell=widgets.Widget, existence=Existence.unique, permissions="create", spellframe="widget")
        book.conjure(dynamic=True, name="root")
        checkpoint = Aether().crystallizer.create_checkpoint()
        Aether().crystallizer.flush_checkpoint(checkpoint)
        shop.forget()
        library.forget()
        (shop.folder / "widgets.py").unlink()
        (library.folder / "parts" / "helper.py").unlink()
        importlib.invalidate_caches()

        assert _load(user_root, checkpoint)["status"] == "complete"
        assert _widget().run() == "from the kept text"
        assert not isinstance(sys.modules[library.module("parts")], SyntheticModule)
    finally:
        shop.forget()
        library.forget()


def test_modules_that_import_each_other_load(user_root: Path) -> None:
    """A circle of top imports between kept modules loads as it runs from files."""
    made = Program(user_root, {
        "__init__.py": "NAME = '{pkg}'\n",
        "one.py": "from {pkg} import two\n\n\nclass Widget:\n    def run(self) -> str:\n        return two.BACK\n",
        "two.py": "from {pkg} import one\nBACK = 'circle'\n",
    })
    try:
        _activate(user_root)
        one = importlib.import_module(made.module("one"))
        book = _book()
        book.bind(spell=one.Widget, existence=Existence.unique, permissions="create", spellframe="widget")
        book.conjure(dynamic=True, name="root")
        checkpoint = Aether().crystallizer.create_checkpoint()
        Aether().crystallizer.flush_checkpoint(checkpoint)
        made.forget()
        shutil.rmtree(made.folder)

        assert _load(user_root, checkpoint)["status"] == "complete"
        assert _widget().run() == "circle"
    finally:
        made.forget()


def test_a_parent_folder_that_is_gone_gets_an_empty_package(user_root: Path) -> None:
    """A namespace package has no text of its own, so a deleted one is stood in for."""
    made = Program(user_root, {
        "widgets.py": "class Widget:\n    def run(self) -> str:\n        return 'namespace'\n",
    })
    try:
        _activate(user_root)
        widgets = importlib.import_module(made.module("widgets"))
        book = _book()
        book.bind(spell=widgets.Widget, existence=Existence.unique, permissions="create", spellframe="widget")
        book.conjure(dynamic=True, name="root")
        checkpoint = Aether().crystallizer.create_checkpoint()
        Aether().crystallizer.flush_checkpoint(checkpoint)
        made.forget()
        shutil.rmtree(made.folder)

        assert _load(user_root, checkpoint)["status"] == "complete"
        assert _widget().run() == "namespace"
    finally:
        made.forget()


def test_a_kept_module_that_fails_when_it_runs_is_reported_by_the_import_that_needs_it(
        user_root: Path, program: Program, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A top import that raises fails the class's import, which the report names."""
    checkpoint = _save(user_root, program)
    shutil.rmtree(program.folder)
    monkeypatch.setenv("KEPT_FAIL", "1")

    report = _load(user_root, checkpoint)

    failed = [reason for reason in _reasons(report) if reason.startswith("hydration_failed")]
    assert failed and "top failed" in failed[0]
    assert program.module("widgets") not in sys.modules


def test_a_load_that_fails_leaves_no_kept_module_behind(
        user_root: Path, program: Program, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The load's teardown unregisters the kept modules, run or not."""
    checkpoint = _save(user_root, program)
    shutil.rmtree(program.folder)

    def refuse(*_: object) -> None:
        """Fail the load after its binds."""
        raise ValueError("conjure refused by the test")

    monkeypatch.setattr(RestoreEngine, "_conjure_for_book", refuse)

    with pytest.raises(RuntimeError, match="restore failed"):
        _load(user_root, checkpoint)

    for name in (program.name, program.module("widgets"), program.module("late")):
        assert name not in sys.modules
        assert SyntheticModule.build_registered_spec(name) is None


def _captured(user_root: Path, program: Program) -> Dict[str, object]:
    """Save a world and capture the graft record of the Widget index, through JSON."""
    _activate(user_root)
    widgets = importlib.import_module(program.module("widgets"))
    book = _book()
    spell_id = book.bind(spell=widgets.Widget, existence=Existence.unique, permissions="create", spellframe="widget")
    root = book.conjure(dynamic=True, name="root")
    index_id = root.get_spell_by_spell_id(spell_id).spell_index.id
    record = json.loads(json.dumps(Aether().crystallizer.capture_index_graft(index_id)))
    root.cleanup()
    book.cleanup()
    program.forget()
    os.environ["KEPT_RAN"] = ""
    return record


def _grafted(user_root: Path, record: Dict[str, object]) -> Dict[str, object]:
    """Graft the record onto a new host root "host" in a frame of its own."""
    _fresh_world()
    _activate(user_root)
    host = _book("host")
    host.conjure(dynamic=True, name="host")
    return Aether().crystallizer.graft_index(record, host)


def test_a_graft_runs_no_late_import_either(user_root: Path, program: Program) -> None:
    """A graft makes the kept modules importable and runs none of its own."""
    record = _captured(user_root, program)
    shutil.rmtree(program.folder)

    report = _grafted(user_root, record)

    assert report["status"] == "complete"
    assert os.environ["KEPT_RAN"] == "top;widgets;"
    assert program.module("late") not in sys.modules


def _altered(record: Dict[str, object], module_name: str, text: Optional[str] = None) -> Dict[str, object]:
    """Change one kept module's text in every member of the record, and leave its hash."""
    for member in cast(Dict[str, Dict[str, object]], record["members"]).values():
        sources = cast(Dict[str, Dict[str, object]], member["payload"]["user_module_sources"])
        sources[module_name]["source_text"] = text or (MARK.format("altered;") + "ANSWER = 'altered'\n")
    return record


def test_a_saved_text_that_does_not_match_its_hash_is_not_run(user_root: Path, program: Program) -> None:
    """An altered kept module is left out and named; nothing of it runs, at the load or later."""
    record = _altered(_captured(user_root, program), program.module("late"))
    shutil.rmtree(program.folder)

    report = _grafted(user_root, record)

    reasons = [row["reason"] for row in cast(List[Dict[str, str]], report["shortfalls"])]
    assert f"kept_source_not_run_hash_mismatch: {program.module('late')}" in reasons
    with pytest.raises(ImportError):
        Aether().get_conduit_by_name("host", "host").meld(spellframe="widget").run()
    assert "altered;" not in os.environ["KEPT_RAN"]


def test_a_synthetic_text_that_does_not_match_its_hash_is_not_run(user_root: Path) -> None:
    """The synthetic lane compares the same way, also for a load that skips the refusal of the preflight."""
    name = f"synthetic_{uuid.uuid4().hex}"
    text = "class Widget:\n    pass\n"
    module = SyntheticModule(
        module_name=name, spell_crystal_id="unbound_codegen", source_text=text,
        source_sha256=SyntheticModule._hash_source_text(text), binding_signature="codegen_materialized",
        parent_name=None, is_package=False,
    )
    module.materialize(install_import_hook=True)
    _activate(user_root)
    book = _book()
    book.bind(spell=module.Widget, existence=Existence.unique, permissions="create", spellframe="widget")
    book.conjure(dynamic=True, name="root")
    recorder = Aether().crystallizer
    checkpoint = recorder.create_checkpoint()
    detached = recorder._persistence_system.detach_profile_chain(checkpoint)
    chain = json.loads(json.dumps(detached["chain"]))
    for payload in chain[0]["payloads"]["spell_crystal"].values():
        payload["synthetic_module_sources"][name]["source_text"] = MARK.format("altered;") + text
    module.cleanup()
    _fresh_world()
    os.environ["KEPT_RAN"] = ""

    engine = RestoreEngine(profile_name="default", checkpoint_ids=[checkpoint], chain=chain)
    try:
        report = engine.restore().describe()
    finally:
        engine.cleanup()

    reasons = [row["reason"] for row in cast(List[Dict[str, str]], report["shortfalls"])]
    assert f"kept_source_not_run_hash_mismatch: {name}" in reasons
    assert os.environ["KEPT_RAN"] == ""


@pytest.mark.parametrize(
    "text, saved_hash, matches",
    [
        ("x = 1\n", SyntheticModule._hash_source_text("x = 1\n"), True),
        ("x = 2\n", SyntheticModule._hash_source_text("x = 1\n"), False),
        ("x = 1\n", "", False),
    ],
    ids=["as saved", "altered", "no hash"],
)
def test_source_matches_compares_a_text_with_its_saved_hash(text: str, saved_hash: str, matches: bool) -> None:
    """Only the text that the hash was taken from matches."""
    assert SyntheticModule.source_matches(text, saved_hash) is matches
