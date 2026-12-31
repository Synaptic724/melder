"""
A program sets the place for everything that Melder stores, on the configuration of the Aether (0.2.8354, GitHub #488).
"""
import gzip
import json
from pathlib import Path
from typing import Iterator, Optional

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.aether_configuration_builder import AetherConfigurationBuilder
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer


class Thing:
    """Something that every world here builds."""


@pytest.fixture(autouse=True)
def an_aether_of_its_own() -> Iterator[None]:
    """End what an earlier test left, and what this test leaves, by the public call alone."""
    Aether().cleanup()
    yield
    Aether().cleanup()


def _use_home(home: Optional[Path]) -> None:
    """Install and activate a configuration that names this home."""
    Aether().activate(AetherConfiguration().with_defaults().with_melder_home(home).activate())


def _world(frame_name: str = "ops") -> Conduit:
    """Bind, and conjure a root."""
    book = Spellbook(aetheric_frame=frame_name)
    book.bind(spell=Thing, existence="unique")
    return book.conjure(name="root")


def _recording_crystallizer() -> Crystallizer:
    """Switch on the Crystallizer of the live Aether."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Aether().crystallizer
    crystallizer.activate(configuration)
    return crystallizer


def test_a_program_sets_one_home_for_its_plans_and_its_saves(tmp_path: Path) -> None:
    """The Spellbooks and the Crystallizer of one Aether store under the home that the program has named."""
    _use_home(tmp_path)
    crystallizer = _recording_crystallizer()

    _world()
    saved = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(saved)

    folders = Aether().storage_folders
    assert folders.data_folder == tmp_path / "data"
    assert (tmp_path / "data" / "default" / "{0}.json.gz".format(saved)).is_file()
    plans = list((tmp_path / "cache").rglob("*.meldercache"))
    assert len(plans) == 1
    assert folders.cache_folder in plans[0].parents


def test_a_world_keeps_a_folder_of_its_own_inside_the_cache(tmp_path: Path) -> None:
    """`system_cache_root_path` names a folder inside Melder's cache folder, and no longer one inside the package."""
    _use_home(tmp_path)
    book = Spellbook(aetheric_frame="ops")
    book.configure_aether_frame(
        system_state="automatic", disposal=None, disposal_method_names=None, system_cache_root_path="team_a",
    )
    book.bind(spell=Thing, existence="unique")

    book.conjure(name="root")

    assert len(list((Aether().storage_folders.cache_folder / "team_a").glob("*.meldercache"))) == 1


def test_another_home_is_refused_while_a_world_exists(tmp_path: Path) -> None:
    """The files of a living world would lie in two places. The same home is fine, and so is a change of the loggers."""
    _use_home(tmp_path / "one")
    _world()

    with pytest.raises(RuntimeError, match="with_melder_home"):
        Aether().configure(AetherConfiguration().with_defaults().with_melder_home(tmp_path / "two"))
    with pytest.raises(RuntimeError, match="with_melder_home"):
        Aether().configure(AetherConfiguration().with_defaults())

    assert Aether().storage_folders.data_folder == tmp_path / "one" / "data"
    _use_home(tmp_path / "one")


def test_a_changed_variable_moved_the_files_of_a_living_world(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each installed configuration read `MELDER_HOME` anew. While a world exists, both folders stay where they are."""
    monkeypatch.setenv("MELDER_HOME", str(tmp_path / "one"))
    Aether().cleanup()
    _world()
    monkeypatch.setenv("MELDER_HOME", str(tmp_path / "two"))

    _use_home(None)

    assert Aether().storage_folders.data_folder == tmp_path / "one" / "data"


def test_a_home_that_changes_after_it_was_installed_counts_at_the_activation(tmp_path: Path) -> None:
    """A configuration can still be changed after `configure`. `activate` looks again."""
    configuration = AetherConfiguration().with_defaults().with_melder_home(tmp_path / "one")
    Aether().configure(configuration)
    configuration.with_melder_home(tmp_path / "two")
    configuration.activate()

    Aether().activate()

    assert Aether().storage_folders.data_folder == tmp_path / "two" / "data", "no world is there yet"


@pytest.mark.parametrize(("wrong", "kind"), [("relative/folder", ValueError), (7, TypeError)])
def test_a_home_has_to_be_an_absolute_path(wrong: object, kind: type) -> None:
    """The call that names a wrong home raises, and not a save much later."""
    with pytest.raises(kind, match="melder_home"):
        AetherConfiguration().with_melder_home(wrong)


def test_the_builder_and_the_configuration_know_the_home(tmp_path: Path) -> None:
    """Both ways to a configuration set it, and `None` takes it back."""
    built = AetherConfigurationBuilder().with_defaults().with_melder_home(str(tmp_path)).build()

    assert built.melder_home == tmp_path
    assert built.get_configuration_dictionary()["melder_home"] == tmp_path
    assert AetherConfiguration().with_melder_home(tmp_path).with_melder_home(None).melder_home is None


def test_a_checkpoint_never_holds_the_home_and_a_load_keeps_it(tmp_path: Path) -> None:
    """The path belongs to this computer. A world that is loaded elsewhere must not bring it along."""
    _use_home(tmp_path / "here")
    crystallizer = _recording_crystallizer()
    _world()
    saved = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(saved)
    path = tmp_path / "here" / "data" / "default" / "{0}.json.gz".format(saved)
    written = gzip.decompress(path.read_bytes()).decode("utf-8")
    assert "melder_home" not in written and json.dumps(str(tmp_path))[1:-1] not in written

    Aether().cleanup()
    _use_home(tmp_path / "here")
    reborn = _recording_crystallizer()
    reborn.reload_cached_checkpoint(saved)
    assert reborn.load_checkpoint(saved)["status"] == "complete"

    assert Aether().storage_folders.data_folder == tmp_path / "here" / "data"


def test_the_next_aether_forgets_the_home_of_the_last_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A home set in code belongs to one Aether. The next one begins with the variable again."""
    _use_home(tmp_path / "code")
    Aether().cleanup()
    monkeypatch.setenv("MELDER_HOME", str(tmp_path / "variable"))
    Aether().cleanup()

    assert Aether().storage_folders.data_folder == tmp_path / "variable" / "data"


def test_a_relative_variable_raises_at_the_first_world(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Aether can be built, because an import builds one. The first world says what is wrong."""
    monkeypatch.setenv("MELDER_HOME", "somewhere/relative")
    Aether().cleanup()
    Aether()

    with pytest.raises(ValueError, match="MELDER_HOME.*somewhere/relative"):
        Spellbook(aetheric_frame="ops")

    monkeypatch.delenv("MELDER_HOME")
    Aether().cleanup()
