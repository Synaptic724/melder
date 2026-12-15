import contextlib

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.nexus.nexus import Nexus
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.bind_window import BindWindow
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.synchronization.creation_gate_controller import CreationGateController
from melder.utilities.helpers.general_helpers import SpellInputUtils
from tests.mocks.spellbook.core_classes import BasicConfig
from tests.mocks.spellbook.core_classes import BasicService
from tests.mocks.spellbook.protocols import IService
from tests.mocks.spellbook import scan_bind_module_core


from tests._frame_posture_test_support import (
    apply_automatic_defaults_for_spellbook_configuration,
    set_frame_rift_enabled_for_spellbook_configuration,
)
@pytest.fixture(autouse=True)
def reset_aether_singleton_for_component_spellbook() -> None:
    """
    Purpose:
        Ensure component Spellbook tests start with a clean Aether singleton.
    Contract:
        - Resets the Aether singleton before the test runs.
        - Rebinds Spellbook._aether and Conduit._aether to the new instance.
        - Resets the singleton again after the test for isolation.
    Returns:
        None.
    """
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _make_spellbook() -> Spellbook:
    """
    Purpose:
        Provide a Spellbook configured for component tests.
    Contract:
        - phase_scheduler_workers_per_spellbook is set to 1.
    Returns:
        Spellbook: A configured Spellbook instance.
    """
    spellbook = Spellbook()
    config = spellbook.get_configuration()
    config.set_property("phase_scheduler_workers_per_spellbook", 1)
    spellbook._conduit = _ConduitStub(conduit_id="borrower", name="borrower")
    return spellbook


def _get_spell_by_version_id(spellbook: Spellbook, spell_id: str) -> object | None:
    """
    Purpose:
        Resolve a local Spell instance by its versioned spell id.
    Contract:
        - Returns the first local spell whose SpellIndex.selected_spell_id matches `spell_id`.
        - Returns None if no matching spell is found.
    Args:
        spellbook: Spellbook holding locally bound spells.
        spell_id: Versioned spell id to locate.
    Returns:
        Spell | None: The resolved spell or None if missing.
    """
    for spell_index, spell in spellbook.spells.items():
        if spell_index.selected_spell_id == spell_id:
            return spell
    return None


class _SpellSystemStatesStub:
    """
    Purpose:
        Capture lineage registrations for Spellbook bind operations.
    Contract:
        - register_index records SpellIndex and Spell instances in order.
        - unregister_index records SpellIndex removals during cleanup.
    """
    def __init__(self) -> None:
        """
        Purpose:
            Initialize an empty registry of lineage registrations.
        Contract:
            - registered_lineages starts empty.
            - unregistered_lineages starts empty.
        Returns:
            None.
        """
        self.registered_lineages: list[tuple[object, object]] = []
        self.unregistered_lineages: list[object] = []
        self.collection_dirty_calls: list[tuple[str, set[str]]] = []
        self.dependencies_by_spell: dict[object, list[str]] = {}
        self.topology_by_spell: dict[object, object] = {}

    def register_index(
            self,
            spell_index: object,
            owner_spellbook_id: object = None,
            *,
            resolvable: object = None,
            binding_key: object = None,
            late_bind_thread_id: object = None,
    ) -> None:
        """
        Purpose:
            Record a lineage registration from Spellbook.bind.
        Contract:
            - Appends (spell_index, active_spell) to registered_lineages.
        Args:
            spell_index: SpellIndex registered for the lineage.
            owner_spellbook_id: Owning Spellbook id (ignored here).
            resolvable: The registered version's capability, as bind passes it (ignored here).
            binding_key: The registered version's binding key, as bind passes it (ignored here).
            late_bind_thread_id: The binding thread's id for a bind after conjure (#330), as bind passes it
                (ignored here).
        Returns:
            None.
        """
        self.registered_lineages.append((spell_index, spell_index.selected_spell_id))

    def clear_late_bind_marks(self, spell_ids: object) -> None:
        """
        Purpose:
            Accept the end of a bind window (#330): this stub records no late-bind marks, so there is nothing to clear.
        Args:
            spell_ids: The spell ids the window marked (ignored here).
        Returns:
            None.
        """

    def unregister_index(self, spell_index: object) -> None:
        """
        Purpose:
            Record a lineage unregistration from Spellbook.cleanup.
        Contract:
            - Appends spell_index to unregistered_lineages.
        Args:
            spell_index: SpellIndex removed from system-state tracking.
        Returns:
            None.
        """
        self.unregistered_lineages.append(spell_index)

    def mark_collection_dependents_dirty(
            self,
            *,
            spellbook_id: str,
            frame_keys: set[str],
    ) -> None:
        """
        Purpose:
            Record collection-dependent invalidation after a conjured bind window.
        Contract:
            - Appends the spellbook id and affected frame keys in call order.
        Args:
            spellbook_id: Spellbook whose collection membership changed.
            frame_keys: Normalized frame keys dirtied by the bind transaction.
        Returns:
            None.
        """
        self.collection_dirty_calls.append((spellbook_id, set(frame_keys)))

    def update_dependencies(self, spell_index: object, dependency_spell_ids: list[str]) -> None:
        """
        Purpose:
            Record dependency spell ids produced during structural compilation.
        Contract:
            - Stores a copy of dependency ids keyed by spell_index.
        Args:
            spell_index: SpellIndex whose direct dependencies were resolved.
            dependency_spell_ids: Concrete dependency spell ids for the lineage.
        Returns:
            None.
        """
        self.dependencies_by_spell[spell_index] = list(dependency_spell_ids)

    def register_local_topology(self, spell_index: object, topology: object) -> None:
        """
        Purpose:
            Record local constructor topology produced during structural phases.
        Contract:
            - Stores the topology keyed by spell_index.
        Args:
            spell_index: SpellIndex whose topology was compiled.
            topology: Local topology object produced by Phase 3.
        Returns:
            None.
        """
        self.topology_by_spell[spell_index] = topology


class _ConduitStub:
    """
    Purpose:
        Provide a minimal conduit stub for Spellbook bind ownership flows.
    Contract:
        - Tracks registration calls for existing creations.
    """
    def __init__(self, conduit_id: str = "cid", name: str = "cname") -> None:
        """
        Purpose:
            Initialize the conduit stub.
        Contract:
            - Stores identifiers and initializes registration tracking.
        Args:
            conduit_id: Conduit identifier to expose.
            name: Conduit name to expose.
        Returns:
            None.
        """
        self._id = conduit_id
        self._name = name
        self._creations = {}
        self.__dynamic_environment__ = True
        self._creation_gate_controller = CreationGateController()
        self.registered: list[tuple[object, object]] = []

    def _register_to_creations(self, spell: object, obj: object) -> None:
        """
        Purpose:
            Record registration of existing creations.
        Contract:
            - Appends (spell, obj) to the registered list.
        Args:
            spell: Spell instance being registered.
            obj: Existing object bound to the spell.
        Returns:
            None.
        """
        self.registered.append((spell, obj))


def test_component_spellbook_bind_registers_lineage_and_states() -> None:
    """
    Purpose:
        Validate Spellbook.bind registers lineage and uses spell system states.
    Contract:
        - register_index receives the SpellIndex and bound Spell instance.
        - The bound Spell references the injected SpellSystemStates instance.
    Returns:
        None.
    Raises:
        AssertionError: If lineage or state wiring is incorrect.
    """
    spellbook = _make_spellbook()
    states = _SpellSystemStatesStub()
    spellbook._spell_system_states = states

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )

        assert len(states.registered_lineages) == 1
        registered_index, registered_spell_id = states.registered_lineages[0]
        assert registered_index in spellbook.spells

        bound_spell = _get_spell_by_version_id(spellbook, spell_id)
        assert bound_spell is not None
        assert registered_spell_id == spell_id
        assert bound_spell.spell is BasicService
        assert bound_spell._spell_system_states is states
        assert bound_spell.spell_index.selected_spell_id == spell_id
    finally:
        spellbook.cleanup()


def test_component_spellbook_bind_rejects_duplicate_binding_key() -> None:
    """
    Purpose:
        Validate bind rejects duplicate normalized binding keys.
    Contract:
        - Rebinding a different spell under the same frame/binding raises RuntimeError.
    Returns:
        None.
    Raises:
        AssertionError: If duplicate bindings are not rejected.
    """
    spellbook = _make_spellbook()

    class ServiceA:
        """
        Purpose:
            Provide a simple spell for duplicate binding tests.
        Contract:
            No behavior beyond type identity.
        """

    class ServiceB:
        """
        Purpose:
            Provide a second spell for duplicate binding tests.
        Contract:
            No behavior beyond type identity.
        """

    try:
        spellbook.bind(
            spell=ServiceA,
            existence=Existence.unique,
            permissions="create",
            spellframe=IService,
            binding_name="primary",
        )

        with pytest.raises(RuntimeError, match="already active in this frame"):
            spellbook.bind(
                spell=ServiceB,
                existence=Existence.unique,
                permissions="create",
                spellframe=IService,
                binding_name="primary",
            )
    finally:
        spellbook.cleanup()


def test_component_spellbook_bind_existing_object_registers_to_creations() -> None:
    """
    Purpose:
        Validate binding an existing object registers it to a conjured conduit.
    Contract:
        - _register_to_creations is invoked for existing-object spells.
        - The bound Spell is stamped with owner metadata.
        - The bind window is stubbed out, so a BindWindow record stands in for
          the window's own (0.2.8335): the late bind records its spell id there.
    Returns:
        None.
    Raises:
        AssertionError: If ownership or registration is missing.
    """
    spellbook = _make_spellbook()
    states = _SpellSystemStatesStub()
    spellbook._spell_system_states = states
    conduit = _ConduitStub(conduit_id="owner-id", name="owner-name")
    spellbook._conduit = conduit
    spellbook._conjured = True
    spellbook._bind_family_disabled_for_current_posture = lambda: False
    spellbook._binding_transaction_is_active = lambda: True
    spellbook.transaction = lambda *args, **kwargs: contextlib.nullcontext()
    window = BindWindow("tx-component-existing-object")
    spellbook._current_bind_window = lambda: window
    spellbook._run_post_conjure_structural_phases = lambda spells: None
    existing = BasicService(marker="existing")

    try:
        spell_id = spellbook.bind(
            spell=existing,
            existence=Existence.unique,
            permissions="create",
        )

        assert len(conduit.registered) == 1
        registered_spell, registered_obj = conduit.registered[0]
        assert registered_obj is existing

        bound_spell = _get_spell_by_version_id(spellbook, spell_id)
        assert bound_spell is not None
        assert registered_spell is bound_spell
        assert bound_spell.user_created_object is existing
        assert bound_spell._owner_conduit_id == conduit._id
        assert bound_spell._owner_conduit_name == conduit._name
        assert window.late_bind_spell_ids == (spell_id,)
    finally:
        spellbook.cleanup()


def test_component_spellbook_transaction_context_allows_post_conjure_bind() -> None:
    """
    Purpose:
        Validate change-control bind transactions re-open binding after conjure.
    Contract:
        - Binding after conjure requires an active bind transaction.
        - transaction("bind") opens and closes the binding window.
    Returns:
        None.
    Raises:
        AssertionError: If post-conjure bind gating is incorrect.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    try:
        first_spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )

        with spellbook.transaction("bind"):
            second_spell_id = spellbook.bind(
                spell=BasicConfig,
                existence=Existence.unique,
                permissions="create",
                binding_name="second",
            )

        assert first_spell_id is not None
        assert second_spell_id is not None
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_bind_respects_disable_bind_before_conjure() -> None:
    """
    Purpose:
        Validate the public Spellbook.bind surface respects disable_bind before conjure.
    Contract:
        - Pre-conjure bind is rejected when the frame posture disables bind-family entry.
    Returns:
        None.
    Raises:
        AssertionError: If pre-conjure bind bypasses the disable_bind gate.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_disable_bind(True)

    try:
        with pytest.raises(RuntimeError, match="disabled"):
            spellbook.bind(
                spell=BasicService,
                existence=Existence.unique,
                permissions="create",
            )
    finally:
        spellbook.cleanup()


def test_component_spellbook_scan_respects_disable_bind_before_conjure() -> None:
    """
    Purpose:
        Validate the public Spellbook.scan surface respects disable_bind before conjure.
    Contract:
        - Pre-conjure scan is rejected when the frame posture disables bind-family entry.
    Returns:
        None.
    Raises:
        AssertionError: If pre-conjure scan bypasses the disable_bind gate.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_disable_bind(True)

    try:
        with pytest.raises(RuntimeError, match="disabled"):
            spellbook.scan(scan_bind_module_core)
    finally:
        spellbook.cleanup()


def test_component_spellbook_begin_transaction_bind_respects_disable_bind_before_conjure() -> None:
    """
    Purpose:
        Validate Spellbook.begin_transaction("bind") respects disable_bind before conjure.
    Contract:
        - Pre-conjure bind transactions are rejected when disable_bind is enabled.
        - No live bind session is mirrored into the registry on failure.
    Returns:
        None.
    Raises:
        AssertionError: If begin_transaction("bind") bypasses the disable gate.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_disable_bind(True)
    registry = Spellbook._aether._get_existing_frame(
        spellbook._aetheric_frame_name
    ).devops_information_registry

    try:
        with pytest.raises(RuntimeError, match="disabled"):
            spellbook.begin_transaction("bind")
        assert registry.list_live_transactions_for_type("bind") == ()
    finally:
        spellbook.cleanup()


def test_component_spellbook_bind_respects_disable_all_transactions_after_conjure() -> None:
    """
    Purpose:
        Validate the public Spellbook.bind surface respects the post-conjure transaction gate.
    Contract:
        - Post-conjure bind is rejected when disable_all_transactions_after_conjure is enabled.
    Returns:
        None.
    Raises:
        AssertionError: If post-conjure bind bypasses the frame posture gate.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    spellbook._aetheric_frame_configuration.with_disable_all_transactions_after_conjure(
        True
    )
    conduit = spellbook.conjure(dynamic=True, name="root")
    try:
        with pytest.raises(RuntimeError, match="disabled"):
            spellbook.bind(
                spell=BasicService,
                existence=Existence.unique,
                permissions="create",
            )
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_scan_respects_disable_all_transactions_after_conjure() -> None:
    """
    Purpose:
        Validate the public Spellbook.scan surface respects the post-conjure transaction gate.
    Contract:
        - Post-conjure scan is rejected when disable_all_transactions_after_conjure is enabled.
    Returns:
        None.
    Raises:
        AssertionError: If post-conjure scan bypasses the frame posture gate.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    spellbook._aetheric_frame_configuration.with_disable_all_transactions_after_conjure(
        True
    )
    conduit = spellbook.conjure(dynamic=True, name="root")
    try:
        with pytest.raises(RuntimeError, match="disabled"):
            spellbook.scan(scan_bind_module_core)
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_begin_transaction_bind_respects_disable_all_transactions_after_conjure() -> None:
    """
    Purpose:
        Validate Spellbook.begin_transaction("bind") respects the post-conjure transaction gate.
    Contract:
        - Post-conjure bind transactions are rejected when disable_all_transactions_after_conjure is enabled.
        - No live bind session is mirrored into the registry on failure.
    Returns:
        None.
    Raises:
        AssertionError: If begin_transaction("bind") bypasses the frame posture gate.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    spellbook._aetheric_frame_configuration.with_disable_all_transactions_after_conjure(
        True
    )
    conduit = spellbook.conjure(dynamic=True, name="root")
    registry = conduit._aetheric_frame.devops_information_registry
    try:
        with pytest.raises(RuntimeError, match="disabled"):
            spellbook.begin_transaction("bind")
        assert registry.list_live_transactions_for_type("bind") == ()
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_conjure_sets_disposal_metadata() -> None:
    """
    Purpose:
        Validate bind-owned disposal metadata survives conjure unchanged.
    Contract:
        - Class spells keep the resolved ordered disposal-method list computed at bind.
        - Non-class spells keep an empty disposal-method list.
        - Conjure does not run a second disposal rewrite pass.
        - has_disposal_methods is True only when the resolved list is non-empty.
    Returns:
        None.
    Raises:
        AssertionError: If disposal metadata is missing or incorrect.
    """
    config = SpellbookConfiguration("default")
    config.set_property("disposal_method_names", ["cleanup", "close", "dispose"])
    config.load_default_dictionary()
    spellbook = Spellbook(configuration=config)
    config = spellbook.get_configuration()
    config.set_property("phase_scheduler_workers_per_spellbook", 1)

    class DisposableService:
        """
        Purpose:
            Provide a class with cleanup and close methods.
        Contract:
            - cleanup and close are present for disposal metadata matching.
        """
        def cleanup(self) -> None:
            """
            Purpose:
                Provide a cleanup method for disposal matching.
            Contract:
                No side effects.
            Returns:
                None.
            """
            return None

        def close(self) -> None:
            """
            Purpose:
                Provide a close method for disposal matching.
            Contract:
                No side effects.
            Returns:
                None.
            """
            return None

    def factory() -> object:
        """
        Purpose:
            Provide a callable spell for disposal metadata checks.
        Contract:
            - Returns a new object instance.
        Returns:
            object: A fresh object.
        """
        return object()

    try:
        disposable_id = spellbook.bind(
            spell=DisposableService,
            existence=Existence.unique,
            permissions="create",
        )
        callable_id = spellbook.bind(
            spell=factory,
            existence=Existence.unique,
            permissions="create",
            binding_name="callable",
        )

        conduit = spellbook.conjure(name="root")
        try:
            disposable_spell = _get_spell_by_version_id(spellbook, disposable_id)
            assert disposable_spell is not None
            assert disposable_spell.disposal_method_names == ["cleanup", "close"]
            assert disposable_spell.has_disposal_methods is True

            callable_spell = _get_spell_by_version_id(spellbook, callable_id)
            assert callable_spell is not None
            assert callable_spell.disposal_method_names == []
            assert callable_spell.has_disposal_methods is False
        finally:
            conduit.permanent_cleanup()
    finally:
        spellbook.cleanup()


def test_component_spellbook_end_transaction_wrong_type_keeps_binding_active() -> None:
    """
    Purpose:
        Validate end_transaction type mismatches do not close binding windows.
    Contract:
        - end_transaction raises for mismatched transaction types.
        - Binding remains active after the mismatch until the correct end.
    Returns:
        None.
    Raises:
        AssertionError: If binding window closes on a mismatched end.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    try:
        spellbook.begin_transaction("bind")
        with pytest.raises(RuntimeError, match="does not match"):
            spellbook.end_transaction("link")

        spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )

        spellbook.end_transaction("bind")
        spellbook.bind(
            spell=BasicConfig,
            existence=Existence.unique,
            permissions="create",
            binding_name="after-close",
        )
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_transaction_context_closes_on_exception() -> None:
    """
    Purpose:
        Validate transaction context closes the binding window on errors.
    Contract:
        - Exceptions inside transaction("bind") still close binding access.
    Returns:
        None.
    Raises:
        AssertionError: If binding remains active after an exception.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    try:
        with pytest.raises(RuntimeError, match="boom"):
            with spellbook.transaction("bind"):
                raise RuntimeError("boom")

        spellbook.bind(
            spell=BasicConfig,
            existence=Existence.unique,
            permissions="create",
            binding_name="after-error",
        )
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_begin_transaction_invalid_type_raises() -> None:
    """
    Purpose:
        Validate invalid transaction types are rejected.
    Contract:
        - begin_transaction no longer guards transaction types itself (the
          Spellbook-side allow-list normalizer was removed). An unknown type
          flows through to the mediator, which rejects it because the submitting
          identity declares no support for it, raising RuntimeError.
    Returns:
        None.
    Raises:
        AssertionError: If invalid transaction types are accepted.
    """
    spellbook = _make_spellbook()
    try:
        with pytest.raises(RuntimeError, match="does not declare support"):
            spellbook.begin_transaction("unknown")
    finally:
        spellbook.cleanup()


def test_component_spellbook_begin_transaction_disabled_change_control_tracks_request() -> None:
    """
    Purpose:
        Validate change-control disabled mode still tracks in-flight requests.
    Contract:
        - begin_transaction admits the request when change-control is disabled.
        - In-flight registry contains the admitted request.
    Returns:
        None.
    Raises:
        AssertionError: If in-flight tracking is missing.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    change_control = Aether()._get_change_control_manager("default")
    try:
        change_control.disable_change_control()
        spellbook.begin_transaction("bind", scope_keys=["scope:custom"])
        in_flight = change_control.transaction_manager().list_in_flight()
        assert len(in_flight) == 1
        active_request = spellbook._get_required_transaction_mediator().get_active_request()
        assert active_request in in_flight
    finally:
        if spellbook._get_required_transaction_mediator().get_active_request() is not None:
            spellbook.end_transaction("bind")
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_begin_transaction_with_conduit_id_tracks_scope() -> None:
    """
    Purpose:
        Validate conduit ids are recorded in change-control requests.
    Contract:
        - begin_transaction stores the initiator conduit id in conduit_ids.
        - Base spellbook scope key is always included.
    Returns:
        None.
    Raises:
        AssertionError: If conduit ids or scopes are missing.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    change_control = Aether()._get_change_control_manager("default")
    try:
        spellbook.begin_transaction("bind", conduit_id=conduit.id)
        request = change_control.transaction_manager().list_in_flight()[0]
        assert conduit.id in request.conduit_ids
        assert f"scope:spellbook:{spellbook._id}" in request.scope_keys
    finally:
        spellbook.end_transaction("bind")
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_begin_transaction_registers_live_registry_session() -> None:
    """
    Purpose:
        Validate bind transactions are mirrored through the live dev-ops registry.
    Contract:
        - begin_transaction("bind") creates one live bind session visible by spellbook identity and type.
    Returns:
        None.
    Raises:
        AssertionError: If the live bind session is not mirrored correctly.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    registry = conduit._aetheric_frame.devops_information_registry
    try:
        spellbook.begin_transaction("bind")
        sessions = registry.list_live_transactions_for_identity(
            owner_kind="spellbook",
            owner_id=spellbook._id,
        )
        assert len(sessions) == 1
        assert sessions[0].request.request_type is ChangeTransactionType.BIND
        assert registry.list_live_transactions_for_type("bind") == sessions
    finally:
        spellbook.end_transaction("bind")
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_end_transaction_clears_live_registry_session() -> None:
    """
    Purpose:
        Validate ending a bind transaction clears the live registry mirror.
    Contract:
        - No live spellbook bind session remains after end_transaction.
    Returns:
        None.
    Raises:
        AssertionError: If the registry mirror survives transaction end.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    registry = conduit._aetheric_frame.devops_information_registry
    try:
        spellbook.begin_transaction("bind")
        spellbook.end_transaction("bind")
        assert registry.list_live_transactions_for_identity(
            owner_kind="spellbook",
            owner_id=spellbook._id,
        ) == ()
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_post_conjure_bind_updates_staged_binding_keys() -> None:
    """
    Purpose:
        Validate late bind updates staged binding metadata on the live session.
    Contract:
        - Binding during an active bind transaction refreshes staged binding keys.
    Returns:
        None.
    Raises:
        AssertionError: If staged binding keys are not updated.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    registry = conduit._aetheric_frame.devops_information_registry
    try:
        spellbook.begin_transaction("bind")
        spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        sessions = registry.list_live_transactions_for_identity(
            owner_kind="spellbook",
            owner_id=spellbook._id,
        )
        assert len(sessions) == 1
        assert sessions[0].staged.binding_keys == (("basicservice", "__default__"),)
    finally:
        spellbook.end_transaction("bind")
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_transaction_context_exposes_active_request() -> None:
    """
    Purpose:
        Validate the Spellbook bind context exposes the active request.
    Contract:
        - The mediator active request is a bind request while the context is live.
        - The active request clears after context exit.
    Returns:
        None.
    Raises:
        AssertionError: If active request visibility drifts.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    mediator = spellbook._get_required_transaction_mediator()
    try:
        with spellbook.transaction("bind"):
            request = mediator.get_active_request()
            assert request is not None
            assert request.request_type is ChangeTransactionType.BIND
        assert mediator.get_active_request() is None
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_transaction_context_abort_clears_live_registry_session() -> None:
    """
    Purpose:
        Validate errors inside the bind context abort and clear the live registry mirror.
    Contract:
        - The live spellbook bind session is removed after the exception unwinds.
    Returns:
        None.
    Raises:
        AssertionError: If abort leaves a live registry session behind.
    """
    spellbook = _make_spellbook()
    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    registry = conduit._aetheric_frame.devops_information_registry
    try:
        with pytest.raises(RuntimeError, match="boom"):
            with spellbook.transaction("bind"):
                raise RuntimeError("boom")
        assert registry.list_live_transactions_for_identity(
            owner_kind="spellbook",
            owner_id=spellbook._id,
        ) == ()
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_bind_updates_spell_ids_cache() -> None:
    """
    Purpose:
        Validate bind keeps the local spell version cache warm.
    Contract:
        - _spell_ids includes the newly bound spell id.
    Returns:
        None.
    Raises:
        AssertionError: If _spell_ids is not updated.
    """
    spellbook = _make_spellbook()
    states = _SpellSystemStatesStub()
    spellbook._spell_system_states = states

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        assert spellbook._spell_ids is not None
        assert spell_id in spellbook._spell_ids
    finally:
        spellbook.cleanup()


def test_component_spellbook_conjure_registers_and_cleanup_unregisters_risk_manager_state() -> None:
    """
    Purpose:
        Validate conjure and cleanup wire live conduit state into RiskManager.
    Contract:
        - Conjure registers the root conduit in the per-frame RiskManager.
        - Existing local spell lineages are seeded into the conduit risk state.
        - Conduit cleanup removes the conduit bucket from the RiskManager.
    Returns:
        None.
    Raises:
        AssertionError: If RiskManager runtime state is missing or stale.
    """
    spellbook = _make_spellbook()
    try:
        spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        lineage_id = next(iter(spellbook.spells.keys())).id

        conduit = spellbook.conjure(name="root")
        risk_manager = spellbook._aether._get_devops_manager(
            spellbook._aetheric_frame_name
        ).risk_manager
        try:
            state = risk_manager._conduit_states.get(conduit.id)
            assert state is not None
            assert state.spellbook is spellbook
            assert lineage_id in state.lineages
            assert spellbook._spellbook_validation_required is False
            conduit_id = conduit.id
        finally:
            conduit.permanent_cleanup()

        assert conduit_id not in risk_manager._conduit_states
    finally:
        spellbook.cleanup()


def test_component_spellbook_link_contract_updates_spellbook_contract_buckets() -> None:
    """
    Purpose:
        Validate link-contract helpers manage only spellbook bucket state.
    Contract:
        - _create_link_contract creates contracted spell buckets for the peer.
        - _sever_link_contract removes those buckets again.
    Returns:
        None.
    Raises:
        AssertionError: If the runtime mirror is not updated.
    """
    spellbook = _make_spellbook()
    conduit = spellbook.conjure(name="root")
    try:
        spellbook._create_link_contract("provider-1")
        assert "provider-1" in spellbook._contracted_spells
        assert "provider-1" in spellbook._lookup_contracted_spells
        assert "provider-1" in spellbook._contracted_spell_ids
        assert "provider-1" in spellbook._contracted_spells_by_id

        spellbook._sever_link_contract("provider-1")
        assert "provider-1" not in spellbook._contracted_spells
        assert "provider-1" not in spellbook._lookup_contracted_spells
        assert "provider-1" not in spellbook._contracted_spell_ids
        assert "provider-1" not in spellbook._contracted_spells_by_id
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_describe_spells_runtime_dump_includes_owner_and_shape() -> None:
    """
    Purpose:
        Validate the authoring dump surface against a live post-conjure Spellbook.
    Contract:
        - describe_spells_in_spellbook returns one detached dict per visible spell.
        - owner_conduit_id reflects the live root conduit after post-conjure bind.
        - binding_name defaults to "__default__" when omitted.
        - spellframe values are rendered as user-facing strings.
    Returns:
        None.
    Raises:
        AssertionError: If the runtime dump shape is incorrect.
    """
    spellbook = Spellbook()
    config = spellbook.get_configuration()
    config.set_property("phase_scheduler_workers_per_spellbook", 1)

    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    try:
        with spellbook.transaction("bind"):
            spellbook.bind(
                spell=BasicService,
                existence=Existence.unique,
                permissions="create",
            )
            spellbook.bind(
                spell=BasicConfig,
                existence=Existence.unique,
                permissions="create",
                spellframe=IService,
                binding_name="secondary",
            )

        descriptions = spellbook.describe_spells_in_spellbook()

        assert len(descriptions) == 2
        assert all(
            set(description.keys()) == {
                "spell_id",
                "spell_name",
                "binding_name",
                "spellframe",
                "existence",
                "resolvable",
                "owner_conduit_id",
            }
            for description in descriptions
        )
        assert [description["owner_conduit_id"] for description in descriptions] == [
            conduit.id,
            conduit.id,
        ]
        by_name = {description["spell_name"]: description for description in descriptions}
        assert set(by_name.keys()) == {"BasicService", "BasicConfig"}
        assert by_name["BasicService"]["binding_name"] == "__default__"
        assert by_name["BasicService"]["spellframe"] is None
        assert by_name["BasicConfig"]["binding_name"] == "secondary"
        assert by_name["BasicConfig"]["spellframe"] == "IService"
        assert all(description["existence"] == "unique" for description in descriptions)
        assert all(description["resolvable"] is True for description in descriptions)
    finally:
        conduit.permanent_cleanup()
        spellbook.cleanup()


def test_component_spellbook_post_conjure_bind_publishes_incremental_nexus_spell_record() -> None:
    """
    Purpose:
        Validate late binds publish incremental spell records into passive Nexus.
    Contract:
        - A Rift-enabled frame publishes the initial conjure state.
        - A post-conjure bind publishes the newly bound spell record.
        - The late-bound spell record is removed again on conduit cleanup.
    Returns:
        None.
    Raises:
        AssertionError: If incremental Nexus publication is missing.
    """
    configuration = SpellbookConfiguration(aether_frame="ops")
    apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    set_frame_rift_enabled_for_spellbook_configuration(configuration, True)
    spellbook = Spellbook(aetheric_frame="ops", configuration=configuration)
    spellbook_id = spellbook.id

    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    late_spell_id = None
    try:
        with spellbook.transaction("bind"):
            late_spell_id = spellbook.bind(
                spell=BasicService,
                existence=Existence.unique,
                permissions="create",
                binding_name="late",
            )

        descriptor = Nexus()._get_required_frame_descriptor("ops")
        assert (spellbook_id, late_spell_id) in descriptor.spell_records_by_key
    finally:
        conduit.permanent_cleanup()

    descriptor = Nexus()._get_required_frame_descriptor("ops")
    assert (spellbook_id, late_spell_id) not in descriptor.spell_records_by_key
    spellbook.cleanup()


def test_component_spellbook_post_conjure_scan_publishes_passive_nexus_spell_records() -> None:
    """
    Purpose:
        Validate late scan bindings publish batched spell records into passive Nexus.
    Contract:
        - scan after conjure publishes one spell record per scanned spell id.
        - conduit cleanup removes those scanned spell records again.
    Returns:
        None.
    Raises:
        AssertionError: If passive Nexus does not reflect the scan lifecycle.
    """
    configuration = SpellbookConfiguration(aether_frame="ops")
    apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    set_frame_rift_enabled_for_spellbook_configuration(configuration, True)
    spellbook = Spellbook(aetheric_frame="ops", configuration=configuration)
    spellbook_id = spellbook.id

    spellbook._aetheric_frame_configuration.with_system_state("dynamic")
    conduit = spellbook.conjure(dynamic=True, name="root")
    spell_ids = []
    try:
        with spellbook.transaction("bind"):
            spell_ids = spellbook.scan(scan_bind_module_core)

        descriptor = Nexus()._get_required_frame_descriptor("ops")
        for spell_id in spell_ids:
            assert (spellbook_id, spell_id) in descriptor.spell_records_by_key
    finally:
        conduit.permanent_cleanup()

    descriptor = Nexus()._get_required_frame_descriptor("ops")
    for spell_id in spell_ids:
        assert (spellbook_id, spell_id) not in descriptor.spell_records_by_key
    spellbook.cleanup()


def test_component_spellbook_cleanup_unregisters_lineages() -> None:
    """
    Purpose:
        Validate Spellbook.cleanup unregisters local lineages from SpellSystemStates.
    Contract:
        - unregister_index is called once per local SpellIndex.
    Returns:
        None.
    Raises:
        AssertionError: If unregister_index is missing or incomplete.
    """
    spellbook = _make_spellbook()
    states = _SpellSystemStatesStub()
    spellbook._spell_system_states = states

    try:
        spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spellbook.bind(
            spell=BasicConfig,
            existence=Existence.unique,
            permissions="create",
        )
        expected = [index for index, _spell in states.registered_lineages]
    finally:
        spellbook.cleanup()

    for spell_index in expected:
        assert spell_index in states.unregistered_lineages
    assert len(states.unregistered_lineages) == len(expected)


def test_component_spellbook_cleanup_and_remove_spell_unregisters_and_removes_local_spell() -> None:
    """
    Purpose:
        Validate the private retirement step `_cleanup_and_remove_spell` (the public
        `cleanup_and_remove_spell` until 0.2.8318) unregisters local state before cleanup.
    Contract:
        - The spell index is unregistered from SpellSystemStates.
        - The spell is removed from local Spellbook pools/maps.
        - The removed spell is cleaned locally at the end of the flow.
    Returns:
        None.
    Raises:
        AssertionError: If local spell removal leaves stale registry entries.
    """
    spellbook = _make_spellbook()
    states = _SpellSystemStatesStub()
    spellbook._spell_system_states = states

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None
        spell_index = spell.spell_index

        spellbook._cleanup_and_remove_spell(spell)

        assert spell._cleaned is True
        assert spell_index in states.unregistered_lineages
        assert spell_id not in spellbook._spell_id_pool
        assert spell_id not in spellbook._spells_by_id
        assert spell_index not in spellbook._spells
    finally:
        spellbook.cleanup()


def test_component_spellbook_cleanup_and_remove_spell_accepts_spell_id() -> None:
    """
    Purpose:
        Validate the private retirement step `_cleanup_and_remove_spell` accepts a versioned spell id.
    Contract:
        - The spell is resolved from `_spells_by_id`.
        - Removal semantics match the direct Spell-object path.
    Returns:
        None.
    Raises:
        AssertionError: If spell-id removal leaves stale local entries.
    """
    spellbook = _make_spellbook()
    states = _SpellSystemStatesStub()
    spellbook._spell_system_states = states

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None
        spell_index = spell.spell_index

        spellbook._cleanup_and_remove_spell(spell_id)

        assert spell._cleaned is True
        assert spell_index in states.unregistered_lineages
        assert spell_id not in spellbook._spell_id_pool
        assert spell_id not in spellbook._spells_by_id
    finally:
        spellbook.cleanup()


def test_component_spellbook_bind_after_conjure_sets_owner_metadata() -> None:
    """
    Purpose:
        Validate binding after conjure stamps owner metadata on new spells.
    Contract:
        - New spells receive owner conduit id/name and conduit-owned creations.
        - No creation registration occurs for class-based spells.
        - The bind window is stubbed out, so a BindWindow record stands in for
          the window's own (0.2.8335).
    Returns:
        None.
    Raises:
        AssertionError: If ownership metadata is missing or incorrect.
    """
    spellbook = _make_spellbook()
    states = _SpellSystemStatesStub()
    spellbook._spell_system_states = states
    conduit = _ConduitStub(conduit_id="owner-id", name="owner-name")
    spellbook._conduit = conduit
    spellbook._conjured = True
    spellbook._bind_family_disabled_for_current_posture = lambda: False
    spellbook._binding_transaction_is_active = lambda: True
    spellbook.transaction = lambda *args, **kwargs: contextlib.nullcontext()
    window = BindWindow("tx-component-owner-metadata")
    spellbook._current_bind_window = lambda: window
    spellbook._run_post_conjure_structural_phases = lambda spells: None

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        assert conduit.registered == []

        bound_spell = _get_spell_by_version_id(spellbook, spell_id)
        assert bound_spell is not None
        assert bound_spell.user_created_object is None
        assert bound_spell._owner_conduit_id == conduit._id
        assert bound_spell._owner_conduit_name == conduit._name
    finally:
        spellbook.cleanup()


def test_component_spellbook_add_hooks_to_spell_attaches_lists() -> None:
    """
    Purpose:
        Validate hook lists are attached to spells via the private hook helper.
    Contract:
        - pre_hooks, activation_hooks, and post_hooks are stored on the Spell.
    Returns:
        None.
    Raises:
        AssertionError: If hooks are not assigned correctly.
    """
    spellbook = _make_spellbook()

    def pre_hook() -> None:
        """
        Purpose:
            Provide a pre-hook for Spellbook hook attachment.
        Contract:
            - No side effects; used for identity checks.
        Returns:
            None.
        """
        return None

    def activation_hook() -> None:
        """
        Purpose:
            Provide an activation hook for Spellbook hook attachment.
        Contract:
            - No side effects; used for identity checks.
        Returns:
            None.
        """
        return None

    def post_hook() -> None:
        """
        Purpose:
            Provide a post-hook for Spellbook hook attachment.
        Contract:
            - No side effects; used for identity checks.
        Returns:
            None.
        """
        return None

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None

        spellbook._add_hooks_to_spell(
            spell,
            pre_hooks=[pre_hook],
            activation_hooks=[activation_hook],
            post_hooks=[post_hook],
        )

        assert spell._pre_hooks == [pre_hook]
        assert spell._activation_hooks == [activation_hook]
        assert spell._post_hooks == [post_hook]
    finally:
        spellbook.cleanup()


def test_component_spellbook_add_hooks_to_spell_sets_hooks_enabled() -> None:
    """
    Purpose:
        Verify hook attachment enables the spell hook gate.
    Contract:
        - _hooks_enabled is True when any hook list is provided.
    Returns:
        None.
    Raises:
        AssertionError: If hook gating does not enable.
    """
    spellbook = _make_spellbook()

    def pre_hook() -> None:
        """
        Purpose:
            Provide a pre-hook for hook gate checks.
        Contract:
            - No side effects; used for identity checks.
        Returns:
            None.
        """
        return None

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None

        spellbook._add_hooks_to_spell(spell, pre_hooks=[pre_hook])

        assert spell._hooks_enabled is True
    finally:
        spellbook.cleanup()


def test_component_spellbook_add_hooks_to_spell_partial_update_preserves_existing() -> None:
    """
    Purpose:
        Verify partial hook updates keep existing hook lists intact.
    Contract:
        - Previously set hooks remain when only new lists are supplied.
    Returns:
        None.
    Raises:
        AssertionError: If existing hooks are overwritten.
    """
    spellbook = _make_spellbook()

    def pre_hook() -> None:
        """
        Purpose:
            Provide a pre-hook for partial update checks.
        Contract:
            - No side effects; used for identity checks.
        Returns:
            None.
        """
        return None

    def activation_hook(_: object) -> None:
        """
        Purpose:
            Provide an activation hook for partial update checks.
        Contract:
            - No side effects; used for identity checks.
        Returns:
            None.
        """
        return None

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None

        spellbook._add_hooks_to_spell(spell, pre_hooks=[pre_hook])
        spellbook._add_hooks_to_spell(spell, activation_hooks=[activation_hook])

        assert spell._pre_hooks == [pre_hook]
        assert spell._activation_hooks == [activation_hook]
        assert spell._hooks_enabled is True
    finally:
        spellbook.cleanup()


def test_component_spellbook_add_hooks_to_spell_no_kwargs_is_noop() -> None:
    """
    Purpose:
        Verify _add_hooks_to_spell is a no-op when no hooks are provided.
    Contract:
        - Existing hook lists are preserved.
    Returns:
        None.
    Raises:
        AssertionError: If existing hooks are modified.
    """
    spellbook = _make_spellbook()

    def pre_hook() -> None:
        """
        Purpose:
            Provide a pre-hook for noop checks.
        Contract:
            - No side effects; used for identity checks.
        Returns:
            None.
        """
        return None

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None

        spellbook._add_hooks_to_spell(spell, pre_hooks=[pre_hook])
        original_pre = spell._pre_hooks

        spellbook._add_hooks_to_spell(spell)

        assert spell._pre_hooks is original_pre
        assert spell._hooks_enabled is True
    finally:
        spellbook.cleanup()


def test_component_spellbook_add_hooks_to_spell_empty_lists_disable_gate() -> None:
    """
    Purpose:
        Verify empty hook lists disable the hook gate.
    Contract:
        - _hooks_enabled is False when all hook lists are empty.
    Returns:
        None.
    Raises:
        AssertionError: If hook gating remains enabled.
    """
    spellbook = _make_spellbook()

    def pre_hook() -> None:
        """
        Purpose:
            Provide a pre-hook for gate disable checks.
        Contract:
            - No side effects; used for identity checks.
        Returns:
            None.
        """
        return None

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None

        spellbook._add_hooks_to_spell(spell, pre_hooks=[pre_hook])
        spellbook._add_hooks_to_spell(
            spell,
            pre_hooks=[],
            activation_hooks=[],
            post_hooks=[],
        )

        assert spell._pre_hooks == []
        assert spell._activation_hooks == []
        assert spell._post_hooks == []
        assert spell._hooks_enabled is False
    finally:
        spellbook.cleanup()


def test_component_spellbook_add_hooks_to_spell_rejects_non_callable() -> None:
    """
    Purpose:
        Validate hook attachment rejects non-callable hooks.
    Contract:
        - _add_hooks_to_spell raises TypeError for non-callable hook entries.
    Returns:
        None.
    Raises:
        AssertionError: If non-callable hooks are accepted.
    """
    spellbook = _make_spellbook()
    bad_hook = object()

    try:
        spell_id = spellbook.bind(
            spell=BasicService,
            existence=Existence.unique,
            permissions="create",
        )
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None

        with pytest.raises(TypeError, match="pre_hooks"):
            spellbook._add_hooks_to_spell(spell, pre_hooks=[bad_hook])
    finally:
        spellbook.cleanup()


def test_component_spellbook_add_hooks_to_spell_rejects_non_spell() -> None:
    """
    Purpose:
        Validate hook attachment rejects non-Spell inputs.
    Contract:
        - _add_hooks_to_spell raises TypeError when the target is not a Spell.
    Returns:
        None.
    Raises:
        AssertionError: If non-Spell inputs are accepted.
    """
    spellbook = _make_spellbook()
    try:
        with pytest.raises(TypeError, match="spell must be an instance"):
            spellbook._add_hooks_to_spell(object(), pre_hooks=[])
    finally:
        spellbook.cleanup()


def test_component_spellbook_make_spell_key_normalizes_inputs() -> None:
    """
    Purpose:
        Validate _make_spell_key uses normalized spell key parts.
    Contract:
        - Returned key matches SpellInputUtils.make_spell_key_from_parts.
    Returns:
        None.
    Raises:
        AssertionError: If key normalization does not match helper behavior.
    """
    spellbook = _make_spellbook()
    try:
        key = spellbook._make_spell_key("ISERVICE", "BasicService", "PRIMARY")
        expected = SpellInputUtils.make_spell_key_from_parts(
            spellframe="ISERVICE",
            spell_name="BasicService",
            binding_name="PRIMARY",
        )
        assert key == expected
    finally:
        spellbook.cleanup()


def test_component_spellbook_create_link_contract_raises_on_inconsistent_state() -> None:
    """
    Purpose:
        Validate inconsistent contract maps raise on creation.
    Contract:
        - _create_link_contract raises RuntimeError when maps are inconsistent.
    Returns:
        None.
    Raises:
        AssertionError: If inconsistent state does not raise.
    """
    spellbook = _make_spellbook()
    conduit_id = "peer"
    spellbook._contracted_spells[conduit_id] = {}

    try:
        with pytest.raises(RuntimeError, match="Inconsistent link contract state"):
            spellbook._create_link_contract(conduit_id)
    finally:
        spellbook.cleanup()


def test_component_spellbook_remove_contracted_spell_raises_when_missing_version() -> None:
    """
    Purpose:
        Validate removal raises when the version id is not present.
    Contract:
        - _remove_contracted_spell raises RuntimeError for unknown version ids.
    Returns:
        None.
    Raises:
        AssertionError: If removal does not raise for missing version ids.
    """
    spellbook = _make_spellbook()
    conduit_id = "peer"

    spell_id = spellbook.bind(
        spell=BasicService,
        existence=Existence.unique,
        permissions="create",
    )

    try:
        spell = _get_spell_by_version_id(spellbook, spell_id)
        assert spell is not None
        spellbook._add_contracted_spell(spell, conduit_id)

        with pytest.raises(RuntimeError, match="not found"):
            spellbook._remove_contracted_spell("missing-version", conduit_id)
    finally:
        spellbook.cleanup()
