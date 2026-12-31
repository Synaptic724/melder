"""
Integration: the record of a saved class names the package that the class comes from (GitHub #523).

Two packages can be installed under one first name, as Google's are under `google`. Since 0.2.8363, the spell_id counts
the version of the right one. The record went on naming the first one in the alphabet.
"""
import site as interpreter_site
from pathlib import Path
from typing import Dict, Iterator, List, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.installed_packages import InstalledPackages
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from tests._made_up_packages_support import MadeUpSite
from tests._threads_beside_changes_support import new_book, reset_aether

def storage_module(version: int) -> str:
    """
    Write the module of `cloudy-storage`.

    Args:
        version: A number that is part of both classes, so that an upgrade changes their code.

    Returns:
        str: Its text.
    """
    return f"class Client:\n    version = {version}\n\n\nclass Bucket:\n    version = {version}\n"


@pytest.fixture(autouse=True)
def recording_aether() -> Iterator[None]:
    """Isolate each test behind a fresh Aether whose Crystallizer records."""
    reset_aether()
    Aether().crystallizer.activate(CrystallizerConfiguration().with_defaults().activate())
    yield
    reset_aether()


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUpSite]:
    """
    `cloudy-api-core` 2.0 and `cloudy-storage` 3.5, both installed under `cloudy`.

    Python names the folder as one of its own, so that an upgrade in it makes the Crystallizer look again.
    """
    made_up = MadeUpSite(tmp_path, monkeypatch)
    real = interpreter_site.getsitepackages()
    monkeypatch.setattr(interpreter_site, "getsitepackages", lambda: [str(made_up.folder), *real])
    made_up.install("cloudy-api-core", "2.0", {"cloudy/api_core/__init__.py": "class Core:\n    pass\n"})
    made_up.install("cloudy-storage", "3.5", {"cloudy/storage/__init__.py": storage_module(1)})
    yield made_up
    made_up.end()


def dynamic_book() -> Spellbook:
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


def recorded_package(spell_id: str, module: str) -> Tuple[object, object]:
    """
    Read which package the record of a class names.

    Args:
        spell_id: The class's spell_id.
        module: The module that it comes from.

    Returns:
        Tuple[object, object]: The package's name and version.
    """
    crystal = Aether().crystallizer.get_spell_crystal(spell_id)
    assert crystal is not None
    packages: Dict[str, Dict[str, object]] = crystal.describe()["distribution_provenance"]
    return packages[module]["distribution_name"], packages[module]["distribution_version"]


def test_each_saved_class_names_its_own_package(site: MadeUpSite) -> None:
    """Both classes come from under `cloudy`, and each from another package."""
    core, client = site.load("cloudy.api_core").Core, site.load("cloudy.storage").Client
    book = dynamic_book()

    core_id, client_id = book.bind(spell=core, existence="unique"), book.bind(spell=client, existence="unique")

    assert recorded_package(core_id, "cloudy.api_core") == ("cloudy-api-core", "2.0")
    assert recorded_package(client_id, "cloudy.storage") == ("cloudy-storage", "3.5")


def test_after_an_upgrade_the_record_names_the_version_whose_code_runs(site: MadeUpSite) -> None:
    """The old code goes on running until its module is loaded again, and the record says so, like the spell_id."""
    storage = site.load("cloudy.storage")
    book = dynamic_book()
    before = book.bind(spell=storage.Client, existence="unique")

    site.install("cloudy-storage", "4.0", {"cloudy/storage/__init__.py": storage_module(2)})
    still_old = book.bind(spell=storage.Bucket, existence="unique")
    assert recorded_package(still_old, "cloudy.storage") == ("cloudy-storage", "3.5")

    book.conjure(name="old").cleanup()
    loaded_again = new_book("saved").bind(spell=site.reload("cloudy.storage").Client, existence="unique")

    assert recorded_package(loaded_again, "cloudy.storage") == ("cloudy-storage", "4.0")
    assert loaded_again != before


def test_a_save_asks_the_lookup_of_the_aether_and_makes_none_of_its_own(
        site: MadeUpSite, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One of its own would read the packages again for every saved class, and wouldn't know which load is running."""
    made: List[InstalledPackages] = []
    make = InstalledPackages.__init__

    def noted(packages: InstalledPackages) -> None:
        """Write down that somebody makes a lookup, and make it."""
        made.append(packages)
        make(packages)

    core, client = site.load("cloudy.api_core").Core, site.load("cloudy.storage").Client
    book = dynamic_book()
    monkeypatch.setattr(InstalledPackages, "__init__", noted)

    ids = [book.bind(spell=core, existence="unique"), book.bind(spell=client, existence="unique")]

    assert made == []
    assert recorded_package(ids[1], "cloudy.storage") == ("cloudy-storage", "3.5")


def test_a_class_that_moves_to_another_root_keeps_its_package_in_the_record(site: MadeUpSite) -> None:
    """A transfer writes the record anew."""
    book = dynamic_book()
    client_id = book.bind(spell=site.load("cloudy.storage").Client, existence="unique", permissions="create")
    owner: Conduit = book.conjure(name="owner")
    receiver: Conduit = new_book("saved").conjure(name="receiver")

    owner.transfer_spell_ownership(spell=client_id, target_conduit=receiver)

    assert recorded_package(client_id, "cloudy.storage") == ("cloudy-storage", "3.5")
