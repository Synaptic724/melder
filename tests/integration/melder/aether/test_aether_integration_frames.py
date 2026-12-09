from __future__ import annotations

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests.mocks.spellbook.core_classes import BasicConfig
from tests.mocks.spellbook.core_classes import BasicService


from tests._frame_posture_test_support import (
    apply_automatic_defaults_for_spellbook_configuration,
    apply_dynamic_defaults_for_spellbook_configuration,
    set_shared_framewide_spellbook_configuration_for_spellbook_configuration,
)
@pytest.fixture(autouse=True)
def reset_aether_singleton_for_integration() -> None:
    """
    Purpose:
        Ensure integration tests start with a clean Aether singleton.
    Contract:
        - Resets the Aether singleton before the test runs.
        - Rebinds Spellbook._aether and Conduit._aether to the new instance.
        - Resets the singleton again after the test for isolation.
    Returns:
        None.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _make_configuration(
    *,
    aether_frame: str = "default",
    dynamic: bool = False,
    workers: int = 1,
) -> SpellbookConfiguration:
    """
    Purpose:
        Create a configuration for Aether integration tests.
    Contract:
        - system_state is set to automatic or dynamic.
        - phase_scheduler_workers_per_spellbook is set.
    Args:
        dynamic: Whether to use dynamic defaults.
        workers: Scheduler workers per spellbook.
    Returns:
        SpellbookConfiguration: Configured instance.
    """
    configuration = SpellbookConfiguration(aether_frame=aether_frame)
    if dynamic:
        apply_dynamic_defaults_for_spellbook_configuration(configuration)
    else:
        apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", workers)
    return configuration


def test_aether_frame_isolation_for_conduit_and_spell_lookup() -> None:
    """
    Purpose:
        Validate frame isolation for conduit and spell lookups.
    Contract:
        - Default-frame lookups do not see other frames.
        - Explicit frame lookup resolves the target frame.
    Returns:
        None.
    Raises:
        AssertionError: If frame isolation or lookup routing fails.
    """
    book_a = Spellbook(
        aetheric_frame="frame-a",
        configuration=_make_configuration(aether_frame="frame-a"),
    )
    book_b = Spellbook(
        aetheric_frame="frame-b",
        configuration=_make_configuration(aether_frame="frame-b"),
    )
    spell_id_a = book_a.bind(
        spell=BasicService,
        existence=Existence.unique,
        permissions="create",
    )
    spell_id_b = book_b.bind(
        spell=BasicConfig,
        existence=Existence.unique,
        permissions="create",
    )

    conduit_a = book_a.conjure(name="root-a")
    conduit_b = book_b.conjure(name="root-b")
    try:
        with pytest.raises(ValueError, match="Spell version"):
            conduit_a.get_conduit_by_spell_id(spell_id_b)

        assert conduit_a.get_conduit_by_spell_id(
            spell_id_a,
            aetheric_frame_name="frame-a",
        ) is conduit_a
        assert conduit_b.get_conduit_by_spell_id(
            spell_id_b,
            aetheric_frame_name="frame-b",
        ) is conduit_b

        assert conduit_a.get_conduit_by_spell_id(
            spell_id_b,
            aetheric_frame_name="frame-b",
        ) is conduit_b

        with pytest.raises(ValueError, match="not found"):
            Aether().get_conduit_cloud("frame-a").get_conduit_by_name("root-b")

        assert Aether().get_root_conduit_by_name("root-b", "frame-b") is conduit_b
    finally:
        conduit_b.permanent_cleanup()
        conduit_a.permanent_cleanup()


def test_aether_conduit_cloud_isolated_by_frame() -> None:
    """
    Purpose:
        Validate ConduitCloud registries are isolated per frame.
    Contract:
        - Each frame's cloud resolves only its own conduits.
        - Cross-frame lookup raises ValueError.
    Returns:
        None.
    Raises:
        AssertionError: If conduit clouds are not frame-isolated.
    """
    book_a = Spellbook(
        aetheric_frame="frame-a",
        configuration=_make_configuration(aether_frame="frame-a", dynamic=True),
    )
    book_b = Spellbook(
        aetheric_frame="frame-b",
        configuration=_make_configuration(aether_frame="frame-b", dynamic=True),
    )
    # One class per frame: the subject here is CONDUIT CLOUD isolation, and the
    # bound spell is only scaffolding to give each frame a conduit. A spell_id is
    # the class's code (S1 of EPIC-2026-10-18-spell_identity_is_the_code), so one
    # class bound in both frames is one spell_id and process-wide uniqueness would
    # refuse the second conjure before the clouds are ever compared.
    book_a.bind(
        spell=BasicService,
        existence=Existence.unique,
        permissions="create",
        binding_name="frame-a",
    )
    book_b.bind(
        spell=BasicConfig,
        existence=Existence.unique,
        permissions="create",
        binding_name="frame-b",
    )

    conduit_a = book_a.conjure(dynamic=True, name="root-a")
    conduit_b = book_b.conjure(dynamic=True, name="root-b")
    try:
        cloud_a = Aether().get_conduit_cloud("frame-a")
        cloud_b = Aether().get_conduit_cloud("frame-b")

        assert cloud_a.get_conduit("root-a") is conduit_a
        assert cloud_b.get_conduit("root-b") is conduit_b
        with pytest.raises(ValueError, match="not found"):
            cloud_a.get_conduit("root-b")
        with pytest.raises(ValueError, match="not found"):
            cloud_b.get_conduit("root-a")
    finally:
        conduit_b.permanent_cleanup()
        conduit_a.permanent_cleanup()


def test_aetheric_frame_spell_id_registry_tracks_bound_spells() -> None:
    """
    Purpose:
        Validate the frame's spell-id registry and index registry track bound spell versions.
    Contract:
        - The spell-id registry names the binding Book the owner of each bound id from its bind, before conjure
          (0.2.8327, GitHub #361; the frame's `has_spell` and `spells_in_index`, which saw them only after conjure,
          are retired).
        - find_index_for_spell resolves the SpellIndex lineage once the Book is conjured.
    Returns:
        None.
    Raises:
        AssertionError: If the registries do not reflect bound spells.
    """
    aether = Aether()
    frame_name = "frame-versions"
    frame = aether._ensure_frame(frame_name)

    spellbook = Spellbook(
        aetheric_frame=frame_name,
        configuration=_make_configuration(aether_frame=frame_name),
    )
    service_id = spellbook.bind(
        spell=BasicService,
        existence=Existence.unique,
        permissions="create",
    )
    config_id = spellbook.bind(
        spell=BasicConfig,
        existence=Existence.unique,
        permissions="create",
    )
    registry = frame.spell_id_registry
    assert registry.owner_of(service_id) is spellbook
    assert registry.owner_of(config_id) is spellbook
    conduit = spellbook.conjure(name="root")
    try:
        assert registry.owner_of(service_id) is spellbook
        spell_index = frame.find_index_for_spell(service_id)
        assert spell_index is not None
        assert spell_index.selected_spell_id == service_id
    finally:
        conduit.permanent_cleanup()


def test_bottom_up_frame_cleanup_cleans_conduits_and_removes_frame() -> None:
    """
    Purpose:
        Validate bottom-up frame cleanup cleans conduits and removes the frame.
    Contract:
        - `frame.cleanup()` cleans the frame and its conduits.
        - Aether no longer resolves the cleaned frame.
    Returns:
        None.
    Raises:
        AssertionError: If frame cleanup does not clear frame state.
    """
    aether = Aether()
    frame_name = "frame-clean"
    frame = aether._ensure_frame(frame_name)
    spellbook = Spellbook(
        aetheric_frame=frame_name,
        configuration=_make_configuration(aether_frame=frame_name),
    )
    spell_id = spellbook.bind(
        spell=BasicService,
        existence=Existence.unique,
        permissions="create",
    )
    conduit = spellbook.conjure(name="root")
    conduit_id = conduit.id

    frame.cleanup()

    assert frame.cleaned is True
    assert conduit.cleaned is True
    with pytest.raises(ValueError, match="does not exist"):
        aether._get_root_conduit_by_id(conduit_id, frame_name)
    with pytest.raises(RuntimeError, match="already been cleaned"):
        conduit.meld(spell_id=spell_id)


def test_aether_configuration_bound_on_conjure_and_shared_by_frame() -> None:
    """
    Purpose:
        Validate configuration binding into Aether and per-frame reuse.
    Contract:
        - Aether has no configuration before the first conjure.
        - Conjure binds the configuration for the frame.
        - Subsequent spellbooks in the same frame reuse the bound configuration.
    Returns:
        None.
    Raises:
        AssertionError: If configuration binding or reuse is incorrect.
    """
    aether = Aether()
    frame_name = "frame-config"
    configuration = _make_configuration(aether_frame=frame_name)
    set_shared_framewide_spellbook_configuration_for_spellbook_configuration(configuration, True)
    book_a = Spellbook(
        aetheric_frame=frame_name,
        configuration=configuration,
    )
    assert aether._get_configuration(frame_name) is None

    book_a.bind(
        spell=BasicService,
        existence=Existence.unique,
        permissions="create",
    )
    conduit = book_a.conjure(name="root")
    try:
        assert aether._get_configuration(frame_name) is book_a.get_configuration()

        book_b = Spellbook(aetheric_frame=frame_name)
        try:
            assert book_b.get_configuration() is book_a.get_configuration()
            assert book_b.is_configuration_locked() is True
        finally:
            book_b.cleanup()
    finally:
        conduit.permanent_cleanup()
        book_a.cleanup()


def test_aether_managers_are_scoped_by_frame() -> None:
    """
    Purpose:
        Validate DevOps, mutation, and state managers are frame-scoped.
    Contract:
        - Manager accessors return the owning frame's instances.
        - Different frames receive distinct manager instances.
    Returns:
        None.
    Raises:
        AssertionError: If manager scoping or accessors are incorrect.
    """
    aether = Aether()
    frame_a = aether._ensure_frame("frame-managers-a")
    frame_b = aether._ensure_frame("frame-managers-b")

    devops_a = aether._get_devops_manager("frame-managers-a")
    devops_b = aether._get_devops_manager("frame-managers-b")
    assert devops_a is frame_a.dev_ops_manager
    assert devops_b is frame_b.dev_ops_manager
    assert devops_a is not devops_b

    states_a = aether._get_spell_system_states("frame-managers-a")
    assert states_a is frame_a.spell_system_states

    incident_a = aether._get_incident_manager("frame-managers-a")
    assert incident_a is devops_a.incident_manager

    change_control_a = aether._get_change_control_manager("frame-managers-a")
    assert change_control_a is devops_a.change_control_manager

    mutation_a = aether._get_mutation_research()
    assert mutation_a is aether.mutation_research


def test_aether_spell_ids_drop_after_conduit_cleanup() -> None:
    """
    Purpose:
        Validate the Aether's spell-id check reflects the root's teardown.
    Contract:
        - Bound spell ids are registered from their bind (`_check_for_spell`), conjured or not.
        - The root's teardown cleans its Book, which releases every id it owned.
    Returns:
        None.
    Raises:
        AssertionError: If the spell-id check is stale after cleanup.
    """
    aether = Aether()
    frame_name = "frame-spell-versions"
    spellbook = Spellbook(
        aetheric_frame=frame_name,
        configuration=_make_configuration(aether_frame=frame_name),
    )
    service_id = spellbook.bind(
        spell=BasicService,
        existence=Existence.unique,
        permissions="create",
    )
    config_id = spellbook.bind(
        spell=BasicConfig,
        existence=Existence.unique,
        permissions="create",
    )
    assert aether._check_for_spell(service_id, frame_name) is True
    conduit = spellbook.conjure(name="root")
    assert aether._check_for_spell(service_id, frame_name) is True
    assert aether._check_for_spell(config_id, frame_name) is True

    conduit.permanent_cleanup()

    assert frame_name in aether._aetheric_frames
    assert aether._check_for_spell(service_id, frame_name) is False
    assert aether._check_for_spell(config_id, frame_name) is False

    aether._ensure_frame(frame_name).cleanup()

    assert frame_name not in aether._aetheric_frames
    with pytest.raises(ValueError, match="does not exist"):
        aether._check_for_spell(service_id, frame_name)
