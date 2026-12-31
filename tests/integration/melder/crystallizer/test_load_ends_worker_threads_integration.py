"""
Integration: a load ends the loader's worker threads and the rebuilt Books' when its span is over (GitHub #622).
"""

import threading
from typing import Iterator, Set

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.asset_management import crystallizer_cache
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration


class Kept:
    """An importable class that the load binds again."""

    def __init__(self) -> None:
        """Mark the instance alive."""
        self.alive: bool = True


def _fresh_world() -> None:
    """
    Reset the process singletons, as a restart would.

    Returns:
        None.
    """
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def isolated_world(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """
    Fresh singletons and a checkpoint folder of the test's own.

    Args:
        tmp_path: Pytest's scratch folder.
        monkeypatch: Pytest's patcher.

    Yields:
        None.
    """
    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root),
    )
    _fresh_world()
    yield
    _fresh_world()


def _activate() -> Crystallizer:
    """
    Activate the crystallizer with its defaults.

    Returns:
        Crystallizer: The live, activated crystallizer.
    """
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _alive() -> Set[threading.Thread]:
    """
    Return every scheduler worker thread alive in this process.

    Returns:
        Set[threading.Thread]: The live worker threads.
    """
    return {thread for thread in threading.enumerate() if thread.name.startswith("MelderPhaseWorker-")}


def test_a_checkpoint_load_leaves_no_worker_threads_and_a_second_load_works() -> None:
    """
    After a load, neither the loader nor the rebuilt Book holds a worker thread; a later load starts its own
    pool again and ends it too.

    Returns:
        None.
    """
    crystallizer = _activate()
    configuration = SpellbookConfiguration()
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.finalize()
    book = Spellbook(configuration=configuration)
    book.bind(spell=Kept, existence=Existence.unique, permissions="create")
    book.conjure(dynamic=True, name="root")
    checkpoint_id = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(checkpoint_id)

    for _ in range(2):
        _fresh_world()
        rebooted = _activate()
        before = _alive()
        rebooted.reload_cached_checkpoint(checkpoint_id)

        report = rebooted.load_checkpoint(checkpoint_id)

        assert report["status"] == "complete"
        assert _alive() - before == set()
        assert Aether().get_conduit_by_name("root").meld(Kept).alive
