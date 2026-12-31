"""
Integration: a saved class names the installed packages that its modules import (GitHub #530).

Since 2026-07-19, the Crystallizer doesn't read into installed packages, to save time. Their names and versions were to
stay in the record of a class. But only a class that comes from a package itself had them.
"""
import site as interpreter_site
from pathlib import Path
from typing import Dict, Iterator, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_analysis.crystal_analyzer import CrystalAnalyzer
from melder.crystallizer.crystal_analysis.module_answer_cache import ModuleAnswerCache
from tests._made_up_packages_support import MadeUpSite
from tests._made_up_programs_support import MadeUpProgram
from tests._threads_beside_changes_support import new_book, reset_aether


def imports() -> Dict[str, Dict[str, str]]:
    """
    Name the ways in which a class needs `cloudy.storage`, which comes from `cloudy-storage`.

    Returns:
        Dict[str, Dict[str, str]]: For each way, the files of the program. The class that gets bound is `shop.main.A`.
    """
    return {
        "at the top": {"shop/main.py": "from cloudy.storage import Client\nclass A: ...\n"},
        "in a method": {"shop/main.py": "class A:\n    def go(self):\n        import cloudy.storage\n"},
        "under TYPE_CHECKING": {
            "shop/main.py": "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n"
                            "    from cloudy.storage import Client\nclass A: ...\n",
        },
        "in another module that the class needs": {
            "shop/near.py": "import cloudy.storage\n", "shop/main.py": "import shop.near\nclass A: ...\n",
        },
    }


@pytest.fixture
def program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUpProgram]:
    """A program of the user's own."""
    made_up = MadeUpProgram(tmp_path, monkeypatch)
    yield made_up
    made_up.forget()


@pytest.fixture
def site(program: MadeUpProgram, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUpSite]:
    """
    Two packages that share the first name `cloudy`, and an Aether whose Crystallizer records with its default settings.

    The Aether comes last, because the Crystallizer looks where the user's modules and the packages are when it's
    switched on.
    """
    made_up = MadeUpSite(tmp_path, monkeypatch)
    real = interpreter_site.getsitepackages()
    monkeypatch.setattr(interpreter_site, "getsitepackages", lambda: [str(made_up.folder), *real])
    made_up.install("cloudy-api-core", "2.0", {"cloudy/api_core/__init__.py": "class Core: ...\n"})
    made_up.install("cloudy-storage", "3.5", {"cloudy/storage/__init__.py": "class Client: ...\n"})
    _forget_modules()
    reset_aether()
    Aether().crystallizer.activate(CrystallizerConfiguration().with_defaults().activate())
    yield made_up
    made_up.end()
    program.forget()
    _forget_modules()
    reset_aether()


def _forget_modules() -> None:
    """Drop what the Crystallizer remembers about modules between two saves."""
    ModuleAnswerCache._clear_for_tests()
    CrystalAnalyzer._clear_memoized_module_facts_for_tests()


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


def _packages(spell_id: str) -> Dict[str, Tuple[object, object]]:
    """
    Read which packages the record of a class names.

    Args:
        spell_id: The class's spell_id.

    Returns:
        Dict[str, Tuple[object, object]]: For each module, the name and the version of its package.
    """
    crystal = Aether().crystallizer.get_spell_crystal(spell_id)
    assert crystal is not None
    named: Dict[str, Dict[str, object]] = crystal.describe()["distribution_provenance"]
    return {module: (told["distribution_name"], told["distribution_version"]) for module, told in named.items()}


@pytest.mark.parametrize("way", imports())
def test_a_saved_class_did_not_name_the_packages_that_it_uses(
        program: MadeUpProgram, site: MadeUpSite, way: str,
) -> None:
    """However it imports them. Python's own modules come from no package, so they aren't named."""
    program.write({"shop/__init__.py": "", **imports()[way]})
    shop = program.load("shop.main")

    spell_id = _dynamic_book().bind(spell=shop.A, existence="unique")

    assert _packages(spell_id) == {"cloudy.storage": ("cloudy-storage", "3.5")}


def test_every_package_is_named_and_a_loose_module_is_not(program: MadeUpProgram, site: MadeUpSite) -> None:
    """Somebody has copied `loose.py` into the folder of the packages. No package has it, so nothing is made up."""
    site.add_loose("loose")
    program.write({
        "shop/__init__.py": "",
        "shop/main.py": "import json\nimport loose\nimport cloudy.api_core\nimport cloudy.storage\nclass A: ...\n",
    })

    spell_id = _dynamic_book().bind(spell=program.load("shop.main").A, existence="unique")

    assert _packages(spell_id) == {
        "cloudy.api_core": ("cloudy-api-core", "2.0"), "cloudy.storage": ("cloudy-storage", "3.5"),
    }


def test_the_next_class_of_the_same_module_names_the_same_packages(program: MadeUpProgram, site: MadeUpSite) -> None:
    """What was found out about its module is used again."""
    program.write({
        "shop/__init__.py": "", "shop/main.py": "import cloudy.storage\nclass A: ...\nclass B:\n    number = 2\n",
    })
    shop, book = program.load("shop.main"), _dynamic_book()

    ids = [book.bind(spell=kind, existence="unique") for kind in (shop.A, shop.B)]

    assert _packages(ids[0]) == _packages(ids[1]) == {"cloudy.storage": ("cloudy-storage", "3.5")}


def test_after_an_upgrade_the_record_names_the_version_that_the_program_has_loaded(
        program: MadeUpProgram, site: MadeUpSite,
) -> None:
    """The old code goes on running until its module is loaded again."""
    program.write({
        "shop/__init__.py": "",
        "shop/main.py": "import cloudy.storage\nclass A: ...\nclass B:\n    number = 2\nclass C:\n    number = 3\n",
    })
    shop, book = program.load("shop.main"), _dynamic_book()
    before = book.bind(spell=shop.A, existence="unique")

    site.install("cloudy-storage", "4.0", {"cloudy/storage/__init__.py": "class Client:\n    version = 4\n"})
    still_old = book.bind(spell=shop.B, existence="unique")
    site.reload("cloudy.storage")
    loaded_again = book.bind(spell=shop.C, existence="unique")

    versions = [_packages(spell_id)["cloudy.storage"][1] for spell_id in (before, still_old, loaded_again)]
    assert versions == ["3.5", "3.5", "4.0"]


def test_a_broken_package_stopped_the_bind_of_a_class_from_another_one(site: MadeUpSite) -> None:
    """The class is bound and saved with its own package, and a class of the broken one is bound, too (GitHub #538)."""
    site.install("broken", "1.0", {"broken/__init__.py": "class Thing: ...\n"})
    (site.folder / "broken-1.0.dist-info" / "RECORD").write_bytes(b"broken/caf\xe9.py,,\n")
    book = _dynamic_book()

    client_id = book.bind(spell=site.load("cloudy.storage").Client, existence="unique")
    thing_id = book.bind(spell=site.load("broken").Thing, existence="unique")

    assert _packages(client_id) == {"cloudy.storage": ("cloudy-storage", "3.5")}
    assert _packages(thing_id) == {}
