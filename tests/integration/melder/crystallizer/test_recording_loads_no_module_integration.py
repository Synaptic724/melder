"""
Integration: recording a class loads none of the program's modules (GitHub #537).

To save what a class needs, the Crystallizer reads the import lines of its module, and of the program's modules that
this one needs. Until 0.2.8365, it asked Python about each name behind a `from ... import`, and Python loads the module
in between. So a bind ran code that the program hadn't asked for.
"""
import shutil
import threading
from pathlib import Path
from typing import Dict, Iterator, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_analysis.crystal_analyzer import CrystalAnalyzer
from melder.crystallizer.crystal_analysis.module_answer_cache import ModuleAnswerCache
from tests._made_up_programs_support import MadeUpProgram
from tests._threads_beside_changes_support import Threads, new_book, reset_aether


def late_imports() -> Dict[str, Tuple[Dict[str, str], Dict[str, List[str]]]]:
    """
    Name the ways in which a program imports a module late, or never.

    Returns:
        Dict[str, Tuple[Dict[str, str], Dict[str, List[str]]]]: For each way, the files, and what the record says that
            their modules need. The class that gets bound is `shop.main.A`.
    """
    return {
        "from ... import in a method": (
            {"shop/__init__.py": "", "shop/heavy.py": "def draw(): ...\n",
             "shop/main.py": "class A:\n    def go(self):\n        from shop.heavy import draw\n"},
            {"shop.main": ["shop.heavy"], "shop.heavy": []},
        ),
        "under TYPE_CHECKING": (
            {"shop/__init__.py": "", "shop/types.py": "class Big: ...\n",
             "shop/main.py": "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from shop.types import Big\n"
                             "class A: ...\n"},
            {"shop.main": ["typing", "shop.types"], "shop.types": []},
        ),
        "in another module that the class needs": (
            {"shop/__init__.py": "", "shop/far.py": "def x(): ...\n",
             "shop/near.py": "def y():\n    from shop.far import x\n",
             "shop/main.py": "import shop.near\nclass A: ...\n"},
            {"shop.main": ["shop.near"], "shop.near": ["shop.far"], "shop.far": []},
        ),
        "a dotted import": (
            {"shop/__init__.py": "", "shop/tools/__init__.py": "", "shop/tools/deep.py": "",
             "shop/main.py": "class A:\n    def go(self):\n        import shop.tools.deep\n"},
            {"shop.main": ["shop.tools.deep"], "shop.tools.deep": []},
        ),
        "a module with a relative import": (
            {"shop/__init__.py": "", "shop/parts.py": "def draw(): ...\n", "shop/heavy.py": "from .parts import draw\n",
             "shop/main.py": "class A:\n    def go(self):\n        from shop.heavy import draw\n"},
            {"shop.main": ["shop.heavy"], "shop.heavy": ["shop.parts"], "shop.parts": []},
        ),
        "a name and a module of one package": (
            {"shop/__init__.py": "", "shop/pdf/__init__.py": "from .page import Page\n",
             "shop/pdf/page.py": "class Page: ...\n",
             "shop/main.py": "class A:\n    def go(self):\n        from shop.pdf import Page, page\n"},
            {"shop.main": ["shop.pdf.page", "shop.pdf"], "shop.pdf": ["shop.pdf.page"], "shop.pdf.page": []},
        ),
        "folders without __init__.py": (
            {"shop/a/b/c.py": "thing = 1\n",
             "shop/main.py": "class A:\n    def go(self):\n        from shop.a.b.c import thing\n"
                             "        from shop.a.b import c\n"},
            {"shop.main": ["shop.a.b.c", "shop.a.b"], "shop.a.b.c": [], "shop.a.b": []},
        ),
        "a module that can't be loaded here": (
            {"shop/__init__.py": "", "shop/plot.py": "import not_installed_anywhere\n",
             "shop/main.py": "class A:\n    def go(self):\n        from shop.plot import draw\n"},
            {"shop.main": ["shop.plot"], "shop.plot": ["not_installed_anywhere"], "not_installed_anywhere": []},
        ),
    }


@pytest.fixture
def program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUpProgram]:
    """
    A program whose modules leave a mark when they run, and a fresh Aether whose Crystallizer records.

    The Aether comes second. The Crystallizer takes the modules below the working directory for the user's own, and it
    looks where that is when it's switched on.
    """
    made_up = MadeUpProgram(tmp_path, monkeypatch)
    _new_recording()
    yield made_up
    made_up.forget()
    _forget_modules()
    reset_aether()


def _forget_modules() -> None:
    """Drop what the Crystallizer remembers about modules between two saves."""
    ModuleAnswerCache._clear_for_tests()
    CrystalAnalyzer._clear_memoized_module_facts_for_tests()


def _new_recording() -> None:
    """Begin again with an Aether that records, and with nothing remembered about any module."""
    _forget_modules()
    reset_aether()
    Aether().crystallizer.activate(CrystallizerConfiguration().with_defaults().activate())


def _dynamic_book() -> Spellbook:
    """
    Make the first Spellbook of a dynamic frame.

    Returns:
        Spellbook: The Book. Only what a dynamic frame binds is recorded.
    """
    book = new_book("saved")
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=False, ai_native=False,
    )
    return book


def _module_world(spell_id: str) -> Dict[str, object]:
    """
    Read what the record of a class says about modules.

    Args:
        spell_id: The class's spell_id.

    Returns:
        Dict[str, object]: Every part of the record that comes from reading modules.
    """
    crystal = Aether().crystallizer.get_spell_crystal(spell_id)
    assert crystal is not None
    described = crystal.describe()
    parts = (
        "module_targets", "module_to_kind", "module_to_path", "module_to_extension", "module_to_direct_dependencies",
        "module_load_order", "ast_import_targets_by_module", "ast_from_import_targets_by_module", "export_surfaces",
        "physical_module_fingerprints", "distribution_provenance", "walk_errors",
    )
    return {part: described[part] for part in parts}


@pytest.mark.parametrize("way", late_imports())
def test_a_bind_ran_a_module_that_the_program_imports_late(program: MadeUpProgram, way: str) -> None:
    """The record has the module all the same: it's found, and read from its file."""
    files, needs = late_imports()[way]
    program.write(files)
    shop = program.load("shop.main")
    before = program.ran()

    spell_id = _dynamic_book().bind(spell=shop.A, existence="unique")

    assert program.ran() == before
    recorded = _module_world(spell_id)["module_to_direct_dependencies"]
    assert isinstance(recorded, dict)
    assert {module: recorded[module] for module in needs} == needs


@pytest.mark.parametrize("way", late_imports())
def test_the_record_is_the_same_whether_the_modules_are_loaded_or_not(program: MadeUpProgram, way: str) -> None:
    """Where they lie, the fingerprints of their texts, what they need, and the spell_id."""
    program.write(late_imports()[way][0])
    unloaded_id = _dynamic_book().bind(spell=program.load("shop.main").A, existence="unique")
    unloaded = _module_world(unloaded_id)

    program.forget()
    _new_recording()
    for module in program.modules():
        try:
            program.load(module)
        except ModuleNotFoundError as error:
            assert error.name == "not_installed_anywhere"
    loaded_id = _dynamic_book().bind(spell=program.load("shop.main").A, existence="unique")

    assert unloaded_id == loaded_id
    assert unloaded == _module_world(loaded_id)


def test_a_bind_ended_the_program_when_a_method_imports_a_script(program: MadeUpProgram) -> None:
    """A script without a guard ends the program when it's loaded, and that's its right. But nobody has loaded it."""
    program.write({
        "shop/__init__.py": "", "shop/run.py": "raise SystemExit('the script has ended the program')\n",
        "shop/main.py": "class A:\n    def go(self):\n        from shop.run import main\n",
    })
    shop = program.load("shop.main")

    spell_id = _dynamic_book().bind(spell=shop.A, existence="unique")

    assert "shop.run" not in program.ran()
    assert "shop.run" in str(_module_world(spell_id)["module_targets"])


def test_a_bind_and_an_import_waited_for_each_other(
        program: MadeUpProgram, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    One thread loads a module that binds a class of its own. Another one binds a class that imports this module late.

    The import waits until the other bind has finished. The bind waited until the import had finished, for 30 seconds.
    Then the import failed.
    """
    program.write({
        "shop/__init__.py": "", "shop/world.py": "",
        "shop/plugin.py": "from shop import world\nclass Plugin: ...\ndef draw(): ...\nworld.loading.set()\n"
                          "assert world.go_on.wait(20)\nworld.book.bind(spell=Plugin, existence='unique')\n",
        "shop/main.py": "class A:\n    def go(self):\n        from shop.plugin import draw\n",
    })
    world, shop = program.load("shop.world"), program.load("shop.main")
    loading, go_on, book = threading.Event(), threading.Event(), _dynamic_book()
    monkeypatch.setattr(world, "loading", loading, raising=False)
    monkeypatch.setattr(world, "go_on", go_on, raising=False)
    monkeypatch.setattr(world, "book", book, raising=False)
    book.bind(spell=type("First", (), {"__module__": "shop.world"}), existence="unique")
    analyze = CrystalAnalyzer._walk_module_dependencies

    def analyze_beside_the_import(analyzer: CrystalAnalyzer, **what: object) -> None:
        """Let the import go on as soon as the bind reads modules."""
        go_on.set()
        analyze(analyzer, **what)

    monkeypatch.setattr(CrystalAnalyzer, "_walk_module_dependencies", analyze_beside_the_import)
    with Threads() as threads:
        threads.start(lambda: program.load("shop.plugin"), "the import")
        assert loading.wait(20)
        threads.start(lambda: book.bind(spell=shop.A, existence="unique"), "the bind")

    assert book.registered_spell_id(shop.A) is not None
    assert book.registered_spell_id(program.load("shop.plugin").Plugin) is not None


def test_the_record_of_a_package_that_is_not_loaded_named_a_module_that_does_not_exist(
        program: MadeUpProgram,
) -> None:
    """`from .page import Page` in `shop/pdf/__init__.py` means `shop.pdf.page`. The record said `shop.page`."""
    program.write({
        "shop/__init__.py": "", "shop/pdf/__init__.py": "from .page import Page\n",
        "shop/pdf/page.py": "class Page: ...\n",
        "shop/main.py": "class A:\n    def go(self):\n        import shop.pdf\n",
    })
    shop = program.load("shop.main")

    world = _module_world(_dynamic_book().bind(spell=shop.A, existence="unique"))

    needs, kinds = world["module_to_direct_dependencies"], world["module_to_kind"]
    assert needs == {"shop.main": ["shop.pdf"], "shop.pdf": ["shop.pdf.page"], "shop.pdf.page": []}
    assert kinds == {"shop.main": "user_source", "shop.pdf": "user_source", "shop.pdf.page": "user_source"}


def test_a_load_that_was_refused_had_run_the_packages_of_the_saved_classes(
        program: MadeUpProgram, tmp_path: Path,
) -> None:
    """The check before a load only looks whether each module can be found. Here one is gone, so nothing gets built."""
    program.write({
        "shop/__init__.py": "", "shop/main.py": "class A: ...\n",
        "gone/__init__.py": "", "gone/main.py": "class G: ...\n",
    })

    def new_process() -> None:
        """Begin again, with the same folder for what is saved."""
        Aether().cleanup()
        Aether().activate(AetherConfiguration().with_defaults().with_melder_home(tmp_path / "home").activate())
        Aether().crystallizer.activate(CrystallizerConfiguration().with_defaults().activate())

    new_process()
    book = Spellbook("world")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    book.bind(spell=program.load("shop.main").A, existence="unique")
    book.bind(spell=program.load("gone.main").G, existence="unique")
    book.conjure(name="root")
    saved = Aether().crystallizer.create_checkpoint()
    Aether().crystallizer.flush_checkpoint(saved)

    program.forget()
    shutil.rmtree(program.folder / "gone")
    new_process()
    Aether().crystallizer.reload_profile_from_cache("default")
    with pytest.raises(RuntimeError, match="root module 'gone.main' is not importable"):
        Aether().crystallizer.load_checkpoint(saved)

    assert program.ran() == []
    Aether().cleanup()
