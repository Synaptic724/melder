"""
A flushed checkpoint outlives the Aether that recorded it, and loads into the next one (0.2.8352, GitHub #496).

Lesson 27 teaches this: end the runtime on purpose, and unfold the saved record into a new one. Until 0.2.8351, the
load raised as soon as it built its first Spellbook, because the class `Spellbook` still held the ended Aether.
Only public calls appear here, as in the lesson.
"""
from pathlib import Path
from typing import Iterator

import pytest

from melder.aether.aether import Aether
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.asset_management.crystallizer_cache import CrystallizerCache
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer


class Vault:
    """The recorded class. A load can import it, because it stands in a module and not in a script."""


class Ledger:
    """Another class, for something new to record."""


class Archive:
    """A third one."""


@pytest.fixture(autouse=True)
def an_aether_of_its_own() -> Iterator[None]:
    """End what an earlier test left, and what this test leaves, by the public call alone."""
    Aether().cleanup()
    yield
    Aether().cleanup()


@pytest.fixture()
def cache_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Send the saved checkpoints to a folder of this test."""
    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root))
    return root


def _recording_crystallizer(limit: int = 100) -> Crystallizer:
    """
    Switch on the Crystallizer of the live Aether.

    Args:
        limit: How many checkpoints it keeps, in memory and on the disk.

    Returns:
        Crystallizer: It records from now on.
    """
    configuration = CrystallizerConfiguration().with_defaults().with_max_persistence_crystals(limit)
    configuration.activate()
    crystallizer = Aether().crystallizer
    crystallizer.activate(configuration)
    return crystallizer


def test_a_flushed_checkpoint_could_not_be_loaded_after_aether_cleanup(cache_root: Path) -> None:
    """The load builds the recorded world in the new Aether: its frame, its root and its spell."""
    crystallizer = _recording_crystallizer()
    book = Spellbook(aetheric_frame="ops")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    book.bind(spell=Vault, existence="unique")
    book.conjure(name="root")
    checkpoint_id = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(checkpoint_id)
    assert any(cache_root.rglob("*")), "the checkpoint has to lie on the disk before the world ends"

    Aether().cleanup()
    reborn = _recording_crystallizer()
    reborn.reload_cached_checkpoint(checkpoint_id)
    report = reborn.load_checkpoint(checkpoint_id)

    assert report["status"] == "complete"
    root = Aether().get_conduit_by_name("root", "ops")
    assert isinstance(root.meld(Vault), Vault)


def test_flush_reported_a_checkpoint_that_retention_had_deleted(cache_root: Path) -> None:
    """
    The next Aether saves its first checkpoint into a full folder, and it's really there (0.2.8353, GitHub #508).

    Each Aether counts its checkpoints from 1, as each process does. Retention deleted the lowest numbers first. So the
    new checkpoint went at once, and `flush_checkpoint` returned its id all the same.
    """
    crystallizer = _recording_crystallizer(limit=2)
    book = Spellbook(aetheric_frame="ops")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    for recorded in (Vault, Ledger, Archive):
        book.bind(spell=recorded, existence="unique")
        crystallizer.flush_checkpoint(crystallizer.create_checkpoint())
    assert len(crystallizer.list_cached_checkpoint_ids()) == 2, "the folder has to be full, or this shows nothing"

    Aether().cleanup()
    reborn = _recording_crystallizer(limit=2)
    Spellbook(aetheric_frame="next").bind(spell=Vault, existence="unique")
    newest = reborn.create_checkpoint()

    assert newest in reborn.flush_checkpoint(newest)
    assert newest in reborn.list_cached_checkpoint_ids()
