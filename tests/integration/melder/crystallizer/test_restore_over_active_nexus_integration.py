"""
Integration tests: restoring a recorded Nexus into a world that has a Nexus of its own.

From 0.2.8210 to 0.2.8358, a load switched an active Nexus off and replaced its policy with the recorded one. The host
didn't hear of it, and the load said "complete". Now such a load is refused, and the host's policy stays (owner
decision, 2026-12-29, GitHub #499). A Nexus that is off isn't in the way: the load replaces its policy, and replays a
recorded "disabled".

Runs only on 3.14t (melder package root import chain).
"""
from pathlib import Path
from typing import Iterator

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import (
    CrystallizerConfiguration,
)
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.configuration.nexus_configuration import NexusConfiguration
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
    """Isolate each test behind fresh Aether/Nexus/Crystallizer singletons."""
    _reset_world()
    yield
    _reset_world()


@pytest.fixture()
def cache_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Route the crystallizer cache into a per-test directory."""
    from melder.crystallizer.asset_management import crystallizer_cache

    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache,
        "resolve_cache_root_path",
        staticmethod(lambda: root),
    )
    return root


def _activate_crystallizer() -> Crystallizer:
    """Activate the Aether-hosted crystallizer with default knobs."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _nexus_policy(max_active_rift_count: int) -> NexusConfiguration:
    """Return a mutable default Nexus policy with a distinguishing Rift cap."""
    return NexusConfiguration().with_defaults().with_max_active_rift_count(max_active_rift_count)


def _record_a_nexus_world(deactivate_before_seal: bool) -> str:
    """Record a world whose Nexus ran with a Rift cap of 5; return the flushed checkpoint id."""
    crystallizer = _activate_crystallizer()
    Nexus().activate(_nexus_policy(5))
    if deactivate_before_seal:
        Nexus().deactivate()
    checkpoint_id = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(checkpoint_id)
    return checkpoint_id


def _reboot_with_a_host_nexus() -> Crystallizer:
    """Simulate a new process whose host brought its own Nexus live (Rift cap 2) before the load."""
    _reset_world()
    rebooted = _activate_crystallizer()
    Nexus().activate(_nexus_policy(2))
    assert Nexus().activated is True
    return rebooted


@pytest.mark.parametrize("deactivate_before_seal", [False, True])
def test_restore_is_refused_while_the_host_nexus_is_active(cache_root: Path, deactivate_before_seal: bool) -> None:
    """
    Purpose:
        A checkpoint that brings a Nexus, whether it was saved switched on or off, isn't loaded over an active one.
    Contract:
        The load raises and says to switch Nexus off; the host's policy object stays installed and in force.
    """
    checkpoint_id = _record_a_nexus_world(deactivate_before_seal)
    rebooted = _reboot_with_a_host_nexus()
    host_policy = Nexus().configuration
    rebooted.reload_cached_checkpoint(checkpoint_id)

    with pytest.raises(RuntimeError, match=r"Nexus is active\. Switch it off with Nexus\(\)\.deactivate\(\)"):
        rebooted.load_checkpoint(checkpoint_id)

    assert Nexus().activated is True
    assert Nexus().configuration is host_policy


@pytest.mark.parametrize("deactivate_before_seal", [False, True])
def test_restore_replaces_the_policy_of_a_host_nexus_that_is_off(
        cache_root: Path, deactivate_before_seal: bool,
) -> None:
    """
    Purpose:
        Once the host has switched its Nexus off, as the refusal says, the recorded one takes its place.
    Contract:
        The report completes with one nexus build; the Nexus holds the recorded Rift cap, and ends active or
        inactive, as it was saved.
    """
    checkpoint_id = _record_a_nexus_world(deactivate_before_seal)
    rebooted = _reboot_with_a_host_nexus()
    rebooted.reload_cached_checkpoint(checkpoint_id)
    Nexus().deactivate()

    report = rebooted.load_checkpoint(checkpoint_id)

    assert report["status"] == "complete"
    assert report["built_counts"]["nexus"] == 1
    assert Nexus().activated is not deactivate_before_seal
    assert Nexus().configuration.get_property("max_active_rift_count") == 5
