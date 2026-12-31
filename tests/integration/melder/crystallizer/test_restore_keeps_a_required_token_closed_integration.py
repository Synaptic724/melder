"""
Integration: a loaded world that requires a token it never had keeps refusing.

A saved world keeps the requirement and no value, because none was set. After a load, creation must stay closed, as it
is promised for a requirement without a value, and not open up.

Runs only on 3.14t (melder package root import chain).
"""
from collections.abc import Iterator
from pathlib import Path

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus


def _reset_world() -> None:
    """Reset every world singleton and rebind the static Aether references."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def reset_world_singletons() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    _reset_world()
    yield
    _reset_world()


@pytest.fixture(autouse=True)
def cache_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Route the crystallizer cache into a per-test directory."""
    from melder.crystallizer.asset_management import crystallizer_cache

    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root),
    )
    return root


def _activate_crystallizer() -> Crystallizer:
    """Activate the Aether-hosted crystallizer with default knobs."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def test_a_loaded_world_keeps_a_token_requirement_without_a_value_closed() -> None:
    """Creation is refused before the world is saved, and still refused after it's loaded."""
    recorder = _activate_crystallizer()
    book = Spellbook()
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    book.conjure(dynamic=True, name="gate-root")
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_creation_token_required(True)
    nexus.activate(configuration)
    checkpoint = recorder.create_checkpoint()
    recorder.flush_checkpoint(checkpoint)

    _reset_world()
    loader = _activate_crystallizer()
    loader.reload_cached_checkpoint(checkpoint)
    report = loader.load_checkpoint(checkpoint)

    assert report["status"] == "complete"
    with pytest.raises(ValueError, match="requires a token, but none is set"):
        Nexus().create_rift()
