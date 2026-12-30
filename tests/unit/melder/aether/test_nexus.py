import gc
import hashlib
import logging
import weakref
from types import SimpleNamespace
from typing import Callable
from typing import Dict, Optional, Tuple
from unittest.mock import Mock

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.aetheric_frame_configuration import AethericFrameConfiguration
from melder.nexus.rift.rift import Rift
from melder.nexus.rift.rift_gate.rift_gate import RiftGate
from melder.nexus.configuration.rift_space_type import RiftSpaceType
from melder.nexus.configuration.rift_configuration import RiftConfiguration
from melder.nexus.acl.frame_acl_configuration import FrameACLConfiguration
from melder.nexus.acl.frame_acl_compiled_access_surface import (
    CompiledFrameACLAccessSurface,
)
from melder.nexus.acl.frame_acl_compiler import FrameACLCompiler
from melder.nexus.frame_descriptor.frame_descriptor import FrameDescriptor
from melder.nexus.frame_descriptor.frame_record import FrameRecord
from melder.nexus.frame_descriptor.frame_descriptor_payload import (
    FrameDescriptorPayload,
)
from melder.nexus.frame_descriptor.conduit_descriptor_payload import (
    ConduitDescriptorPayload,
)
from melder.nexus.frame_descriptor.conduit_record import ConduitRecord
from melder.nexus.frame_descriptor.spell_descriptor_payload import (
    SpellDescriptorPayload,
)
from melder.nexus.frame_descriptor.spell_record import SpellRecord
from melder.nexus.nexus import Nexus
from melder.nexus.rift.frame_viewer.frame_viewer import FrameViewer
from melder.nexus.rift.frame_viewer.static_frame_viewer import (
    StaticFrameViewer,
)
from melder.nexus.rift.projection.codegen_projection import CodegenProjection
from melder.nexus.rift.projection.command_projection import CommandProjection
from melder.nexus.rift.projection.frame_projection_set import FrameProjectionSet
from melder.nexus.rift.projection.view_projection import ViewProjection
from melder.nexus.rift.codegen_system.codegen_system import CodegenSystem
from melder.nexus.rift.codegen_system.codegen_transaction_context import (
    CodegenTransactionContext,
)
from melder.nexus.rift.codegen_system.execution.codegen_compiler import (
    CodegenCompiler,
)
from melder.nexus.rift.codegen_system.execution.codegen_executor import (
    CodegenExecutor,
)
from melder.nexus.rift.codegen_system.namespace.codegen_namespace_builder import (
    CodegenNamespaceBuilder,
)
from melder.nexus.rift.codegen_system.validation.codegen_validation_reporter import (
    CodegenValidationReporter,
)
from melder.nexus.rift.codegen_system.validation.codegen_validator import (
    CodegenValidator,
)
from melder.nexus.rift.command_system.capability_command_system import (
    CapabilityCommandSystem,
)
from melder.nexus.rift.command_system.command_system import (
    CommandSystem,
)
from melder.nexus.rift.command_system.codegen_command_system import (
    CodegenCommandSystem,
)
from melder.nexus.rift.command_system.static_command_system import (
    StaticCommandSystem,
)
from melder.nexus.rift.rift_space.capability_rift_space import CapabilityRiftSpace
from melder.nexus.rift.rift_space.codegen_rift_space import CodegenRiftSpace
from melder.nexus.rift.rift_space.rift_space import RiftSpace
from melder.nexus.rift.rift_space.static_rift_space import StaticRiftSpace
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.conduit_state.conduit_state import ConduitState
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.conduit_ward.policies.policies import Policies
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.configuration.system_state import SystemState
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._nexus_viewer_matrix_support import ViewerProjectionRiftDouble


from tests._frame_posture_test_support import (
    apply_automatic_defaults_for_spellbook_configuration,
    apply_dynamic_defaults_for_spellbook_configuration,
    set_frame_rift_enabled_for_spellbook_configuration,
)
@pytest.fixture(autouse=True)
def fresh_nexus() -> None:
    """
    Reset the Nexus singleton around each test.

    Returns:
        None.
    """
    AetherUtilitySystem._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    _bind_target_frame_configuration(
        "default",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    yield
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()


def _create_enabled_nexus() -> Nexus:
    """
    Create one enabled Nexus with the minimal policy needed for the core unit
    tests.

    Returns:
        Nexus: Enabled Nexus with direct creation and direct Rift access
        allowed.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    nexus.activate(configuration)
    return nexus


def _activate_aether_channel_logger_policy(
    *,
    resolver: Optional[Callable[..., logging.Logger]] = None,
    default_logger: Optional[logging.Logger] = None,
    refresh_hosted_nexus_logger: bool = False,
) -> Aether:
    """
    Activate the Aether-owned automatic channel logger policy for tests.

    Args:
        resolver:
            Optional provider resolver to register.
        default_logger:
            Optional stdlib fallback logger to register.
        refresh_hosted_nexus_logger:
            Whether to explicitly reinitialize the already-hosted Nexus logger
            after the Aether root configuration has been activated.

    Returns:
        Aether:
            Activated Aether singleton for the current test.
    """
    aether = Aether()
    configuration_builder = (
        aether.create_configuration_builder()
        .with_channel_logger_activation_enabled(True)
    )
    if resolver is not None:
        configuration_builder.with_channel_logger_resolver(resolver)
    if default_logger is not None:
        configuration_builder.with_default_logger(default_logger)
    configuration = configuration_builder.build().activate()
    aether.activate(configuration)
    if refresh_hosted_nexus_logger:
        aether._nexus._initialize_logging(None)
    return aether


def _bind_target_frame_configuration(
    frame_name: str,
    *,
    rift_enabled: bool,
    ai_native_enabled: bool = False,
    system_state: SystemState = SystemState.automatic,
) -> None:
    """
    Bind one Melder frame configuration for target-frame eligibility tests.

    Args:
        frame_name:
            Target frame name to configure.
        rift_enabled:
            Whether the frame enables AI profiles.
        ai_native_enabled:
            Whether the frame enables AI-native mode.
        system_state:
            Target frame Melder system state.

    Returns:
        None.
    """
    aether = Aether()
    aether._ensure_frame(frame_name)
    posture = AethericFrameConfiguration(
        origin_spellbook_id="{0}-spellbook".format(frame_name),
        system_state=system_state,
        ai_native_enabled=ai_native_enabled,
        rift_enabled=rift_enabled,
    )
    aether._ensure_frame(frame_name).bind_frame_configuration(posture)


def _seed_frame_descriptor(frame_name: str) -> None:
    """
    Seed one minimal frame descriptor overview for frame-viewer tests.

    Args:
        frame_name:
            Frame name to seed.

    Returns:
        None.
    """
    descriptor = Nexus()._get_or_create_frame_descriptor(frame_name)
    descriptor.set_frame_handle(SimpleNamespace(name=frame_name))
    descriptor.set_frame_overview(
        FrameRecord(
            frame_name=frame_name,
            frame_id="{0}-frame".format(frame_name),
            config_origin_spellbook_id="{0}-spellbook".format(frame_name),
            payload=FrameDescriptorPayload(
                system_state=SystemState.automatic,
                ai_native_enabled=False,
                rift_enabled=True,
                root_conduit_count=0,
                root_conduit_ids=tuple(),
                named_root_conduits=tuple(),
                conduit_cloud_entry_count=0,
                conduit_cloud_names=tuple(),
                cluster_count=0,
                cluster_names=tuple(),
            ),
        )
    )


def _build_descriptor_backed_viewer(
    frame_name: str,
    *,
    command_frame_enabled: bool = True,
    enabled_conduit_ids: Tuple[str, ...] = tuple(),
    enabled_spell_index_ids: Tuple[str, ...] = tuple(),
) -> FrameViewer:
    """
    Build one minimal descriptor-backed viewer for RiftSpace host tests.

    Args:
        frame_name:
            Hosted frame name.
        command_frame_enabled:
            Whether frame-level command access is enabled in the compiled ACL
            surface.
        enabled_conduit_ids:
            Command-enabled conduit ids for the hosted frame.
        enabled_spell_index_ids:
            Command-enabled spell index ids for the hosted frame.

    Returns:
        FrameViewer: Descriptor-backed viewer with one visible frame target.
    """
    _seed_frame_descriptor(frame_name)
    descriptor: FrameDescriptor = Nexus()._get_required_frame_descriptor(frame_name)
    frame_acl_configuration = FrameACLConfiguration.create_default(frame_name)
    compiled_access_surface = CompiledFrameACLAccessSurface(
        frame_name=frame_name,
        configuration_id=frame_acl_configuration.configuration_id,
        view_profile_name=frame_acl_configuration.view_configuration.profile_name,
        view_profile_version=frame_acl_configuration.view_configuration.profile_version,
        codegen_profile_name=frame_acl_configuration.codegen_configuration.profile_name,
        codegen_profile_version=frame_acl_configuration.codegen_configuration.profile_version,
        command_frame_enabled=command_frame_enabled,
        allowed_kinds=("frame",),
        allowed_commands=("query",),
        frame_payload_fields=("system_state", "rift_enabled"),
        visible_conduit_ids=tuple(),
        visible_spell_keys=tuple(),
        visible_spell_index_ids=tuple(),
        enabled_conduit_ids=enabled_conduit_ids,
        enabled_spell_index_ids=enabled_spell_index_ids,
        conduit_payload_sections_by_id={},
        spell_payload_sections_by_key={},
        metadata={"visible_spell_count": 0},
    )
    nexus = Nexus()
    projection_set = FrameProjectionSet(
        frame_name=frame_name,
        view_projection=ViewProjection(
            frame_name=frame_name,
            frame_descriptor=descriptor,
            frame_acl_configuration=frame_acl_configuration,
            compiled_access_surface=compiled_access_surface,
            metadata={"surface": "view"},
        ),
        command_projection=CommandProjection(
            frame_name=frame_name,
            frame_descriptor=descriptor,
            frame_acl_configuration=nexus._clone_frame_acl_configuration(
                frame_acl_configuration,
                reason="test_command_projection_clone",
            ),
            compiled_access_surface=nexus._clone_compiled_access_surface(
                compiled_access_surface
            ),
            metadata={"surface": "command"},
        ),
        codegen_projection=CodegenProjection(
            frame_name=frame_name,
            frame_descriptor=descriptor,
            frame_acl_configuration=nexus._clone_frame_acl_configuration(
                frame_acl_configuration,
                reason="test_codegen_projection_clone",
            ),
            compiled_access_surface=nexus._clone_compiled_access_surface(
                compiled_access_surface
            ),
            metadata={"surface": "codegen"},
        ),
        metadata={"source": "test_descriptor_backed_viewer"},
    )
    return FrameViewer(
        rift=ViewerProjectionRiftDouble({frame_name: projection_set}),
    )


def _replace_compiled_access_surface(
    viewer: FrameViewer,
    frame_name: str,
    *,
    command_frame_enabled: bool,
    allowed_kinds: Optional[Tuple[str, ...]] = None,
    visible_spell_keys: Optional[Tuple[Tuple[str, str], ...]] = None,
    visible_spell_index_ids: Optional[Tuple[str, ...]] = None,
    enabled_conduit_ids: Tuple[str, ...] = tuple(),
    enabled_spell_index_ids: Tuple[str, ...] = tuple(),
) -> None:
    """
    Replace one hosted compiled ACL surface with updated command-enablement data.

    Args:
        viewer:
            Hosted frame viewer whose compiled surface should be replaced.
        frame_name:
            Hosted frame name whose surface should be replaced.
        command_frame_enabled:
            Whether frame-level command access is enabled.
        allowed_kinds:
            Optional visible kind names for the frame.
        visible_spell_keys:
            Optional visible spell record keys for the frame.
        visible_spell_index_ids:
            Optional visible spell index ids for the frame.
        enabled_conduit_ids:
            Command-enabled conduit ids for the frame.
        enabled_spell_index_ids:
            Command-enabled spell index ids for the frame.

    Returns:
        None.
    """
    compiled_access_surface = viewer._get_required_compiled_access_surface(frame_name)
    replacement_surface = CompiledFrameACLAccessSurface(
        frame_name=compiled_access_surface.frame_name,
        configuration_id=compiled_access_surface.configuration_id,
        view_profile_name=compiled_access_surface.view_profile_name,
        view_profile_version=compiled_access_surface.view_profile_version,
        codegen_profile_name=compiled_access_surface.codegen_profile_name,
        codegen_profile_version=compiled_access_surface.codegen_profile_version,
        command_frame_enabled=command_frame_enabled,
        allowed_kinds=(
            allowed_kinds
            if allowed_kinds is not None
            else compiled_access_surface.allowed_kinds
        ),
        allowed_commands=compiled_access_surface.allowed_commands,
        frame_payload_fields=compiled_access_surface.frame_payload_fields,
        visible_conduit_ids=compiled_access_surface.visible_conduit_ids,
        visible_spell_keys=(
            visible_spell_keys
            if visible_spell_keys is not None
            else compiled_access_surface.visible_spell_keys
        ),
        visible_spell_index_ids=(
            visible_spell_index_ids
            if visible_spell_index_ids is not None
            else compiled_access_surface.visible_spell_index_ids
        ),
        enabled_conduit_ids=enabled_conduit_ids,
        enabled_spell_index_ids=enabled_spell_index_ids,
        conduit_payload_sections_by_id=(
            compiled_access_surface.conduit_payload_sections_by_id
        ),
        spell_payload_sections_by_key=(
            compiled_access_surface.spell_payload_sections_by_key
        ),
        metadata=compiled_access_surface.metadata,
    )
    projection_set = viewer._rift._get_required_frame_projection_set(frame_name)
    projection_set.view_projection._compiled_access_surface = replacement_surface
    projection_set.command_projection._compiled_access_surface = replacement_surface
    projection_set.codegen_projection._compiled_access_surface = replacement_surface


def _build_projection_set_from_viewer(
    viewer: FrameViewer,
    frame_name: str,
) -> FrameProjectionSet:
    """
    Build one projection set from a descriptor-backed viewer snapshot.

    Args:
        viewer:
            Source viewer.
        frame_name:
            Hosted frame name.

    Returns:
        FrameProjectionSet: Detached projection set for the frame.
    """
    frame_descriptor = viewer._get_required_frame_descriptor(frame_name)
    frame_acl_configuration = viewer._get_required_frame_acl_configuration(frame_name)
    compiled_access_surface = viewer._get_required_compiled_access_surface(frame_name)
    return FrameProjectionSet(
        frame_name=frame_name,
        view_projection=ViewProjection(
            frame_name=frame_name,
            frame_descriptor=frame_descriptor,
            frame_acl_configuration=Nexus._clone_frame_acl_configuration(
                frame_acl_configuration,
                reason="test_view_projection_clone",
            ),
            compiled_access_surface=Nexus._clone_compiled_access_surface(
                compiled_access_surface
            ),
            metadata={"surface": "view"},
        ),
        command_projection=CommandProjection(
            frame_name=frame_name,
            frame_descriptor=frame_descriptor,
            frame_acl_configuration=Nexus._clone_frame_acl_configuration(
                frame_acl_configuration,
                reason="test_command_projection_clone",
            ),
            compiled_access_surface=Nexus._clone_compiled_access_surface(
                compiled_access_surface
            ),
            metadata={"surface": "command"},
        ),
        codegen_projection=CodegenProjection(
            frame_name=frame_name,
            frame_descriptor=frame_descriptor,
            frame_acl_configuration=Nexus._clone_frame_acl_configuration(
                frame_acl_configuration,
                reason="test_codegen_projection_clone",
            ),
            compiled_access_surface=Nexus._clone_compiled_access_surface(
                compiled_access_surface
            ),
            metadata={"surface": "codegen"},
        ),
        metadata={
            "source": "test_viewer_clone",
            "selected_contract_names": {
                "view": frame_name,
                "command": frame_name,
                "codegen": frame_name,
            },
        },
    )


def _attach_projection_backed_viewer(space: RiftSpace, viewer: FrameViewer) -> None:
    """
    Seed projection sets from a test viewer, then sync the room-owned viewer.

    Args:
        space:
            Target room.
        viewer:
            Source viewer.

    Returns:
        None.
    """
    detached_rift = space.command_system._rift
    detached_rift._apply_projection_sets(
        {
            frame_name: _build_projection_set_from_viewer(viewer, frame_name)
            for frame_name in viewer.list_frame_names()
        }
    )
    viewer.cleanup()


def _make_detached_rift_projection_owner() -> object:
    class _DetachedRiftProjectionOwner:
        def __init__(self) -> None:
            self._projection_sets_by_frame_name = {}
            self._id = "detached-rift"
            self._codegen_projections_by_frame_name = {}
            # A live Rift owns one gate, and every viewer read takes its ticket on it (GitHub #274, step 3).
            self._rift_gate = RiftGate()
            # A live Rift carries its frozen configuration; the codegen namespace builder reads the room's
            # output-capture settings from it on every request (GitHub #337, task 2).
            self.configuration = RiftConfiguration().with_defaults().finalize()

        @property
        def rift_gate(self) -> RiftGate:
            return self._rift_gate

        def _apply_projection_sets(
                self,
                projection_sets_by_frame_name,
                *,
                merge: bool = False,
        ) -> None:
            if merge:
                merged_projection_sets_by_frame_name = dict(
                    self._projection_sets_by_frame_name
                )
                for frame_name, projection_set in projection_sets_by_frame_name.items():
                    current_projection_set = merged_projection_sets_by_frame_name.get(
                        frame_name
                    )
                    if (
                            current_projection_set is not None
                            and current_projection_set is not projection_set
                    ):
                        current_projection_set.cleanup()
                    merged_projection_sets_by_frame_name[frame_name] = projection_set
                self._projection_sets_by_frame_name = (
                    merged_projection_sets_by_frame_name
                )
                return
            for projection_set in self._projection_sets_by_frame_name.values():
                projection_set.cleanup()
            self._projection_sets_by_frame_name = dict(projection_sets_by_frame_name)

        def _get_required_command_projection(self, frame_name: str):
            return self._projection_sets_by_frame_name[frame_name].command_projection

        def _get_required_frame_projection_set(self, frame_name: str):
            return self._projection_sets_by_frame_name[frame_name]

        def _get_required_view_projection(self, frame_name: str):
            return self._projection_sets_by_frame_name[frame_name].view_projection

        def _get_required_codegen_projection(self, frame_name: str):
            return self._codegen_projections_by_frame_name[frame_name]

        def list_assigned_frame_names(self):
            return tuple(sorted(self._projection_sets_by_frame_name.keys()))

        def list_accessible_nexus_frame_names(self):
            return tuple()

        def list_accessible_non_nexus_frame_names(self):
            return tuple()

        def _get_default_runtime_frame_name(self):
            if len(self._projection_sets_by_frame_name) == 1:
                return next(iter(self._projection_sets_by_frame_name.keys()))
            return None

        def _build_frame_viewer_metadata(self):
            assigned_frame_names = self.list_assigned_frame_names()
            selected_contract_names_by_frame_name = {
                frame_name: {
                    "view": frame_name,
                    "command": frame_name,
                    "codegen": frame_name,
                }
                for frame_name in assigned_frame_names
            }
            return {
                "frame_count": len(assigned_frame_names),
                "available_view_count": len(assigned_frame_names),
                "rift_id": self._id,
                "frame_link_contract_ids_by_frame_name": {
                    frame_name: "{0}-contract".format(frame_name)
                    for frame_name in assigned_frame_names
                },
                "assigned_frame_names": assigned_frame_names,
                "selected_contract_names_by_frame_name": (
                    selected_contract_names_by_frame_name
                ),
            "acl_selection_by_frame_name": selected_contract_names_by_frame_name,
            "contract_names_by_frame_name": selected_contract_names_by_frame_name,
        }

    return _DetachedRiftProjectionOwner()


def _build_codegen_projection(
        frame_name: str,
        *,
        codegen_profile_name: str = "safe",
        precision_profile_name: Optional[str] = None,
) -> CodegenProjection:
    """
    Build one detached codegen projection for the selected profile.

    Args:
        frame_name:
            Target frame name.
        codegen_profile_name:
            Reusable codegen profile name.
        precision_profile_name:
            Optional reusable precision profile name.

    Returns:
        CodegenProjection: Detached codegen projection.
    """
    _seed_frame_descriptor(frame_name)
    descriptor = Nexus()._get_required_frame_descriptor(frame_name)
    configuration = FrameACLConfiguration.create_new_from_acl_configuration(
        FrameACLConfiguration.create_default(frame_name),
        reason="test_codegen_projection",
    )
    profile_builder = Nexus()._frame_acl_manager.frame_acl_profile_builder
    base_profile = profile_builder.get_required_codegen_profile(codegen_profile_name)
    precision_profile = (
        profile_builder.get_required_codegen_precision_profile(
            precision_profile_name
        )
        if precision_profile_name is not None
        else None
    )
    configuration.set_codegen_configuration(
        configuration.codegen_configuration.from_profile(
            base_profile,
            precision_profile=precision_profile,
        )
    )
    compiler = FrameACLCompiler(profile_builder)
    compiled_access_surface = compiler.compile_frame_access_surface(
        descriptor,
        configuration,
    )
    return CodegenProjection(
        frame_name=frame_name,
        frame_descriptor=descriptor,
        frame_acl_configuration=Nexus._clone_frame_acl_configuration(
            configuration,
            reason="test_codegen_projection_clone",
        ),
        compiled_access_surface=Nexus._clone_compiled_access_surface(
            compiled_access_surface
        ),
        metadata={"surface": "codegen"},
    )


def test_nexus_is_singleton() -> None:
    """
    Verify `Nexus` enforces the singleton contract.

    Returns:
        None.
    """
    first = Nexus()
    second = Nexus()

    assert first is second


def test_nexus_cold_start_requires_aether_and_does_not_publish_singleton() -> None:
    """
    Verify a cold Nexus bootstrap fails without `Aether` and leaves no
    half-published singleton behind.

    Returns:
        None.
    """
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()

    with pytest.raises(ValueError, match="There is no live Nexus"):
        Nexus()

    assert Nexus._instance is None
    assert Nexus._initialized is False

    aether = Aether()
    nexus = Nexus()

    assert aether._nexus is nexus
    assert Nexus._instance is nexus
    assert Nexus._initialized is True


def test_a_spellbook_after_nexus_cleanup_did_not_say_what_had_happened() -> None:
    """
    Whoever ends Nexus on its own breaks the program, and the next Spellbook says so (0.2.8353, GitHub #504).

    The error named only an Aether that was missing, although there was one. Now it names the call that did it, and
    the two that help.
    """
    Aether().nexus.cleanup()

    with pytest.raises(ValueError) as raised:
        Spellbook(aetheric_frame="ops")

    message = str(raised.value)
    assert "nexus.cleanup()" in message
    assert "nexus.deactivate()" in message
    assert "Aether().cleanup()" in message


def test_nexus_uses_registered_channel_logger_provider() -> None:
    """
    Verify Nexus resolves its default logger through the hosted provider.

    Returns:
        None.
    """
    created_for = []

    def resolver(*, registrant: object, groups=None, system_groups=None, props=None, channels=None) -> logging.Logger:
        """
        Provide a stable stdlib logger and record the requesting object.

        Args:
            registrant:
                Object requesting a logger.

        Returns:
            logging.Logger: Logger instance for the registrant.
        """
        created_for.append(registrant)
        return logging.getLogger("nexus-provider.{0}".format(registrant.__class__.__name__))

    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem().register_channel_logger_resolver(resolver)
    _bind_target_frame_configuration(
        "default",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    aether = _activate_aether_channel_logger_policy(
        resolver=resolver,
        refresh_hosted_nexus_logger=True,
    )
    nexus = aether._nexus

    assert aether._nexus is nexus
    assert any(isinstance(obj, Nexus) for obj in created_for)
    assert nexus._logger is not None
    assert nexus._logger._logger is not None


def test_nexus_default_logger_metadata_is_rich_and_stable() -> None:
    """
    Verify the default Nexus logger resolver receives the expected stable
    metadata.

    Returns:
        None.
    """
    captured_args = []

    def resolver(*, registrant: object, groups=None, system_groups=None, props=None, channels=None) -> logging.Logger:
        """
        Capture the logger metadata requested by Nexus.

        Args:
            registrant:
                Object requesting a logger.
            groups:
                Requested logger groups.
            system_groups:
                Requested logger system groups.
            props:
                Requested logger properties.
            channels:
                Requested logger channels.

        Returns:
            logging.Logger: Stable stdlib logger for the request.
        """
        captured_args.append(
            {
                "registrant": registrant,
                "groups": groups,
                "system_groups": system_groups,
                "props": props,
                "channels": channels,
            }
        )
        return logging.getLogger("nexus-provider.metadata")

    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    _bind_target_frame_configuration(
        "default",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    aether = _activate_aether_channel_logger_policy(
        resolver=resolver,
        refresh_hosted_nexus_logger=True,
    )
    nexus = aether._nexus
    nexus_calls = [
        captured_call
        for captured_call in captured_args
        if captured_call["registrant"] is nexus
    ]

    assert len(nexus_calls) == 1
    assert nexus_calls[0]["groups"] == ["nexus", "lifecycle", "registry"]
    assert nexus_calls[0]["system_groups"] == ["nexus", "aether", "rift"]
    assert nexus_calls[0]["channels"] == "system"
    assert nexus_calls[0]["props"] == {
        "component": "nexus",
        "component_id": nexus.id,
        "singleton": True,
    }


def test_nexus_explicit_logger_override_is_used() -> None:
    """
    Verify an explicit Nexus logger override replaces the provider default.

    Returns:
        None.
    """
    explicit_logger = logging.getLogger("nexus-explicit")

    Aether()
    nexus = Nexus(logger=explicit_logger)

    assert nexus._logger._logger is explicit_logger


def test_nexus_starts_unconfigured_and_disabled() -> None:
    """
    Verify Nexus starts unconfigured and disabled.

    Returns:
        None.
    """
    nexus = Nexus()

    assert nexus.is_configured is False
    assert nexus.is_activated is False
    with pytest.raises(RuntimeError, match="not configured"):
        _ = nexus.configuration


def test_create_rift_requires_enabled_nexus() -> None:
    """
    Verify Rift creation is blocked while Nexus is disabled.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    nexus.activate(configuration)
    nexus.deactivate()

    with pytest.raises(RuntimeError, match="disabled"):
        nexus.create_rift(rift_name="alpha")


def test_create_rift_requires_creation_permission() -> None:
    """
    Verify enabling Nexus alone does not open Rift creation.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(False)
    nexus.activate(configuration)

    with pytest.raises(ValueError, match="creation is disabled"):
        nexus.create_rift(rift_name="alpha")


def test_create_rift_registers_live_rift_after_enable() -> None:
    """
    Verify an enabled Nexus can create and register a live Rift.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    rift = nexus.create_rift(rift_name="alpha")

    assert nexus.has_rift(rift.id) is True
    assert rift.is_registered is True
    assert rift.is_active is True
    assert rift.list_assigned_frame_names() == tuple()
    assert isinstance(rift.space, StaticRiftSpace)
    assert nexus.get_rift(rift.id) is rift
    assert nexus.get_rift_by_name("alpha") is rift
    assert nexus.list_rift_ids() == [rift.id]
    assert nexus.get_rift_gate(rift.id) is rift.rift_gate

    rift_id = rift.id
    nexus.remove_rift(rift_id)
    assert nexus.has_rift(rift_id) is False
    assert nexus.get_rift_gate(rift_id) is None


def test_nexus_rift_gate_controls_delegate_to_registered_gate() -> None:
    nexus = _create_enabled_nexus()
    rift = nexus.create_rift(rift_name="alpha")

    nexus.disable_rift_gate(rift.id)
    assert rift.rift_gate.enabled is False

    nexus.enable_rift_gate(rift.id)
    assert rift.rift_gate.enabled is True

    nexus.disable_all_rift_gates()
    assert rift.rift_gate.enabled is False

    nexus.enable_all_rift_gates()
    assert rift.rift_gate.enabled is True

    nexus.set_rift_gate_entry_mode(rift.id, "raise")
    assert rift.rift_gate.entry_mode == "raise"

    nexus.set_all_rift_gate_entry_mode("wait")
    assert rift.rift_gate.entry_mode == "wait"


def test_nexus_refresh_rift_projection_sets_for_frame_uses_configured_gate_barrier(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_projection_refresh_gate(True)
    configuration.with_projection_refresh_gate_timeout_seconds(9.5)
    configuration.with_projection_refresh_gate_poll_interval_seconds(0.25)
    nexus.activate(configuration)

    calls = []
    impacted_rift = SimpleNamespace(
        id="rift-1",
        list_assigned_frame_names=lambda: ("ops",),
        cleanup=lambda: None,
        refresh_runtime_projections=lambda *, frame_names=None: calls.append(
            ("refresh", "rift-1", frame_names)
        ),
    )
    unimpacted_rift = SimpleNamespace(
        id="rift-2",
        list_assigned_frame_names=lambda: ("finance",),
        cleanup=lambda: None,
        refresh_runtime_projections=lambda *, frame_names=None: calls.append(
            ("refresh", "rift-2", frame_names)
        ),
    )
    nexus._rifts_by_id = {
        "rift-1": impacted_rift,
        "rift-2": unimpacted_rift,
    }
    monkeypatch.setattr(
        Nexus,
        "disable_rift_gate",
        lambda self, rift_id: calls.append(("disable", rift_id)),
    )
    monkeypatch.setattr(
        Nexus,
        "enable_rift_gate",
        lambda self, rift_id: calls.append(("enable", rift_id)),
    )
    monkeypatch.setattr(
        Nexus,
        "_wait_until_rift_gate_is_idle",
        lambda self, rift_id, *, timeout, interval: calls.append(
            ("wait", rift_id, timeout, interval)
        ),
    )

    nexus._refresh_rift_projection_sets_for_frames(("ops",))

    assert calls == [
        ("disable", "rift-1"),
        ("wait", "rift-1", 9.5, 0.25),
        ("refresh", "rift-1", ("ops",)),
        ("enable", "rift-1"),
    ]


def test_nexus_refresh_rift_projection_sets_for_frame_can_skip_gate_barrier(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_projection_refresh_gate(False)
    nexus.activate(configuration)

    calls = []
    impacted_rift = SimpleNamespace(
        id="rift-1",
        list_assigned_frame_names=lambda: ("ops",),
        cleanup=lambda: None,
        refresh_runtime_projections=lambda *, frame_names=None: calls.append(
            ("refresh", "rift-1", frame_names)
        ),
    )
    nexus._rifts_by_id = {
        "rift-1": impacted_rift,
    }
    monkeypatch.setattr(
        Nexus,
        "disable_rift_gate",
        lambda self, rift_id: calls.append(("disable", rift_id)),
    )
    monkeypatch.setattr(
        Nexus,
        "enable_rift_gate",
        lambda self, rift_id: calls.append(("enable", rift_id)),
    )
    monkeypatch.setattr(
        Nexus,
        "_wait_until_rift_gate_is_idle",
        lambda self, rift_id, *, timeout, interval: calls.append(
            ("wait", rift_id, timeout, interval)
        ),
    )

    nexus._refresh_rift_projection_sets_for_frames(("ops",))

    assert calls == [
        ("refresh", "rift-1", ("ops",)),
    ]


def test_nexus_refresh_rift_projection_sets_for_frames_batches_overlapping_rifts(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_projection_refresh_gate(True)
    configuration.with_projection_refresh_gate_timeout_seconds(7.0)
    configuration.with_projection_refresh_gate_poll_interval_seconds(0.5)
    nexus.activate(configuration)

    calls = []
    first_impacted_rift = SimpleNamespace(
        id="rift-1",
        list_assigned_frame_names=lambda: ("ops", "finance"),
        cleanup=lambda: None,
        refresh_runtime_projections=lambda *, frame_names=None: calls.append(
            ("refresh", "rift-1", frame_names)
        ),
    )
    second_impacted_rift = SimpleNamespace(
        id="rift-2",
        list_assigned_frame_names=lambda: ("finance",),
        cleanup=lambda: None,
        refresh_runtime_projections=lambda *, frame_names=None: calls.append(
            ("refresh", "rift-2", frame_names)
        ),
    )
    unimpacted_rift = SimpleNamespace(
        id="rift-3",
        list_assigned_frame_names=lambda: ("billing",),
        cleanup=lambda: None,
        refresh_runtime_projections=lambda *, frame_names=None: calls.append(
            ("refresh", "rift-3", frame_names)
        ),
    )
    nexus._rifts_by_id = {
        "rift-1": first_impacted_rift,
        "rift-2": second_impacted_rift,
        "rift-3": unimpacted_rift,
    }
    monkeypatch.setattr(
        Nexus,
        "disable_rift_gate",
        lambda self, rift_id: calls.append(("disable", rift_id)),
    )
    monkeypatch.setattr(
        Nexus,
        "enable_rift_gate",
        lambda self, rift_id: calls.append(("enable", rift_id)),
    )
    monkeypatch.setattr(
        Nexus,
        "_wait_until_rift_gate_is_idle",
        lambda self, rift_id, *, timeout, interval: calls.append(
            ("wait", rift_id, timeout, interval)
        ),
    )

    nexus._refresh_rift_projection_sets_for_frames(("ops", "finance", "ops"))

    assert calls == [
        ("disable", "rift-1"),
        ("disable", "rift-2"),
        ("wait", "rift-1", 7.0, 0.5),
        ("wait", "rift-2", 7.0, 0.5),
        ("refresh", "rift-1", ("ops", "finance")),
        ("refresh", "rift-2", ("finance",)),
        ("enable", "rift-1"),
        ("enable", "rift-2"),
    ]


def test_nexus_on_frame_acl_changed_delegates_to_batch_refresh(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    nexus = Nexus()
    calls = []
    monkeypatch.setattr(
        Nexus,
        "_refresh_rift_projection_sets_for_frames",
        lambda self, frame_names: calls.append(tuple(frame_names)),
    )

    nexus._on_frame_acl_changed("ops")

    assert calls == [("ops",)]


def test_create_rift_uses_registered_channel_logger_provider() -> None:
    """
    Verify Rift resolves its default logger through the hosted provider.

    Returns:
        None.
    """
    created_for = []

    def resolver(*, registrant: object, groups=None, system_groups=None, props=None, channels=None) -> logging.Logger:
        """
        Provide a stable stdlib logger and record the requesting object.

        Args:
            registrant:
                Object requesting a logger.

        Returns:
            logging.Logger: Logger instance for the registrant.
        """
        created_for.append(registrant)
        return logging.getLogger("rift-provider.{0}".format(registrant.__class__.__name__))

    _activate_aether_channel_logger_policy(resolver=resolver)
    nexus = _create_enabled_nexus()
    rift = nexus.create_rift(rift_name="alpha")

    assert any(isinstance(obj, Rift) for obj in created_for)
    assert rift._logger is not None
    assert rift._logger._logger is not None


def test_create_rift_explicit_logger_override_is_used() -> None:
    """
    Verify an explicit Rift logger override is preserved on creation.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    explicit_logger = logging.getLogger("rift-explicit")

    rift = nexus.create_rift(rift_name="alpha", logger=explicit_logger)

    assert rift._logger._logger is explicit_logger


def test_unnamed_rifts_receive_deterministic_default_names() -> None:
    """
    Verify unnamed Rifts receive deterministic Nexus-owned default names.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()

    first = nexus.create_rift()
    second = nexus.create_rift()

    assert first.rift_name == "nexus_rift_1"
    assert second.rift_name == "nexus_rift_2"


def test_default_rift_name_allocator_skips_existing_names() -> None:
    """
    Verify the default Rift-name allocator skips already-registered names and
    advances the stored incrementer.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    nexus._rift_ids_by_name["nexus_rift_1"] = "rift-occupied-1"
    nexus._rift_ids_by_name["nexus_rift_2"] = "rift-occupied-2"
    nexus._next_default_rift_number = 1

    allocated_name = nexus._allocate_default_rift_name()

    assert allocated_name == "nexus_rift_3"
    assert nexus._next_default_rift_number == 4


def test_default_rift_name_allocator_fails_when_bounded_probe_is_exhausted() -> None:
    """
    Verify the default Rift-name allocator fails fast instead of looping
    forever when the bounded probe cannot find a free name.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()

    class AlwaysTakenNameMap(dict):
        """
        Force the allocator down the bounded failure path for unit coverage.
        """

        def __contains__(self, key) -> bool:
            return True

    nexus._rift_ids_by_name = AlwaysTakenNameMap({"nexus_rift_1": "rift-1"})
    nexus._next_default_rift_number = 1

    with pytest.raises(RuntimeError, match="Failed to allocate a deterministic default Rift name"):
        nexus._allocate_default_rift_name()


def test_create_rift_consumes_configuration_after_success() -> None:
    """
    Verify a `RiftConfiguration` is single-use and cannot be reused after
    successful Rift creation.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    configuration = nexus.create_rift_configuration()
    rift = nexus.create_rift(configuration=configuration, rift_name="alpha")

    assert configuration.consumed is True
    assert rift.configuration is configuration

    with pytest.raises(ValueError, match="already been consumed"):
        nexus.create_rift(configuration=configuration, rift_name="beta")


def test_create_rift_configuration_uses_nexus_defaults() -> None:
    """
    Verify per-Rift configuration derives from the installed Nexus defaults.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    nexus.activate(configuration)
    config = nexus.create_rift_configuration()

    assert config.get_property("space_type") == RiftSpaceType.static
    assert config.get_property("space_name") is None
    assert config.get_property("auto_activate_on_program") is True
    assert config.get_property("validation_mode") is not None


def test_create_rift_configuration_can_clone_registered_profile() -> None:
    """
    Verify Nexus can register a named profile template and return fresh cloned
    `RiftConfiguration` objects from it.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    nexus.activate(configuration)

    profile = nexus.create_rift_configuration()
    profile.with_space_type(RiftSpaceType.codegen)
    profile.with_space_name("ops-room")
    nexus.register_rift_profile("ops_profile", profile)

    profiled_configuration = nexus.create_rift_configuration(profile_name="ops_profile")
    second_profiled_configuration = nexus.create_rift_configuration(profile_name="ops_profile")

    assert profiled_configuration is not second_profiled_configuration
    assert profiled_configuration.get_property("space_type") == RiftSpaceType.codegen
    assert profiled_configuration.get_property("space_name") == "ops-room"
    assert profiled_configuration.consumed is False
    assert second_profiled_configuration.consumed is False


def test_register_rift_profile_replaces_existing_template_and_cleans_old_clone() -> None:
    """
    Verify replacing a Rift profile cleans the displaced stored template.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    nexus.activate(configuration)

    first_profile = nexus.create_rift_configuration().with_space_name("ops-room")
    second_profile = nexus.create_rift_configuration().with_space_name("finance-room")

    nexus.register_rift_profile("ops_profile", first_profile)
    first_stored_template = nexus._rift_profiles_by_name["ops_profile"]
    nexus.register_rift_profile("ops_profile", second_profile)

    second_stored_template = nexus._rift_profiles_by_name["ops_profile"]

    assert first_stored_template.cleaned is True
    assert second_stored_template is not second_profile
    assert second_stored_template.get_property("space_name") == "finance-room"
    assert second_stored_template.frozen is True


def test_create_rift_programs_primary_space_from_space_type() -> None:
    """
    Verify Rift creation programs one primary space from the chosen space type.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    static_rift = nexus.create_rift(rift_name="alpha")
    capability_configuration = nexus.create_rift_configuration().with_space_type(
        RiftSpaceType.capability
    )
    capability_rift = nexus.create_rift(
        configuration=capability_configuration,
        rift_name="gamma",
    )
    codegen_configuration = nexus.create_rift_configuration().with_space_type(
        RiftSpaceType.codegen
    )
    codegen_rift = nexus.create_rift(
        configuration=codegen_configuration,
        rift_name="beta",
    )

    assert isinstance(static_rift.space, StaticRiftSpace)
    assert isinstance(capability_rift.space, CapabilityRiftSpace)
    assert isinstance(codegen_rift.space, CodegenRiftSpace)


def test_rift_space_starts_with_durable_room_owned_viewer_asset() -> None:
    """
    Verify a RiftSpace starts with one durable room-owned viewer asset.

    Returns:
        None.
    """
    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    assert isinstance(space.frame_viewer, FrameViewer)
    assert space.frame_viewer.count_frames() == 0


def test_rift_space_owns_workstation_canvas() -> None:
    """
    Verify a RiftSpace owns a live workstation canvas.

    Returns:
        None.
    """
    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    assert space.workstation.owner_space_id == space.space_id
    assert space.workstation.describe_bindings() == {
        "objects": [],
        "attributes": [],
        "methods": [],
        "target_name": [],
        "target_store": [],
    }


def test_workstation_can_bind_select_release_and_describe() -> None:
    """
    Verify the workstation stores bindings, tracks targets, and releases bindings.

    Returns:
        None.
    """
    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    workstation = space.workstation
    marker = object()

    workstation.bind_object("client", marker)
    workstation.bind_attribute("status", "ready")
    workstation.bind_method("runner", lambda: "ok")
    workstation.set_target("client", store="objects")

    assert workstation.get("client", store="objects") is marker
    assert workstation.get_target() is marker
    assert workstation.describe_bindings() == {
        "objects": ["client"],
        "attributes": ["status"],
        "methods": ["runner"],
        "target_name": ["client"],
        "target_store": ["objects"],
    }

    released = workstation.release("client", store="objects")

    assert released is marker
    assert workstation.describe_bindings() == {
        "objects": [],
        "attributes": ["status"],
        "methods": ["runner"],
        "target_name": [],
        "target_store": [],
    }


def test_workstation_call_target_can_bind_return_value() -> None:
    """
    Verify the workstation can call the active target and bind the result.

    Returns:
        None.
    """
    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    workstation = space.workstation

    workstation.bind_method("builder", lambda prefix: {"value": prefix})
    workstation.set_target("builder", store="methods")

    result = workstation.call_target(
        "ops",
        bind_as_name="payload",
        bind_as_store="attributes",
    )

    assert result == {"value": "ops"}
    assert workstation.get("payload", store="attributes") == {"value": "ops"}


def test_workstation_explicit_strong_binding_keeps_object_alive() -> None:
    """
    Verify explicit strong binding keeps one object alive even after local references are dropped.

    Returns:
        None.
    """
    class _Target:
        pass

    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main", space_kind="static")
    workstation = space.workstation
    target = _Target()
    target_ref = weakref.ref(target)

    workstation.bind_object("client", target, weak_ref=False)
    del target
    gc.collect()

    assert target_ref() is not None
    assert workstation.get("client", store="objects") is target_ref()


def test_workstation_explicit_weak_binding_releases_object_after_collection() -> None:
    """
    Verify explicit weak binding does not keep one object alive after local references are dropped.

    Returns:
        None.
    """
    class _Target:
        pass

    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main", space_kind="capability")
    workstation = space.workstation
    target = _Target()
    target_ref = weakref.ref(target)

    workstation.bind_object("client", target, weak_ref=True)
    del target
    gc.collect()

    assert target_ref() is None
    with pytest.raises(ValueError, match="was not found"):
        workstation.get("client", store="objects")


def test_workstation_static_room_defaults_none_to_weak_binding() -> None:
    """
    Verify `weak_ref=None` resolves to weak binding in static rooms.

    Returns:
        None.
    """
    class _Target:
        pass

    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main", space_kind="static")
    workstation = space.workstation
    target = _Target()
    target_ref = weakref.ref(target)

    workstation.bind_object("client", target)
    del target
    gc.collect()

    assert target_ref() is None
    with pytest.raises(ValueError, match="was not found"):
        workstation.get("client", store="objects")


def test_workstation_capability_room_defaults_none_to_strong_binding() -> None:
    """
    Verify `weak_ref=None` resolves to strong binding in capability rooms.

    Returns:
        None.
    """
    class _Target:
        pass

    space = RiftSpace(rift=_make_detached_rift_projection_owner(), 
        owner_rift_id="rift-1",
        space_name="main",
        space_kind="capability",
    )
    workstation = space.workstation
    target = _Target()
    target_ref = weakref.ref(target)

    workstation.bind_object("client", target)
    del target
    gc.collect()

    assert target_ref() is not None
    assert workstation.get("client", store="objects") is target_ref()


def test_workstation_weak_binding_raises_for_non_weakrefable_value() -> None:
    """
    Verify explicit weak binding fails fast for values that cannot be weak-referenced.

    Returns:
        None.
    """
    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main", space_kind="static")

    with pytest.raises(TypeError, match="support weak references"):
        space.workstation.bind_attribute("count", 3, weak_ref=True)


def test_rift_space_emits_weak_binding_collection_events_to_callbacks() -> None:
    """
    Verify weak binding collection publishes one room-local event.

    Returns:
        None.
    """
    class _Target:
        pass

    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main", space_kind="static")
    received_events = []
    space.event_system.register_event_callback(lambda event: received_events.append(event))
    workstation = space.workstation
    target = _Target()

    workstation.bind_object("client", target, weak_ref=True)
    del target
    gc.collect()

    assert len(received_events) == 1
    assert received_events[0].event_type == "binding_collected"
    assert received_events[0].payload["binding_name"] == "client"
    assert received_events[0].payload["binding_store"] == "objects"
    assert received_events[0].space_id == space.space_id
    assert received_events[0].space_kind == "static"


def test_rift_space_can_register_and_unregister_event_callbacks() -> None:
    """
    Verify the room-local event system can register and unregister callbacks.

    Returns:
        None.
    """
    class _Target:
        pass

    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main", space_kind="static")
    received_events = []
    subscription_id = space.event_system.register_event_callback(
        lambda event: received_events.append(event)
    )
    target = _Target()
    space.workstation.bind_object("client", target, weak_ref=True)
    del target
    gc.collect()

    assert len(received_events) == 1
    assert received_events[0].event_type == "binding_collected"

    space.event_system.unregister_event_callback(subscription_id)
    space.event_system.create_and_emit_event("manual", payload={"kind": "ignored"})
    assert len(received_events) == 1


def test_capability_command_action_hooks_fire_pre_and_post() -> None:
    """
    Verify capability command actions fire room-local pre and post hooks.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    received_calls = []
    space.register_category_pre_hook(
        "command",
        lambda: received_calls.append("category-pre"),
    )
    space.register_action_pre_hook(
        "command",
        "list_supported_command_methods",
        lambda: received_calls.append("action-pre"),
    )
    space.register_action_post_hook(
        "command",
        "list_supported_command_methods",
        lambda: received_calls.append("action-post"),
    )
    space.register_category_post_hook(
        "command",
        lambda: received_calls.append("category-post"),
    )

    supported_methods = space.command_system.list_supported_command_methods()

    assert len(supported_methods) > 0
    assert received_calls == [
        "category-pre",
        "action-pre",
        "action-post",
        "category-post",
    ]


def test_static_command_action_hooks_fire_pre_and_post() -> None:
    """
    Verify static command actions fire room-local pre and post hooks.

    Returns:
        None.
    """
    space = StaticRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    received_calls = []
    space.register_category_pre_hook(
        "command",
        lambda: received_calls.append("category-pre"),
    )
    space.register_action_pre_hook(
        "command",
        "list_supported_command_methods",
        lambda: received_calls.append("action-pre"),
    )
    space.register_action_post_hook(
        "command",
        "list_supported_command_methods",
        lambda: received_calls.append("action-post"),
    )
    space.register_category_post_hook(
        "command",
        lambda: received_calls.append("category-post"),
    )

    supported_methods = space.command_system.list_supported_command_methods()

    assert len(supported_methods) > 0
    assert received_calls == [
        "category-pre",
        "action-pre",
        "action-post",
        "category-post",
    ]


def test_codegen_action_hooks_use_codegen_category_not_command_category() -> None:
    """
    Verify codegen actions fire only the codegen-category hooks.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    command_calls = []
    codegen_calls = []
    space.register_category_pre_hook(
        "command",
        lambda: command_calls.append("category-pre"),
    )
    space.register_category_post_hook(
        "command",
        lambda: command_calls.append("category-post"),
    )
    space.register_action_pre_hook(
        "command",
        "validate_codegen",
        lambda: command_calls.append("action-pre"),
    )
    space.register_action_post_hook(
        "command",
        "validate_codegen",
        lambda: command_calls.append("action-post"),
    )
    space.register_category_pre_hook(
        "codegen",
        lambda: codegen_calls.append("category-pre"),
    )
    space.register_category_post_hook(
        "codegen",
        lambda: codegen_calls.append("category-post"),
    )
    space.register_action_pre_hook(
        "codegen",
        "validate_codegen",
        lambda: codegen_calls.append("action-pre"),
    )
    space.register_action_post_hook(
        "codegen",
        "validate_codegen",
        lambda: codegen_calls.append("action-post"),
    )

    result = space.command_system.validate_codegen(
        "result = 1",
        frame_name="ops",
    )

    assert result["reason"] == "codegen_validation_accepted"
    assert command_calls == []
    assert codegen_calls == [
        "category-pre",
        "action-pre",
        "action-post",
        "category-post",
    ]


def test_viewer_action_hooks_fire_once_for_nested_top_level_viewer_call() -> None:
    """
    Verify nested viewer helper calls do not double-fire one top-level hook.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    received_calls = []
    space.register_category_pre_hook(
        "viewer",
        lambda: received_calls.append("category-pre"),
    )
    space.register_action_pre_hook(
        "viewer",
        "count_frames",
        lambda: received_calls.append("action-pre"),
    )
    space.register_action_post_hook(
        "viewer",
        "count_frames",
        lambda: received_calls.append("action-post"),
    )
    space.register_category_post_hook(
        "viewer",
        lambda: received_calls.append("category-post"),
    )

    frame_count = space.frame_viewer.count_frames()

    assert frame_count == 0
    assert received_calls == [
        "category-pre",
        "action-pre",
        "action-post",
        "category-post",
    ]


def test_viewer_action_hooks_fire_for_direct_helper_call() -> None:
    """
    Verify direct helper calls also enter the viewer hook boundary.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    view_multiframe = space.frame_viewer.get_view_multiframe()
    received_calls = []
    space.register_category_pre_hook(
        "viewer",
        lambda: received_calls.append("category-pre"),
    )
    space.register_action_pre_hook(
        "viewer",
        "count_frames",
        lambda: received_calls.append("action-pre"),
    )
    space.register_action_post_hook(
        "viewer",
        "count_frames",
        lambda: received_calls.append("action-post"),
    )
    space.register_category_post_hook(
        "viewer",
        lambda: received_calls.append("category-post"),
    )

    frame_count = view_multiframe.count_frames()

    assert frame_count == 0
    assert received_calls == [
        "category-pre",
        "action-pre",
        "action-post",
        "category-post",
    ]


def test_workstation_cleanup_target_calls_methods_then_clears_target() -> None:
    """
    Verify cleanup_target calls the requested cleanup methods then clears target selection.

    Returns:
        None.
    """
    class _Disposable:
        def __init__(self) -> None:
            self.calls = []

        def stop(self) -> None:
            self.calls.append("stop")

        def cleanup(self) -> None:
            self.calls.append("cleanup")

    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    workstation = space.workstation
    disposable = _Disposable()

    workstation.bind_object("job", disposable)
    workstation.set_target("job", store="objects")
    workstation.cleanup_target("stop", "cleanup")

    assert disposable.calls == ["stop", "cleanup"]
    assert workstation.describe_bindings()["target_name"] == []


def test_workstation_and_space_cleanup_are_integrated() -> None:
    """
    Verify RiftSpace cleanup cascades into the owned workstation.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    workstation = space.workstation
    command_system = space.command_system
    workstation.bind_attribute("status", "ready")

    space.cleanup()

    assert workstation.cleaned is True
    assert command_system.cleaned is True


def test_rift_space_owns_command_system() -> None:
    """
    Verify a RiftSpace owns a live command system.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    assert space.command_system.owner_space_id == space.space_id


def test_base_rift_space_composes_generic_command_system() -> None:
    """
    Verify the base room composes the shared generic command system.

    Returns:
        None.
    """
    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    assert isinstance(space.command_system, CommandSystem)
    assert not isinstance(space.command_system, StaticCommandSystem)
    assert not isinstance(space.command_system, CapabilityCommandSystem)
    assert not isinstance(space.command_system, CodegenCommandSystem)


def test_static_rift_space_composes_static_command_system() -> None:
    """
    Verify static rooms compose the static command system variant.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    assert isinstance(space.command_system, StaticCommandSystem)


def test_capability_rift_space_composes_capability_command_system() -> None:
    """
    Verify capability rooms compose the capability command system variant.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    assert isinstance(space.command_system, CapabilityCommandSystem)


def test_codegen_rift_space_composes_codegen_command_system() -> None:
    """
    Verify codegen rooms compose the codegen command system variant.

    Returns:
        None.
    """
    space = CodegenRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    assert isinstance(space.command_system, CodegenCommandSystem)


def test_codegen_rift_space_owns_codegen_system() -> None:
    """
    Verify codegen rooms own the internal `CodegenSystem`.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    assert isinstance(space._codegen_system, CodegenSystem)
    assert isinstance(space._codegen_system._validator, CodegenValidator)
    assert isinstance(
        space._codegen_system._validation_reporter,
        CodegenValidationReporter,
    )
    assert isinstance(
        space._codegen_system._namespace_builder,
        CodegenNamespaceBuilder,
    )
    assert isinstance(space._codegen_system._compiler, CodegenCompiler)
    assert isinstance(space._codegen_system._executor, CodegenExecutor)


def test_codegen_command_system_preserves_base_commands_and_adds_codegen_placeholders() -> None:
    """
    Verify codegen rooms expose the selected helper surface and the codegen
    placeholder seams.

    Returns:
        None.
    """
    space = CodegenRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    supported_methods = space.command_system.list_supported_command_methods()

    assert "get_conduit_cloud" in supported_methods
    assert "get_conduit_by_id" in supported_methods
    assert "describe_spells_in_conduit" in supported_methods
    assert "execute_target_method" in supported_methods
    assert "link_frame" in supported_methods
    assert "get_nexus_frame" in supported_methods
    assert "validate_codegen" in supported_methods
    assert "execute_codegen" in supported_methods
    assert "get_spell_by_spell_id" not in supported_methods
    assert "get_resolution_state" not in supported_methods
    assert "snapshot_state" not in supported_methods


def test_all_room_viewers_expose_frame_navigation_name_queries() -> None:
    """
    Verify static, capability, and codegen rooms all expose the shared viewer
    frame-navigation name queries.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    static_space = StaticRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="static",
    )
    capability_space = CapabilityRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-2",
        space_name="capability",
    )
    codegen_space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-3",
        space_name="codegen",
    )

    for viewer in (
            static_space.frame_viewer,
            capability_space.frame_viewer,
            codegen_space.frame_viewer,
    ):
        assert viewer.list_linked_frame_names() == []
        assert viewer.list_nexus_frame_names() == []
        assert viewer.list_non_nexus_frame_names() == []


def test_codegen_command_system_lists_selected_runtime_helpers_only() -> None:
    """
    Verify codegen command discovery exposes the selected helper set, the
    codegen execution seams, the FULL research command family
    (discoverability law 2026-07-11: an agent asking the room "what can you
    do" must learn the research surface exists) and the two DevOps commands
    (GitHub #380), ahead of the help commands.

    Returns:
        None.
    """
    space = CodegenRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    supported_methods = space.command_system.list_supported_command_methods()

    expected_methods = (
        "link_frame",
        "get_nexus_frame",
        "get_conduit_cloud",
        "get_conduit_by_id",
        "get_conduit_by_name",
        "list_conduit_ids",
        "list_conduit_names",
        "count_conduits",
        "find_conduit_id_by_name",
        "list_clusters",
        "get_links",
        "get_contracted_conduits",
        "get_spell_in_contracts",
        "get_spells_in_contract_by_conduit_name",
        "describe_spells_in_conduit",
        "find_spell_id",
        "find_spell_key",
        "get_spell_permissions",
        "get_target_attribute",
        "get_target_method",
        "execute_target_method",
        "validate_codegen",
        "execute_codegen",
        "materialize_codegen",
        "research_walk",
        "research_history",
        "research_heads",
        "research_residency",
        "research_diff",
        "research_campaign_view",
        "research_recent",
        "research_create_lane",
        "research_attach",
        "research_detach",
        "research_join",
        "research_archive",
        "research_set_campaign",
        "research_clear_campaign",
        "research_source",
        "research_impact",
        "research_module_graph",
        "research_source_drift",
        "research_module",
        "research_part",
        "research_parts",
        "research_part_diff",
        "research_preview",
        "research_synthesize",
        "research_stage_ancestry",
        "research_clear_staged_ancestry",
        "research_group_register",
        "research_group_recompose",
        "research_group_view",
        "research_group_diff",
        "research_group_impact",
        "research_group_footprint",
        "research_group_drift",
        "research_group_history",
        "devops_list_incidents",
        "devops_validate_pending",
        "describe_commands",
        "describe_command",
    )

    assert supported_methods == expected_methods


def test_codegen_command_system_can_delegate_selected_runtime_helpers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify codegen can use the selected conduit/runtime helper subset.

    Contract:
        Named lookup returns the authorized conduit whose live name matches
        the published descriptor; the runtime double provides that same name.

    Returns:
        None.
    """
    space = CodegenRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
    )
    _attach_projection_backed_viewer(space, viewer)
    linked_conduit = object()
    contract_spell = object()
    contracted = [("peer", linked_conduit)]
    owner_conduit = SimpleNamespace(
        name="root",
        list_clusters=lambda: ["alpha"],
        get_links=lambda: [linked_conduit],
        get_contracted_conduits=lambda: contracted,
        get_spell_in_contracts=lambda spell_id: ("peer", contract_spell),
        get_spells_in_contract_by_conduit_name=lambda conduit_name: {
            "outbound": [("sha-1", contract_spell)]
        },
        describe_spells_in_conduit=lambda: [{"spell_id": "sha-1"}],
        find_spell_id=lambda spellframe, spell_name, binding_name: "sha-1",
        find_spell_key=lambda spellframe, spell_name, binding_name: "ops:sha-1",
        get_spell_permissions=lambda spell_id: Permissions.create.name,
    )
    conduit_cloud = object()
    monkeypatch.setattr(
        type(space.command_system),
        "_aether",
        SimpleNamespace(
            get_conduit_cloud=lambda frame_name: SimpleNamespace(
                get_clusters_for_conduit=lambda conduit_id: ["alpha"],
            ),
            _get_existing_frame=lambda frame_name: SimpleNamespace(
                _conduit_cloud=conduit_cloud,
            ),
            get_conduit_by_name=lambda conduit_name, frame_name: owner_conduit,
        ),
    )
    monkeypatch.setattr(
        type(space.command_system),
        "_get_conduit_by_id_locked",
        lambda self, conduit_id, *, frame_name=None: owner_conduit,
    )

    assert space.command_system.get_conduit_cloud(frame_name="ops") is conduit_cloud
    assert space.command_system.get_conduit_by_id(
        "ops-conduit",
        frame_name="ops",
    ) is owner_conduit
    assert space.command_system.get_conduit_by_name(
        "root",
        frame_name="ops",
    ) is owner_conduit
    assert space.command_system.list_clusters(
        "ops-conduit",
        frame_name="ops",
    ) == ("alpha",)
    assert space.command_system.get_links(
        "ops-conduit",
        frame_name="ops",
    ) == (linked_conduit,)
    assert space.command_system.get_contracted_conduits(
        "ops-conduit",
        frame_name="ops",
    ) == contracted
    assert space.command_system.get_spell_in_contracts(
        "ops-conduit",
        "sha-1",
        frame_name="ops",
    ) == ("peer", contract_spell)
    assert space.command_system.get_spells_in_contract_by_conduit_name(
        "ops-conduit",
        "peer-name",
        frame_name="ops",
    ) == {"outbound": [("sha-1", contract_spell)]}
    assert space.command_system.describe_spells_in_conduit(
        "ops-conduit",
        frame_name="ops",
    ) == [{"spell_id": "sha-1"}]
    assert space.command_system.find_spell_id(
        "ops-conduit",
        "Frame",
        "Spell",
        "binding",
        frame_name="ops",
    ) == "sha-1"
    assert space.command_system.find_spell_key(
        "ops-conduit",
        "Frame",
        "Spell",
        "binding",
        frame_name="ops",
    ) == "ops:sha-1"
    assert space.command_system.get_spell_permissions(
        "ops-conduit",
        "sha-1",
        frame_name="ops",
    ) == Permissions.create.name


def test_codegen_validate_codegen_accepts_clean_local_code() -> None:
    """
    Verify clean local code is now accepted by the validator.

    Returns:
        None.
    """
    space = CodegenRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    result = space.command_system.validate_codegen(
        "result = 1",
        frame_name="ops",
    )

    assert result == {
        "accepted": True,
        "reason": "codegen_validation_accepted",
        "frame_name": "ops",
    }


def test_codegen_execute_codegen_placeholder_rejects_until_exec_exists() -> None:
    """
    Verify valid code now executes through the real compile/exec path.

    Returns:
        None.
    """
    space = CodegenRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    result = space.command_system.execute_codegen(
        "result = 1 + 1",
        frame_name="ops",
    )

    # Every execute payload names its run (GitHub #339); the rest of the payload is pinned exactly.
    run_id = result.pop("run_id")
    assert isinstance(run_id, str) and run_id
    assert result == {
        "accepted": True,
        "frame_name": "ops",
        "result": 2,
    }


def test_codegen_command_system_delegates_validate_and_execute_to_codegen_system(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify the room-facing codegen command seam delegates into `CodegenSystem`.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    class _ValidationDouble:
        accepted = True
        frame_name = "ops"
        reason = "validate-double"
        validation_issues = tuple()
        transaction_id = "txn-1"

        def to_payload(self) -> Dict[str, object]:
            return {
                "accepted": True,
                "frame_name": "ops",
                "reason": "validate-double",
            }

    class _ExecutionDouble:
        accepted = True
        frame_name = "ops"
        reason = "execute-double"
        validation_issues = tuple()
        runtime_error = None
        result = None
        transaction_id = "txn-2"

        def to_payload(self) -> Dict[str, object]:
            return {
                "accepted": True,
                "frame_name": "ops",
                "reason": "execute-double",
            }

    monkeypatch.setattr(
        CodegenSystem,
        "validate_codegen_request",
        lambda self, code, *, frame_name: (
            CodegenTransactionContext(
                frame_name=frame_name,
                code=code,
            ),
            _ValidationDouble(),
        ),
    )
    monkeypatch.setattr(
        CodegenSystem,
        "execute_codegen_request",
        lambda self, code, *, frame_name: (
            CodegenTransactionContext(
                frame_name=frame_name,
                code=code,
            ),
            _ExecutionDouble(),
        ),
    )

    validation_result = space.command_system.validate_codegen(
        "result = 1",
        frame_name="ops",
    )
    execution_result = space.command_system.execute_codegen(
        "result = 1",
        frame_name="ops",
    )

    assert validation_result == {
        "accepted": True,
        "frame_name": "ops",
        "reason": "validate-double",
    }
    assert execution_result == {
        "accepted": True,
        "frame_name": "ops",
        "reason": "execute-double",
    }


@pytest.mark.parametrize(
    ("method_name", "code", "frame_name", "message"),
    [
        ("validate_codegen", "", "ops", "code cannot be empty"),
        ("validate_codegen", "result = 1", "", "frame_name cannot be empty"),
        ("execute_codegen", "", "ops", "code cannot be empty"),
        ("execute_codegen", "result = 1", "", "frame_name cannot be empty"),
    ],
)
def test_codegen_placeholder_methods_reject_empty_contract_inputs(
        method_name: str,
        code: str,
        frame_name: str,
        message: str,
) -> None:
    """
    Verify codegen placeholder methods preserve the future non-empty input contract.

    Args:
        method_name:
            Codegen placeholder method to invoke.
        code:
            Code string to pass.
        frame_name:
            Frame name to pass.
        message:
            Expected validation message.

    Returns:
        None.
    """
    space = CodegenRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    with pytest.raises(ValueError, match=message):
        if method_name == "validate_codegen":
            space.command_system.validate_codegen(code, frame_name=frame_name)
            return
        space.command_system.execute_codegen(code, frame_name=frame_name)


def test_codegen_validate_codegen_reports_syntax_failure() -> None:
    """
    Verify the validator now reports syntax failures explicitly.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        "def broken(",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert result["frame_name"] == "ops"
    assert "validation_issues" in result
    assert len(result["validation_issues"]) == 1


def test_codegen_execute_codegen_reports_validation_failure_for_syntax_error() -> None:
    """
    Verify execute surfaces validation failure before the exec placeholder path.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.execute_codegen(
        "def broken(",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_execution_validation_failed"
    assert result["frame_name"] == "ops"
    assert "validation_issues" in result
    assert len(result["validation_issues"]) == 1


def test_codegen_system_builds_stable_namespace_contract() -> None:
    """
    Verify the namespace builder exposes the agreed stable namespace names.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    transaction_context = space._codegen_system._build_transaction_context(
        "result = 1",
        frame_name="ops",
    )
    namespace = space._codegen_system._build_namespace(transaction_context)

    assert namespace.configuration.exposed_names == (
        "viewer",
        "workstation",
        "target",
        "command",
        "codegen",
    )
    assert namespace.globals_dict["viewer"] is space.frame_viewer
    assert namespace.globals_dict["workstation"] is space.workstation
    assert namespace.globals_dict["command"] is space.command_system
    assert callable(namespace.globals_dict["codegen"].validate_codegen)
    assert callable(namespace.globals_dict["codegen"].execute_codegen)
    assert "__builtins__" in namespace.globals_dict


def test_codegen_system_namespace_exposes_codegen_object() -> None:
    """
    Verify the built namespace exposes the room-owned codegen object.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    transaction_context = space._codegen_system._build_transaction_context(
        "result = 1",
        frame_name="ops",
    )
    namespace = space._codegen_system._build_namespace(transaction_context)

    assert callable(namespace.globals_dict["codegen"].validate_codegen)
    assert callable(namespace.globals_dict["codegen"].execute_codegen)


def test_codegen_execute_codegen_reports_runtime_failure() -> None:
    """
    Verify runtime exceptions surface through the execution result payload.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.execute_codegen(
        "result = 1 / 0",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_execution_runtime_failed"
    assert result["frame_name"] == "ops"
    assert result["runtime_error"] == "ZeroDivisionError: division by zero"


def test_codegen_validate_codegen_emits_full_source_memory_record() -> None:
    """
    Verify validation emits one full-source memory artifact through room memory.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    received_memories = []
    code = "result = 1"

    space.memory_system.register_memory_callback(
        lambda memory: received_memories.append(memory)
    )

    result = space.command_system.validate_codegen(
        code,
        frame_name="ops",
    )

    assert result["accepted"] is True
    assert result["reason"] == "codegen_validation_accepted"
    assert len(received_memories) == 1
    memory = received_memories[0]
    assert memory.frame_name == "ops"
    assert memory.action_name == "validate_codegen"
    assert memory.metadata["surface"] == "codegen"
    assert memory.metadata["phase"] == "validate"
    assert memory.metadata["code"] == code
    assert memory.metadata["code_hash"] == hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()
    assert memory.metadata["accepted"] is True
    assert memory.metadata["reason"] == "codegen_validation_accepted"
    assert "transaction_id" in memory.metadata


def test_codegen_execute_codegen_emits_full_source_memory_record() -> None:
    """
    Verify execution emits one full-source memory artifact through room memory.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    received_memories = []
    code = "result = 1 + 1"

    space.memory_system.register_memory_callback(
        lambda memory: received_memories.append(memory)
    )

    result = space.command_system.execute_codegen(
        code,
        frame_name="ops",
    )

    assert result["accepted"] is True
    assert result["result"] == 2
    assert len(received_memories) == 1
    memory = received_memories[0]
    assert memory.frame_name == "ops"
    assert memory.action_name == "execute_codegen"
    assert memory.metadata["surface"] == "codegen"
    assert memory.metadata["phase"] == "execute"
    assert memory.metadata["code"] == code
    assert memory.metadata["code_hash"] == hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()
    assert memory.metadata["accepted"] is True
    assert memory.metadata["result_present"] is True
    assert "transaction_id" in memory.metadata


def test_codegen_emits_descriptive_room_events_without_full_source() -> None:
    """
    Verify codegen lifecycle events are descriptive and omit full source text.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )
    received_events = []

    space.event_system.register_event_callback(
        lambda event: received_events.append(event)
    )

    validation_result = space.command_system.validate_codegen(
        "def broken(",
        frame_name="ops",
    )
    execution_result = space.command_system.execute_codegen(
        "result = 1 + 1",
        frame_name="ops",
    )

    assert validation_result["accepted"] is False
    assert execution_result["accepted"] is True
    assert tuple(event.event_type for event in received_events) == (
        "codegen_validation_started",
        "codegen_validation_finished",
        "codegen_execution_started",
        "codegen_validation_started",
        "codegen_validation_finished",
        "codegen_execution_finished",
    )
    validation_started = received_events[0]
    validation_finished = received_events[1]
    execution_started = received_events[2]
    execution_validation_started = received_events[3]
    execution_validation_finished = received_events[4]
    execution_finished = received_events[5]

    assert (
        validation_started.payload["transaction_id"]
        == validation_finished.payload["transaction_id"]
    )
    assert (
        validation_started.payload["code_hash"]
        == validation_finished.payload["code_hash"]
    )
    assert "code" not in validation_started.payload
    assert "code" not in validation_finished.payload
    assert validation_finished.payload["accepted"] is False
    assert validation_finished.payload["reason"] == "codegen_validation_failed"
    assert validation_finished.frame_name == "ops"

    assert (
        execution_started.payload["transaction_id"]
        == execution_finished.payload["transaction_id"]
    )
    assert (
        execution_started.payload["code_hash"]
        == execution_finished.payload["code_hash"]
    )
    assert "code" not in execution_started.payload
    assert "code" not in execution_finished.payload
    assert (
        execution_validation_started.payload["transaction_id"]
        == execution_validation_finished.payload["transaction_id"]
    )
    assert (
        execution_validation_finished.payload["reason"]
        == "codegen_validation_accepted"
    )
    assert execution_finished.payload["accepted"] is True
    assert execution_finished.payload["result_present"] is True


@pytest.mark.parametrize(
    ("code", "expected_message"),
    [
        ("async def helper():\n    return 1", "Async function definitions are not allowed"),
        ("import math", "Import statements are not allowed"),
        ("result = eval('1')", "Builtin 'eval' is not allowed"),
        ("result = unknown_name", "Name 'unknown_name' is not available"),
        ("result = viewer.__class__", "Dunder attribute access '__class__' is not allowed"),
    ],
)
def test_codegen_validate_codegen_reports_strategy_failures(
        code: str,
        expected_message: str,
) -> None:
    """
    Verify validator strategy failures surface through validate_codegen.

    Args:
        code:
            Code sample that should fail one validator strategy.
        expected_message:
            Expected validation issue substring.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        code,
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert expected_message in result["validation_issues"][0]


def test_codegen_validate_codegen_allows_locally_assigned_names() -> None:
    """
    Verify local assignment names are allowed by name-resolution validation.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        "value = 7\nresult = value",
        frame_name="ops",
    )

    assert result == {
        "accepted": True,
        "reason": "codegen_validation_accepted",
        "frame_name": "ops",
    }


def test_codegen_validate_codegen_hybrid_profile_allows_safe_stdlib_imports() -> None:
    """
    Verify hybrid codegen profiles allow curated stdlib imports.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="hybrid",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        'import json\nresult = json.loads("{}")',
        frame_name="ops",
    )

    assert result == {
        "accepted": True,
        "reason": "codegen_validation_accepted",
        "frame_name": "ops",
    }


def test_codegen_validate_codegen_hybrid_profile_rejects_denied_import_roots() -> None:
    """
    Verify hybrid codegen profiles reject denied import roots.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="hybrid",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        "import subprocess",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert "Import root 'subprocess' is not allowed" in result["validation_issues"][0]


def test_codegen_validate_codegen_hybrid_profile_rejects_reflection_helpers() -> None:
    """
    Verify hybrid codegen profiles reject direct reflection helper calls.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="hybrid",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        "import inspect\nresult = inspect.signature(command.link_frame)",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert "Reflection helper 'inspect.signature' is not allowed" in (
        result["validation_issues"][0]
    )


def test_codegen_validate_codegen_hybrid_profile_rejects_reflection_module_aliases() -> None:
    """
    Verify hybrid codegen profiles reject aliased reflection modules.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="hybrid",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        "import inspect as i\nresult = i.signature(command.link_frame)",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert "Reflection helper 'i.signature' is not allowed" in (
        result["validation_issues"][0]
    )


def test_codegen_validate_codegen_hybrid_profile_rejects_imported_reflection_helpers() -> None:
    """
    Verify hybrid codegen profiles reject imported reflection helper names.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="hybrid",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        "from inspect import signature\nresult = signature(command.link_frame)",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert "Reflection helper 'signature' is not allowed" in (
        result["validation_issues"][0]
    )


def test_codegen_validate_codegen_hybrid_profile_rejects_builtin_introspection_helpers() -> None:
    """
    Verify hybrid codegen profiles reject direct builtin reflection helpers.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="hybrid",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        "result = type(command)",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert "Reflection helper 'type' is not allowed" in result["validation_issues"][0]


def test_codegen_validate_codegen_precision_profile_uses_narrower_import_set() -> None:
    """
    Verify precision codegen profiles reject imports that hybrid still allows.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="hybrid",
        precision_profile_name="precision",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        "import inspect\nresult = 1",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert "Import root 'inspect' is not allowed" in result["validation_issues"][0]


def test_codegen_execute_codegen_permissive_profile_allows_eval_and_socket_import() -> None:
    """
    Verify permissive codegen profiles stay broadly usable for real work.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="permissive",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    validation_result = space.command_system.validate_codegen(
        'import socket\nresult = eval("1 + 1")',
        frame_name="ops",
    )
    execution_result = space.command_system.execute_codegen(
        'import socket\nresult = eval("1 + 1")',
        frame_name="ops",
    )

    assert validation_result["accepted"] is True
    assert execution_result["accepted"] is True
    assert execution_result["result"] == 2


def test_codegen_execute_codegen_permissive_profile_allows_builtin_reflection_helpers() -> None:
    """
    Verify permissive codegen keeps builtin reflection helpers available.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="permissive",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.execute_codegen(
        'result = type(command).__name__',
        frame_name="ops",
    )

    assert result["accepted"] is True
    assert result["result"] == "CodegenCommandSystem"


def test_codegen_validate_codegen_safe_profile_rejects_direct_recursive_codegen_call() -> None:
    """
    Verify safe codegen profiles reject direct recursive codegen calls at
    validation time.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="safe",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.validate_codegen(
        'result = codegen.execute_codegen("result = 1")',
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_validation_failed"
    assert "Recursive codegen call 'codegen.execute_codegen' is not allowed" in (
        result["validation_issues"][0]
    )


def test_codegen_execute_codegen_safe_profile_runtime_wrapper_rejects_recursive_codegen() -> None:
    """
    Verify the runtime `codegen` wrapper still enforces recursive denial.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="safe",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.execute_codegen(
        "alias = codegen\nresult = alias.execute_codegen('result = 1')",
        frame_name="ops",
    )

    assert result["accepted"] is False
    assert result["reason"] == "codegen_execution_runtime_failed"
    assert result["runtime_error"] == (
        "RuntimeError: Recursive codegen is not allowed in this codegen mode."
    )


def test_codegen_execute_codegen_permissive_profile_allows_recursive_codegen() -> None:
    """
    Verify permissive codegen profiles allow recursive codegen calls.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="permissive",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.execute_codegen(
        'result = codegen.execute_codegen("result = 2 + 2")["result"]',
        frame_name="ops",
    )

    assert result["accepted"] is True
    assert result["result"] == 4


def test_codegen_execute_codegen_full_access_profile_allows_importlib_and_recursive_codegen() -> None:
    """
    Verify full-access codegen leaves import posture and recursive codegen open.

    Returns:
        None.
    """
    detached_rift = _make_detached_rift_projection_owner()
    detached_rift._codegen_projections_by_frame_name["ops"] = _build_codegen_projection(
        "ops",
        codegen_profile_name="full_access",
    )
    space = CodegenRiftSpace(
        rift=detached_rift,
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.execute_codegen(
        'import importlib\nresult = codegen.execute_codegen("import importlib\\nresult = importlib.__name__")["result"]',
        frame_name="ops",
    )

    assert result["accepted"] is True
    assert result["result"] == "importlib"


def test_codegen_execute_codegen_allows_missing_result_value() -> None:
    """
    Verify successful execution may return without an explicit `result`.

    Returns:
        None.
    """
    space = CodegenRiftSpace(
        rift=_make_detached_rift_projection_owner(),
        owner_rift_id="rift-1",
        space_name="main",
    )

    result = space.command_system.execute_codegen(
        "value = 7",
        frame_name="ops",
    )

    assert result["accepted"] is True
    assert result["frame_name"] == "ops"
    assert "result" not in result


def test_command_system_can_get_target_attribute_and_method() -> None:
    """
    Verify the command system reads attributes and methods from the current workstation target.

    Returns:
        None.
    """
    class _Target:
        def __init__(self) -> None:
            self.status = "ready"

        def run(self) -> str:
            return "ok"

    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    workstation = space.workstation
    target = _Target()
    workstation.bind_object("target", target)
    workstation.set_target("target", store="objects")

    method = space.command_system.get_target_method("run")

    assert space.command_system.get_target_attribute("status") == "ready"
    assert callable(method) is True
    assert method() == "ok"


def test_command_system_execute_target_method_can_bind_result() -> None:
    """
    Verify the command system can execute a method on the workstation target and bind the result.

    Returns:
        None.
    """
    class _Target:
        def run(self, prefix: str) -> str:
            return "{0}-done".format(prefix)

    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    workstation = space.workstation
    target = _Target()
    workstation.bind_object("target", target)
    workstation.set_target("target", store="objects")

    result = space.command_system.execute_target_method(
        "run",
        "ops",
        bind_as_name="status",
        bind_as_store="attributes",
    )

    assert result == "ops-done"
    assert workstation.get("status", store="attributes") == "ops-done"


def test_command_system_execute_target_method_can_force_strong_result_binding() -> None:
    """
    Verify command execution can force strong result binding for one returned value.

    Returns:
        None.
    """
    class _Target:
        def run(self, prefix: str) -> str:
            return "{0}-done".format(prefix)

    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    workstation = space.workstation
    target = _Target()
    workstation.bind_object("target", target, weak_ref=False)
    workstation.set_target("target", store="objects")

    result = space.command_system.execute_target_method(
        "run",
        "ops",
        bind_as_name="status",
        bind_as_store="attributes",
        bind_result_weak_ref=False,
    )

    assert result == "ops-done"
    assert workstation.get("status", store="attributes") == "ops-done"


def test_capability_command_system_get_conduit_by_id_resolves_lessers_through_aether(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify capability conduit lookup returns a lesser through Aether's live lookup (roots, then root wards).

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("lesser-1",),
    )
    _attach_projection_backed_viewer(space, viewer)
    sentinel = object()
    root_conduit = SimpleNamespace(
        _conduit_ward=SimpleNamespace(
            _get_lesser_conduit=lambda conduit_id: sentinel,
        )
    )
    frame = SimpleNamespace(_conduits={"root-1": root_conduit})

    def live_lookup(conduit_id: str, frame_name: str) -> object:
        """Run Aether's live walk over the stub frame, raising like Aether.get_conduit_by_id on a miss."""
        conduit = Aether._find_live_conduit(frame, conduit_id)
        if conduit is None:
            raise ValueError(f"Conduit with id '{conduit_id}' not found in frame '{frame_name}'.")
        return conduit

    aether_stub = SimpleNamespace(
        get_conduit_by_id=live_lookup,
        _aetheric_frames={"ops": frame},
    )
    monkeypatch.setattr(
        type(space.command_system),
        "_aether",
        aether_stub,
    )

    result = space.command_system.get_conduit_by_id(
        "lesser-1",
        frame_name="ops",
    )

    assert result is sentinel


def test_capability_command_system_can_query_command_enabled_conduits() -> None:
    """
    Verify command-side conduit query helpers use published command-enabled truth.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="shadow-conduit",
            root_conduit_id="shadow-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="shadow",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
    )
    _attach_projection_backed_viewer(space, viewer)

    assert space.command_system.list_conduit_ids(frame_name="ops") == ("ops-conduit",)
    assert space.command_system.list_conduit_names(frame_name="ops") == ("root",)
    assert space.command_system.count_conduits(frame_name="ops") == 1
    assert space.command_system.has_conduit_id("ops-conduit", frame_name="ops") is True
    assert space.command_system.has_conduit_id("shadow-conduit", frame_name="ops") is False
    assert space.command_system.has_conduit_name("root", frame_name="ops") is True
    assert space.command_system.has_conduit_name("shadow", frame_name="ops") is False
    assert (
        space.command_system.find_conduit_id_by_name("root", frame_name="ops")
        == "ops-conduit"
    )
    assert (
        space.command_system.find_conduit_id_by_name("shadow", frame_name="ops")
        is None
    )


def test_command_system_can_get_spell_by_spell_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify spell lookup resolves through the owning conduit and spellbook.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="sha-1",
            spell_index_id="lineage-1",
            spell_name="OpsSpell",
            spellframe=None,
            binding_name="ops_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_spell_index_ids=("lineage-1",),
    )
    _attach_projection_backed_viewer(space, viewer)
    spell = object()

    owner_conduit = SimpleNamespace(
        _spellbook=SimpleNamespace(
            # The owner Book answers the spell_id lookup from its id maps (0.2.8230; exact since 0.2.8253).
            find_spell_by_spell_id={"sha-1": spell}.get,
        )
    )
    aether_stub = SimpleNamespace(
        _get_conduit_by_spell_id=lambda spell_id, frame_name: owner_conduit,
    )
    monkeypatch.setattr(
        type(space.command_system),
        "_aether",
        aether_stub,
    )

    result = space.command_system.get_spell_by_spell_id(
        "sha-1",
        frame_name="ops",
    )

    assert result is spell


def test_command_system_can_get_spell_by_index_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify spell lookup resolves through spell_index_id using descriptor owner records.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="sha-1",
            spell_index_id="lineage-1",
            spell_name="OpsSpell",
            spellframe=None,
            binding_name="ops_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_spell_index_ids=("lineage-1",),
    )
    _attach_projection_backed_viewer(space, viewer)
    spell = object()
    owner_conduit = SimpleNamespace(
        get_spell_by_index_id=lambda spell_index_id: (
            spell if spell_index_id == "lineage-1" else None
        )
    )
    monkeypatch.setattr(
        type(space.command_system),
        "_get_conduit_by_id_locked",
        lambda self, conduit_id, *, frame_name=None: owner_conduit,
    )

    result = space.command_system.get_spell_by_index_id(
        "lineage-1",
        frame_name="ops",
    )

    assert result is spell


def test_capability_command_system_denies_conduit_discovery_when_frame_command_disabled() -> None:
    """
    Verify capability conduit discovery fails fast when frame command access is disabled.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer(
        "ops",
        command_frame_enabled=False,
    )
    _attach_projection_backed_viewer(space, viewer)
    with pytest.raises(ValueError, match="Command access is disabled for frame 'ops'"):
        space.command_system.get_conduit_cloud(frame_name="ops")


def test_capability_command_system_denies_conduit_object_by_id_when_conduit_acl_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify capability conduit access fails fast when the conduit is not command-enabled.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=tuple(),
    )
    _attach_projection_backed_viewer(space, viewer)
    monkeypatch.setattr(
        type(space.command_system),
        "_aether",
        SimpleNamespace(get_conduit_by_id=lambda conduit_id, frame_name: object()),
    )

    with pytest.raises(
        ValueError,
        match="Command access to conduit 'ops-conduit' is disabled in frame 'ops'",
    ):
        space.command_system.get_conduit_by_id("ops-conduit", frame_name="ops")


def test_command_system_denies_spell_object_by_index_id_when_spell_acl_disabled() -> None:
    """
    Verify direct spell access fails fast when the spell index is not command-enabled.

    Returns:
        None.
    """
    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="sha-1",
            spell_index_id="lineage-1",
            spell_name="OpsSpell",
            spellframe=None,
            binding_name="ops_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_spell_index_ids=tuple(),
    )
    _attach_projection_backed_viewer(space, viewer)

    with pytest.raises(
        ValueError,
        match="Command access to spell index 'lineage-1' is disabled in frame 'ops'",
    ):
        space.command_system.get_spell_by_index_id(
            "lineage-1",
            frame_name="ops",
        )


def test_frame_viewer_clone_compiled_access_surface_preserves_command_acl_fields() -> None:
    """
    Verify compiled-surface cloning preserves command ACL enablement fields.

    Returns:
        None.
    """
    compiled_access_surface = CompiledFrameACLAccessSurface(
        frame_name="ops",
        configuration_id="cfg-1",
        view_profile_name="safe",
        view_profile_version="0.0.1",
        codegen_profile_name="safe",
        codegen_profile_version="0.0.1",
        command_frame_enabled=True,
        allowed_kinds=("frame", "conduit", "spell"),
        allowed_commands=("query",),
        frame_payload_fields=("system_state",),
        visible_conduit_ids=("ops-conduit",),
        visible_spell_keys=(("ops-spellbook", "sha-1"),),
        visible_spell_index_ids=("lineage-1",),
        enabled_conduit_ids=("ops-conduit",),
        enabled_spell_index_ids=("lineage-1",),
        conduit_payload_sections_by_id={"ops-conduit": ("conduit_name",)},
        spell_payload_sections_by_key={
            ("ops-spellbook", "sha-1"): ("binding_payload",)
        },
    )

    cloned_access_surface = Nexus._clone_compiled_access_surface(
        compiled_access_surface
    )

    assert cloned_access_surface.command_frame_enabled is True
    assert cloned_access_surface.enabled_conduit_ids == ("ops-conduit",)
    assert cloned_access_surface.enabled_spell_index_ids == ("lineage-1",)


def test_static_room_does_not_expose_direct_conduit_runtime_object_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify static rooms do not expose direct conduit runtime helpers.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
    )
    _attach_projection_backed_viewer(space, viewer)
    monkeypatch.setattr(
        type(space.command_system),
        "_aether",
        SimpleNamespace(
            get_conduit_by_id=lambda conduit_id, frame_name: object(),
        ),
    )

    with pytest.raises(AttributeError):
        space.command_system.get_conduit_by_id(
            "ops-conduit",
            frame_name="ops",
        )


def test_static_room_returns_live_spell_runtime_object_by_index_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify static rooms return a spell runtime object only when it is already live.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="sha-1",
            spell_index_id="lineage-1",
            spell_name="OpsSpell",
            spellframe=None,
            binding_name="ops_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
        enabled_spell_index_ids=("lineage-1",),
    )
    _attach_projection_backed_viewer(space, viewer)
    live_spell_object = object()
    owner_conduit = SimpleNamespace(
        meld_existing_spell=lambda *, spell_name=None, spell=None, spellframe=None, binding_name=None: (
            live_spell_object if spell == "sha-1" else None
        )
    )
    monkeypatch.setattr(
        type(type(space.command_system)._aether),
        "get_root_conduit_by_id",
        lambda self, conduit_id, frame_name: owner_conduit,
    )

    assert (
        space.command_system.get_spell_by_index_id(
            "lineage-1",
            frame_name="ops",
        ) is live_spell_object
    )


def test_static_room_wraps_viewer_and_filters_non_live_spells(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify static rooms attach a static viewer and expose only live spells.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="live-sha",
            spell_index_id="lineage-live",
            spell_name="LiveSpell",
            spellframe=None,
            binding_name="live_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="dead-sha",
            spell_index_id="lineage-dead",
            spell_name="DeadSpell",
            spellframe=None,
            binding_name="dead_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        allowed_kinds=("frame", "spell"),
        visible_spell_keys=(
            ("ops-spellbook", "dead-sha"),
            ("ops-spellbook", "live-sha"),
        ),
        visible_spell_index_ids=(
            "lineage-dead",
            "lineage-live",
        ),
    )
    owner_conduit = SimpleNamespace(
        has_live_creation=lambda *, spell_name=None, spell=None, spellframe=None, binding_name=None: (
            spell == "live-sha"
        )
    )
    monkeypatch.setattr(
        "melder.nexus.rift.frame_viewer.static_frame_viewer.Aether",
        lambda: SimpleNamespace(
            get_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
        ),
    )

    _attach_projection_backed_viewer(space, viewer)

    assert isinstance(space.frame_viewer, StaticFrameViewer)
    assert space.frame_viewer.list_spell_source_ids_for_frame("ops") == [
        "ops-spellbook:live-sha"
    ]
    assert space.frame_viewer.list_spell_names(frame_name="ops") == ["LiveSpell"]

    with pytest.raises(ValueError, match="dead-sha"):
        space.frame_viewer.describe_spell_record(
            "ops-spellbook:dead-sha",
            frame_name="ops",
        )


def test_static_room_viewer_filters_non_live_spell_targets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify static viewer target projection exposes only live spell targets.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="live-sha",
            spell_index_id="lineage-live",
            spell_name="LiveSpell",
            spellframe=None,
            binding_name="live_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="dead-sha",
            spell_index_id="lineage-dead",
            spell_name="DeadSpell",
            spellframe=None,
            binding_name="dead_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        allowed_kinds=("frame", "spell"),
        visible_spell_keys=(
            ("ops-spellbook", "dead-sha"),
            ("ops-spellbook", "live-sha"),
        ),
        visible_spell_index_ids=(
            "lineage-dead",
            "lineage-live",
        ),
    )
    owner_conduit = SimpleNamespace(
        has_live_creation=lambda *, spell_name=None, spell=None, spellframe=None, binding_name=None: (
            spell == "live-sha"
        )
    )
    monkeypatch.setattr(
        "melder.nexus.rift.frame_viewer.static_frame_viewer.Aether",
        lambda: SimpleNamespace(
            get_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
        ),
    )

    _attach_projection_backed_viewer(space, viewer)
    frame_links = space.frame_viewer.list_targets( frame_name="ops")
    spell_source_ids = [
        frame_link.source_id
        for frame_link in frame_links
        if frame_link.source_kind == "spell"
    ]

    assert spell_source_ids == ["ops-spellbook:live-sha"]


def test_static_room_viewer_hides_many_and_spellspace_spells(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify static viewer excludes unsupported spell existences even when live.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="many-sha",
            spell_index_id="lineage-many",
            spell_name="ManySpell",
            spellframe=None,
            binding_name="many_spell",
            permissions=Permissions.create,
            existence=Existence.many,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="spellspace-sha",
            spell_index_id="lineage-spellspace",
            spell_name="SpellspaceSpell",
            spellframe=None,
            binding_name="spellspace_spell",
            permissions=Permissions.create,
            existence=Existence.unique_per_spell_space,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        allowed_kinds=("frame", "spell"),
        visible_spell_keys=(
            ("ops-spellbook", "many-sha"),
            ("ops-spellbook", "spellspace-sha"),
        ),
        visible_spell_index_ids=(
            "lineage-many",
            "lineage-spellspace",
        ),
    )
    owner_conduit = SimpleNamespace(
        has_live_creation=lambda *, spell_name=None, spell=None, spellframe=None, binding_name=None: True
    )
    monkeypatch.setattr(
        "melder.nexus.rift.frame_viewer.static_frame_viewer.Aether",
        lambda: SimpleNamespace(
            get_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
        ),
    )

    _attach_projection_backed_viewer(space, viewer)

    assert space.frame_viewer.list_spell_source_ids_for_frame("ops") == []
    frame_links = space.frame_viewer.list_targets( frame_name="ops")
    assert [frame_link for frame_link in frame_links if frame_link.source_kind == "spell"] == []


def test_static_room_denies_many_and_spellspace_spell_runtime_object_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify static command rejects unsupported spell existences explicitly.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="many-sha",
            spell_index_id="lineage-many",
            spell_name="ManySpell",
            spellframe=None,
            binding_name="many_spell",
            permissions=Permissions.create,
            existence=Existence.many,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="spellspace-sha",
            spell_index_id="lineage-spellspace",
            spell_name="SpellspaceSpell",
            spellframe=None,
            binding_name="spellspace_spell",
            permissions=Permissions.create,
            existence=Existence.unique_per_spell_space,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
        enabled_spell_index_ids=("lineage-many", "lineage-spellspace"),
    )
    _attach_projection_backed_viewer(space, viewer)
    owner_conduit = SimpleNamespace(
        meld_existing_spell=lambda *, spell_name=None, spell=None, spellframe=None, binding_name=None: object()
    )
    monkeypatch.setattr(
        type(space.command_system),
        "_aether",
        SimpleNamespace(
            get_root_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
        ),
    )

    with pytest.raises(ValueError, match="unsupported static existence 'many'"):
        space.command_system.get_spell_by_index_id(
            "lineage-many",
            frame_name="ops",
        )

    with pytest.raises(
        ValueError,
        match="unsupported static existence 'unique_per_spell_space'",
    ):
        space.command_system.get_spell_by_index_id(
            "lineage-spellspace",
            frame_name="ops",
        )


def test_static_command_system_reports_spell_status_for_live_spell() -> None:
    """
    Verify static spell status reporting explains a live available spell.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="live-sha",
            spell_index_id="lineage-live",
            spell_name="LiveSpell",
            spellframe=None,
            binding_name="live_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_spell_index_ids=("lineage-live",),
    )
    _attach_projection_backed_viewer(space, viewer)
    owner_conduit = SimpleNamespace(
        has_live_creation=lambda *, spell_name=None, spell=None, spellframe=None, binding_name=None: (
            spell == "live-sha"
        )
    )
    space.command_system._aether = SimpleNamespace(
        get_root_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
    )

    status = space.command_system.describe_spell_status_by_index_id(
        "lineage-live",
        frame_name="ops",
    )

    assert status["is_published"] is True
    assert status["is_command_enabled"] is True
    assert status["is_static_supported"] is True
    assert status["is_live"] is True
    assert status["is_available"] is True
    assert status["reason"] == "available"


def test_static_command_system_reports_spell_status_for_unsupported_spell() -> None:
    """
    Verify static spell status reporting explains unsupported static existence.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="many-sha",
            spell_index_id="lineage-many",
            spell_name="ManySpell",
            spellframe=None,
            binding_name="many_spell",
            permissions=Permissions.create,
            existence=Existence.many,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_spell_index_ids=("lineage-many",),
    )
    _attach_projection_backed_viewer(space, viewer)
    owner_conduit = SimpleNamespace(
        has_live_creation=lambda *, spell_name=None, spell=None, spellframe=None, binding_name=None: True
    )
    space.command_system._aether = SimpleNamespace(
        get_root_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
    )

    status = space.command_system.describe_spell_status_by_source_id(
        "ops-spellbook:many-sha",
        frame_name="ops",
    )

    assert status["is_published"] is True
    assert status["is_command_enabled"] is True
    assert status["is_static_supported"] is False
    assert status["is_live"] is True
    assert status["is_available"] is False
    assert status["reason"] == "unsupported_static_existence"


def test_static_room_denies_spell_runtime_object_when_not_live(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify static rooms fail when the published spell does not already have a live creation.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="sha-1",
            spell_index_id="lineage-1",
            spell_name="OpsSpell",
            spellframe=None,
            binding_name="ops_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
        enabled_spell_index_ids=("lineage-1",),
    )
    _attach_projection_backed_viewer(space, viewer)
    owner_conduit = SimpleNamespace(
        meld_existing_spell=lambda *, spell_name=None, spell=None, spellframe=None, binding_name=None: (_ for _ in ()).throw(
            ValueError("Spell 'sha-1' is not live.")
        )
    )
    monkeypatch.setattr(
        type(type(space.command_system)._aether),
        "get_root_conduit_by_id",
        lambda self, conduit_id, frame_name: owner_conduit,
    )

    with pytest.raises(
        ValueError,
        match="Spell index 'lineage-1' is not live in frame 'ops'",
    ):
        space.command_system.get_spell_by_index_id(
            "lineage-1",
            frame_name="ops",
        )


def test_capability_room_allows_direct_spell_runtime_object_access() -> None:
    """
    Verify capability rooms allow direct spell runtime-object access.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    descriptor.upsert_spell_record(
        SpellRecord(
            origin_spellbook_id="ops-spellbook",
            frame_name="ops",
            owner_conduit_id="ops-conduit",
            spell_id="sha-1",
            spell_index_id="lineage-1",
            spell_name="OpsSpell",
            spellframe=None,
            binding_name="ops_spell",
            permissions=Permissions.create,
            existence=Existence.unique,
            payload=SpellDescriptorPayload(
                payload_type="detailed",
                binding_payload={"kind": "class"},
                resolution_payload={"requirements": []},
                class_profile=None,
                callable_profile=None,
                metadata={},
                instance_members={},
                dynamic_access={},
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
        enabled_spell_index_ids=("lineage-1",),
    )
    _attach_projection_backed_viewer(space, viewer)
    spell = object()
    owner_conduit = SimpleNamespace(
        get_spell_by_index_id=lambda spell_index_id: (
            spell if spell_index_id == "lineage-1" else None
        )
    )
    space.command_system._aether = SimpleNamespace(
        get_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
    )

    assert (
        space.command_system.get_spell_by_index_id(
            "lineage-1",
            frame_name="ops",
        ) is spell
    )


def test_capability_rift_can_attach_to_automatic_target_frame_when_rift_enabled() -> None:
    """
    Verify capability Rift can attach to an automatic target frame.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_target_frame_override(True)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    rift_configuration = nexus.create_rift_configuration().with_space_type(
        RiftSpaceType.capability
    )
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops-capability")
    rift.create_frame_link("ops")

    assert isinstance(rift.space, CapabilityRiftSpace)


def test_capability_room_broad_access_can_execute_conduit_cloud_method() -> None:
    """
    Verify bound conduit objects still expose the conduit cloud method through
    the capability command surface when the target frame allows it.

    Returns:
        None.
    """
    configuration = SpellbookConfiguration(aether_frame="ops_capability_auto")
    apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    set_frame_rift_enabled_for_spellbook_configuration(configuration, True)
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    spellbook = Spellbook(
        aetheric_frame="ops_capability_auto",
        configuration=configuration,
    )
    conduit = spellbook.conjure(name="root")
    try:
        space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
        viewer = _build_descriptor_backed_viewer("ops")
        descriptor = viewer._get_required_frame_descriptor("ops")
        descriptor.upsert_conduit_record(
            ConduitRecord(
                conduit_id=conduit.id,
                root_conduit_id=conduit.id,
                frame_name="ops",
                origin_spellbook_id=spellbook.id,
                payload=ConduitDescriptorPayload(
                    conduit_name=conduit.name,
                    conduit_state=ConduitState.normal,
                    policy=Policies.default,
                    peer_conduit_ids=tuple(),
                ),
            )
        )
        _replace_compiled_access_surface(
            viewer,
            "ops",
            command_frame_enabled=True,
            enabled_conduit_ids=(conduit.id,),
        )
        _attach_projection_backed_viewer(space, viewer)
        space.command_system._aether = SimpleNamespace(
            get_conduit_by_id=lambda conduit_id, frame_name: conduit,
        )
        capability_conduit = space.command_system.get_conduit_by_id(
            conduit.id,
            frame_name="ops",
        )
        space.workstation.bind_object("root", capability_conduit, weak_ref=False)
        space.workstation.set_target("root", store="objects")

        conduit_cloud = space.command_system.execute_target_method("get_conduit_cloud")
        assert conduit_cloud is conduit.get_conduit_cloud()
    finally:
        conduit.cleanup()
        spellbook.cleanup()


def test_capability_room_can_access_conduit_cloud_on_dynamic_frame() -> None:
    """
    Verify capability can access the conduit cloud on a dynamic frame.

    Returns:
        None.
    """
    configuration = SpellbookConfiguration(aether_frame="ops_capability_dynamic")
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    set_frame_rift_enabled_for_spellbook_configuration(configuration, True)
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    spellbook = Spellbook(
        aetheric_frame="ops_capability_dynamic",
        configuration=configuration,
    )
    conduit = spellbook.conjure(name="root", dynamic=True)
    try:
        space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
        viewer = _build_descriptor_backed_viewer("ops")
        descriptor = viewer._get_required_frame_descriptor("ops")
        descriptor.upsert_conduit_record(
            ConduitRecord(
                conduit_id=conduit.id,
                root_conduit_id=conduit.id,
                frame_name="ops",
                origin_spellbook_id=spellbook.id,
                payload=ConduitDescriptorPayload(
                    conduit_name=conduit.name,
                    conduit_state=ConduitState.normal,
                    policy=Policies.default,
                    peer_conduit_ids=tuple(),
                ),
            )
        )
        _replace_compiled_access_surface(
            viewer,
            "ops",
            command_frame_enabled=True,
            enabled_conduit_ids=(conduit.id,),
        )
        _attach_projection_backed_viewer(space, viewer)
        space.command_system._aether = SimpleNamespace(
            _get_existing_frame=lambda frame_name: SimpleNamespace(
                _conduit_cloud=conduit._spellbook._aether.get_conduit_cloud(
                    conduit._aetheric_frame_name
                ),
            ),
        )
        conduit_cloud = space.command_system.get_conduit_cloud(frame_name="ops")

        assert conduit_cloud.has_conduit_name("root") is True
    finally:
        conduit.cleanup()
        spellbook.cleanup()


def test_capability_room_can_create_lesser_conduit_on_automatic_frame() -> None:
    """
    Verify capability can create lesser conduits on an automatic frame.

    Returns:
        None.
    """
    configuration = SpellbookConfiguration(aether_frame="ops_capability_auto_lesser")
    apply_automatic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    set_frame_rift_enabled_for_spellbook_configuration(configuration, True)
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    spellbook = Spellbook(
        aetheric_frame="ops_capability_auto_lesser",
        configuration=configuration,
    )
    conduit = spellbook.conjure(name="root")
    try:
        space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
        viewer = _build_descriptor_backed_viewer("ops")
        descriptor = viewer._get_required_frame_descriptor("ops")
        descriptor.upsert_conduit_record(
            ConduitRecord(
                conduit_id=conduit.id,
                root_conduit_id=conduit.id,
                frame_name="ops",
                origin_spellbook_id=spellbook.id,
                payload=ConduitDescriptorPayload(
                    conduit_name=conduit.name,
                    conduit_state=ConduitState.normal,
                    policy=Policies.default,
                    peer_conduit_ids=tuple(),
                ),
            )
        )
        _replace_compiled_access_surface(
            viewer,
            "ops",
            command_frame_enabled=True,
            enabled_conduit_ids=(conduit.id,),
        )
        _attach_projection_backed_viewer(space, viewer)
        space.command_system._aether = SimpleNamespace(
            get_conduit_by_id=lambda conduit_id, frame_name: conduit,
        )
        lesser = space.command_system.create_lesser_conduit(
            conduit.id,
            frame_name="ops",
        )

        assert lesser.id != conduit.id
    finally:
        conduit.cleanup()
        spellbook.cleanup()


def test_capability_room_can_manage_clusters_on_dynamic_frame() -> None:
    """
    Verify capability can create, join, and leave clusters on a dynamic frame.

    Returns:
        None.
    """
    configuration = SpellbookConfiguration(aether_frame="ops_capability_dynamic_cluster")
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    set_frame_rift_enabled_for_spellbook_configuration(configuration, True)
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    spellbook = Spellbook(
        aetheric_frame="ops_capability_dynamic_cluster",
        configuration=configuration,
    )
    conduit = spellbook.conjure(name="root", dynamic=True)
    try:
        space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
        viewer = _build_descriptor_backed_viewer("ops")
        descriptor = viewer._get_required_frame_descriptor("ops")
        descriptor.upsert_conduit_record(
            ConduitRecord(
                conduit_id=conduit.id,
                root_conduit_id=conduit.id,
                frame_name="ops",
                origin_spellbook_id=spellbook.id,
                payload=ConduitDescriptorPayload(
                    conduit_name=conduit.name,
                    conduit_state=ConduitState.normal,
                    policy=Policies.default,
                    peer_conduit_ids=tuple(),
                ),
            )
        )
        _replace_compiled_access_surface(
            viewer,
            "ops",
            command_frame_enabled=True,
            enabled_conduit_ids=(conduit.id,),
        )
        _attach_projection_backed_viewer(space, viewer)
        space.command_system._aether = SimpleNamespace(
            get_conduit_by_id=lambda conduit_id, frame_name: conduit,
            get_conduit_cloud=lambda frame_name: spellbook._aether.get_conduit_cloud(
                conduit._aetheric_frame_name
            ),
        )
        space.command_system.create_cluster(
            conduit.id,
            "alpha",
            frame_name="ops",
        )
        space.command_system.join_cluster(
            conduit.id,
            "alpha",
            frame_name="ops",
        )
        clusters = space.command_system.list_clusters(
            conduit.id,
            frame_name="ops",
        )
        space.command_system.leave_cluster(
            conduit.id,
            "alpha",
            frame_name="ops",
        )
        after_leave = space.command_system.list_clusters(
            conduit.id,
            frame_name="ops",
        )

        assert clusters == ("alpha",)
        assert after_leave == tuple()
    finally:
        conduit.cleanup()
        spellbook.cleanup()


def test_capability_room_can_link_on_dynamic_frame() -> None:
    """
    Verify capability can link conduits on a dynamic frame.

    Returns:
        None.
    """
    configuration = SpellbookConfiguration(aether_frame="ops_capability_dynamic_link")
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    set_frame_rift_enabled_for_spellbook_configuration(configuration, True)
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    left_spellbook = Spellbook(
        aetheric_frame="ops_capability_dynamic_link",
        configuration=configuration,
    )
    right_spellbook = Spellbook(
        aetheric_frame="ops_capability_dynamic_link",
        configuration=configuration,
    )
    left_conduit = left_spellbook.conjure(name="left", dynamic=True)
    right_conduit = right_spellbook.conjure(name="right", dynamic=True)
    try:
        space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
        viewer = _build_descriptor_backed_viewer("ops")
        descriptor = viewer._get_required_frame_descriptor("ops")
        for current_conduit, spellbook in (
            (left_conduit, left_spellbook),
            (right_conduit, right_spellbook),
        ):
            descriptor.upsert_conduit_record(
                ConduitRecord(
                    conduit_id=current_conduit.id,
                    root_conduit_id=current_conduit.id,
                    frame_name="ops",
                    origin_spellbook_id=spellbook.id,
                    payload=ConduitDescriptorPayload(
                        conduit_name=current_conduit.name,
                        conduit_state=ConduitState.normal,
                        policy=Policies.default,
                        peer_conduit_ids=tuple(),
                    ),
                )
            )
        _replace_compiled_access_surface(
            viewer,
            "ops",
            command_frame_enabled=True,
            enabled_conduit_ids=(left_conduit.id, right_conduit.id),
        )
        _attach_projection_backed_viewer(space, viewer)
        space.command_system._aether = SimpleNamespace(
            get_conduit_by_id=lambda conduit_id, frame_name: (
                left_conduit if conduit_id == left_conduit.id else right_conduit
            ),
        )
        linked = space.command_system.link(
            left_conduit.id,
            right_conduit.id,
            frame_name="ops",
        )
        links = space.command_system.get_links(
            left_conduit.id,
            frame_name="ops",
        )

        assert linked is True
        assert links == (right_conduit,)
    finally:
        left_conduit.cleanup()
        right_conduit.cleanup()
        left_spellbook.cleanup()
        right_spellbook.cleanup()


def test_capability_room_can_meld_through_command_surface() -> None:
    """
    Verify capability can call the shared command-level `meld(...)` helper.

    Contract:
        - Public `override=` is forwarded unchanged to the selected Conduit.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
    )
    _attach_projection_backed_viewer(space, viewer)
    runtime_object = object()
    override_payload = {"tag": object()}
    owner_meld = Mock(return_value=runtime_object)
    owner_conduit = SimpleNamespace(
        meld=owner_meld,
    )
    space.command_system._aether = SimpleNamespace(
        get_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
    )

    result = space.command_system.meld(
        "ops-conduit",
        spell="sha-1",
        frame_name="ops",
        override=override_payload,
    )

    assert result is runtime_object
    owner_meld.assert_called_once_with(
        spell_id="sha-1",
        spellframe=None,
        binding_name=None,
        override=override_payload,
    )


def test_capability_room_can_meld_existing_spell_through_command_surface() -> None:
    """
    Verify capability can call the shared reuse-only `meld_existing_spell(...)` helper.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
    )
    _attach_projection_backed_viewer(space, viewer)
    runtime_object = object()
    owner_conduit = SimpleNamespace(
        meld_existing_spell=lambda **kwargs: runtime_object,
    )
    space.command_system._aether = SimpleNamespace(
        get_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
    )

    result = space.command_system.meld_existing_spell(
        "ops-conduit",
        spell="sha-1",
        frame_name="ops",
    )

    assert result is runtime_object


def test_static_command_system_does_not_expose_capability_topology_methods() -> None:
    """
    Verify static rooms do not expose capability-only topology methods.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    absent_calls = (
        lambda: space.command_system.create_lesser_conduit("conduit-1"),
        lambda: space.command_system.create_cluster("conduit-1", "alpha"),
        lambda: space.command_system.delete_cluster("conduit-1", "alpha"),
        lambda: space.command_system.join_cluster("conduit-1", "alpha"),
        lambda: space.command_system.leave_cluster("conduit-1", "alpha"),
        lambda: space.command_system.link("left", "right"),
        lambda: space.command_system.sever_link("left", "right"),
    )

    for absent_call in absent_calls:
        with pytest.raises(AttributeError):
            absent_call()


def test_static_command_system_does_not_expose_direct_meld() -> None:
    """
    Verify static rooms do not expose direct `meld(...)`.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    with pytest.raises(AttributeError):
        space.command_system.meld("conduit-1", spell="sha-1")


def test_static_command_system_allows_meld_existing_spell() -> None:
    """
    Verify static rooms allow the reuse-only spell activation helper.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
    )
    _attach_projection_backed_viewer(space, viewer)
    runtime_object = object()
    owner_conduit = SimpleNamespace(
        meld_existing_spell=lambda **kwargs: runtime_object,
    )
    space.command_system._aether = SimpleNamespace(
        get_conduit_by_id=lambda conduit_id, frame_name: owner_conduit,
    )

    result = space.command_system.meld_existing_spell(
        "ops-conduit",
        spell="sha-1",
        frame_name="ops",
    )

    assert result is runtime_object


def test_static_command_system_does_not_expose_list_clusters() -> None:
    """
    Verify static rooms do not expose cluster topology through command.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    with pytest.raises(AttributeError):
        space.command_system.list_clusters("conduit-1")


def test_static_command_system_lists_only_supported_methods() -> None:
    """
    Verify static command introspection reflects the static-owned surface.

    Returns:
        None.
    """
    space = StaticRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    supported_methods = space.command_system.list_supported_command_methods()

    assert "create_lesser_conduit" not in supported_methods
    assert "create_cluster" not in supported_methods
    assert "list_clusters" not in supported_methods
    assert "link" not in supported_methods
    assert "sever_link" not in supported_methods
    assert "meld" not in supported_methods
    assert "meld_existing_spell" in supported_methods
    assert "describe_spell_status_by_source_id" in supported_methods
    assert "describe_spell_status_by_id" in supported_methods
    assert "describe_spell_status_by_index_id" in supported_methods
    assert "get_conduit_cloud" not in supported_methods
    assert "get_conduit_by_id" not in supported_methods
    assert "get_conduit_by_name" not in supported_methods
    assert "list_conduit_ids" not in supported_methods
    assert "list_conduit_names" not in supported_methods
    assert "count_conduits" not in supported_methods
    assert "has_conduit_id" not in supported_methods
    assert "has_conduit_name" not in supported_methods
    assert "find_conduit_id_by_name" not in supported_methods
    assert "link_frame" in supported_methods
    assert "get_nexus_frame" in supported_methods


def test_capability_command_system_lists_shared_manual_runtime_methods() -> None:
    """
    Verify capability command introspection exposes the capability-owned
    manual-runtime methods.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    supported_methods = space.command_system.list_supported_command_methods()

    assert "get_conduit_cloud" in supported_methods
    assert "get_conduit_by_id" in supported_methods
    assert "get_conduit_by_name" in supported_methods
    assert "list_conduit_ids" in supported_methods
    assert "list_conduit_names" in supported_methods
    assert "count_conduits" in supported_methods
    assert "has_conduit_id" in supported_methods
    assert "has_conduit_name" in supported_methods
    assert "find_conduit_id_by_name" in supported_methods
    assert "create_lesser_conduit" in supported_methods
    assert "create_cluster" in supported_methods
    assert "delete_cluster" in supported_methods
    assert "join_cluster" in supported_methods
    assert "leave_cluster" in supported_methods
    assert "list_clusters" in supported_methods
    assert "link" in supported_methods
    assert "sever_link" in supported_methods
    assert "get_links" in supported_methods
    assert "meld" in supported_methods
    assert "meld_existing_spell" in supported_methods
    assert "link_frame" in supported_methods
    assert "get_nexus_frame" in supported_methods


def test_base_command_system_does_not_expose_capability_only_methods() -> None:
    """
    Verify the shared base command system exposes only the shared surface.

    Returns:
        None.
    """
    space = RiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    supported_methods = space.command_system.list_supported_command_methods()

    assert "create_lesser_conduit" not in supported_methods
    assert "create_cluster" not in supported_methods
    assert "list_clusters" not in supported_methods
    assert "link" not in supported_methods
    assert "sever_link" not in supported_methods
    assert "meld" not in supported_methods
    assert "meld_existing_spell" not in supported_methods
    assert "get_conduit_cloud" not in supported_methods
    assert "get_conduit_by_id" not in supported_methods
    assert "get_conduit_by_name" not in supported_methods
    assert "list_conduit_ids" not in supported_methods
    assert "list_conduit_names" not in supported_methods
    assert "count_conduits" not in supported_methods
    assert "has_conduit_id" not in supported_methods
    assert "has_conduit_name" not in supported_methods
    assert "find_conduit_id_by_name" not in supported_methods
    assert "link_frame" in supported_methods
    assert "get_nexus_frame" in supported_methods
    assert "describe_spells_in_conduit" in supported_methods
    assert "execute_target_method" in supported_methods


@pytest.mark.parametrize(
    "space_class",
    [RiftSpace, StaticRiftSpace, CapabilityRiftSpace, CodegenRiftSpace],
    ids=["base", "static", "capability", "codegen"],
)
def test_every_room_command_list_ends_with_the_two_help_commands(space_class: type) -> None:
    """
    Verify every room's command list, the base room's included, ends with `describe_commands` and
    `describe_command` once each, keeps `run_command` and `tool_definitions` out, and that the room's
    `describe_commands()` covers exactly that list (GitHub #339).

    Args:
        space_class:
            Room class to build over a detached Rift double.

    Returns:
        None.
    """
    space = space_class(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")

    supported_methods = space.command_system.list_supported_command_methods()
    catalog = space.command_system.describe_commands()

    assert supported_methods[-2:] == ("describe_commands", "describe_command")
    assert supported_methods.count("describe_commands") == 1
    assert supported_methods.count("describe_command") == 1
    assert "run_command" not in supported_methods
    assert "tool_definitions" not in supported_methods
    assert tuple(entry["command"] for entry in catalog) == supported_methods


def test_command_system_can_delegate_conduit_introspection_helpers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify the shared command surface delegates the conduit introspection helpers.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
    )
    _attach_projection_backed_viewer(space, viewer)
    lesser = object()
    initiated = object()
    provider = object()
    contract_spell = object()
    resolution_state = object()
    owner_conduit = SimpleNamespace(
        get_lesser_conduit=lambda conduit_id: lesser,
        get_initiated_conduit=lambda conduit_id: initiated,
        get_provider_conduit=lambda conduit_id: provider,
        get_initiated_conduits=lambda: [initiated],
        get_provider_conduits=lambda: [provider],
        get_contracted_conduits=lambda: [("peer", provider)],
        get_spell_in_contracts=lambda spell_id: ("peer", contract_spell),
        get_spells_in_contract_by_conduit=lambda conduit_id: {
            "outbound": [("sha-1", contract_spell)]
        },
        get_spells_in_contract_by_conduit_name=lambda conduit_name: {
            "outbound": [("sha-1", contract_spell)]
        },
        describe_spells_in_conduit=lambda: [{"spell_id": "sha-1"}],
        get_resolution_state=lambda: resolution_state,
    )
    monkeypatch.setattr(
        type(space.command_system),
        "_get_conduit_by_id_locked",
        lambda self, conduit_id, *, frame_name=None: owner_conduit,
    )

    assert (
        space.command_system.get_lesser_conduit(
            "ops-conduit",
            "lesser-1",
            frame_name="ops",
        ) is lesser
    )
    assert (
        space.command_system.get_initiated_conduit(
            "ops-conduit",
            "peer",
            frame_name="ops",
        ) is initiated
    )
    assert (
        space.command_system.get_provider_conduit(
            "ops-conduit",
            "peer",
            frame_name="ops",
        ) is provider
    )
    assert space.command_system.get_initiated_conduits(
        "ops-conduit",
        frame_name="ops",
    ) == (initiated,)
    assert space.command_system.get_provider_conduits(
        "ops-conduit",
        frame_name="ops",
    ) == (provider,)
    assert space.command_system.get_contracted_conduits(
        "ops-conduit",
        frame_name="ops",
    ) == [("peer", provider)]
    assert space.command_system.get_spell_in_contracts(
        "ops-conduit",
        "sha-1",
        frame_name="ops",
    ) == ("peer", contract_spell)
    assert space.command_system.get_spells_in_contract_by_conduit(
        "ops-conduit",
        "peer",
        frame_name="ops",
    ) == {"outbound": [("sha-1", contract_spell)]}
    assert space.command_system.get_spells_in_contract_by_conduit_name(
        "ops-conduit",
        "peer-name",
        frame_name="ops",
    ) == {"outbound": [("sha-1", contract_spell)]}
    assert space.command_system.describe_spells_in_conduit(
        "ops-conduit",
        frame_name="ops",
    ) == [{"spell_id": "sha-1"}]
    assert (
        space.command_system.get_resolution_state(
            "ops-conduit",
            frame_name="ops",
        ) is resolution_state
    )


def test_command_system_can_delegate_spell_query_and_snapshot_helpers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify the shared command surface delegates spell query/snapshot helpers.

    Returns:
        None.
    """
    space = CapabilityRiftSpace(rift=_make_detached_rift_projection_owner(), owner_rift_id="rift-1", space_name="main")
    viewer = _build_descriptor_backed_viewer("ops")
    descriptor = viewer._get_required_frame_descriptor("ops")
    descriptor.upsert_conduit_record(
        ConduitRecord(
            conduit_id="ops-conduit",
            root_conduit_id="ops-conduit",
            frame_name="ops",
            origin_spellbook_id="ops-spellbook",
            payload=ConduitDescriptorPayload(
                conduit_name="root",
                conduit_state=ConduitState.normal,
                policy=Policies.default,
                peer_conduit_ids=tuple(),
            ),
        )
    )
    _replace_compiled_access_surface(
        viewer,
        "ops",
        command_frame_enabled=True,
        enabled_conduit_ids=("ops-conduit",),
    )
    _attach_projection_backed_viewer(space, viewer)
    spellspace = object()
    snapshot = {"conduit_id": "ops-conduit"}
    owner_conduit = SimpleNamespace(
        get_active_spellspace=lambda: spellspace,
        find_spell_id=lambda spellframe, spell_name, binding_name: "sha-1",
        find_spell_key=lambda spellframe, spell_name, binding_name: (
            spellframe,
            binding_name,
        ),
        get_spell_permissions=lambda spell_id: "create",
        snapshot_state=lambda: snapshot,
    )
    monkeypatch.setattr(
        type(space.command_system),
        "_get_conduit_by_id_locked",
        lambda self, conduit_id, *, frame_name=None: owner_conduit,
    )

    assert (
        space.command_system.get_active_spellspace(
            "ops-conduit",
            frame_name="ops",
        ) is spellspace
    )
    assert space.command_system.find_spell_id(
        "ops-conduit",
        "OpsFrame",
        "OpsSpell",
        "ops_binding",
        frame_name="ops",
    ) == "sha-1"
    assert space.command_system.find_spell_key(
        "ops-conduit",
        "OpsFrame",
        "OpsSpell",
        "ops_binding",
        frame_name="ops",
    ) == ("OpsFrame", "ops_binding")
    assert space.command_system.get_spell_permissions(
        "ops-conduit",
        "sha-1",
        frame_name="ops",
    ) == "create"
    assert space.command_system.snapshot_state(
        "ops-conduit",
        frame_name="ops",
    ) == snapshot


def test_rift_exposes_frame_link_contract_from_assigned_frames() -> None:
    """
    Verify a created Rift exposes the assigned-frame availability contract.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_target_frame_override(True)
    configuration.with_multiple_target_frames(True)
    configuration.with_max_target_frame_count(2)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    rift_configuration = nexus.create_rift_configuration()
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops_rift")
    rift.create_frame_link("ops")

    assert rift.list_assigned_frame_names() == ("ops",)


def test_rift_get_frame_viewer_returns_room_owned_viewer_from_assigned_frame_contract() -> None:
    """
    Verify a Rift can build a viewer directly from its assigned-frame contract.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_target_frame_override(True)
    configuration.with_multiple_target_frames(True)
    configuration.with_max_target_frame_count(2)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    rift_configuration = nexus.create_rift_configuration()
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops_rift")
    rift.create_frame_link("ops")

    viewer = rift.get_frame_viewer()

    viewer_metadata = rift._build_frame_viewer_metadata()

    assert viewer_metadata["rift_id"] == rift.id
    assert viewer._get_required_frame_descriptor("ops").frame_name == "ops"


def test_rift_can_target_frame_through_contract_after_nexus_validation() -> None:
    """
    Verify Rift engages a target frame through its contract after Nexus validation.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_target_frame_override(True)
    configuration.with_multiple_target_frames(True)
    configuration.with_max_target_frame_count(2)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    rift_configuration = nexus.create_rift_configuration()
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops_rift")

    rift.create_frame_link("ops")

    assert rift.get_frame_link_contract("ops").frame_name == "ops"


def test_nexus_can_register_and_list_named_frame_acl_configurations() -> None:
    """
    Verify Nexus can register and list named ACL configurations for one frame.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    named_configuration = FrameACLConfiguration.create_new_from_acl_configuration(
        nexus.get_current_frame_acl_configuration("default"),
        reason="named",
    )
    named_configuration.finalize()

    registered = nexus.register_named_frame_acl_configuration(
        "default",
        named_configuration,
        contract_name="ops_contract",
    )

    assert registered.frame_name == "default"
    assert nexus.get_named_frame_acl_configuration(
        "default",
        "ops_contract",
    ).to_json_dict() == named_configuration.to_json_dict()
    assert nexus.list_named_frame_acl_configuration_names("default") == [
        "default",
        "ops_contract",
    ]


def test_rift_create_frame_link_reads_default_beside_a_named_acl_contract(
) -> None:
    """
    Verify a frame link reads the frame's "default" contract, also while another named one is registered.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_target_frame_override(True)
    configuration.with_multiple_target_frames(True)
    configuration.with_max_target_frame_count(2)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    named_configuration = FrameACLConfiguration.create_new_from_acl_configuration(
        nexus.get_current_frame_acl_configuration("ops"),
        reason="named",
    )
    named_configuration.finalize()
    nexus.register_named_frame_acl_configuration(
        "ops",
        named_configuration,
        contract_name="partners",
    )

    rift = nexus.create_rift(rift_name="ops_rift")
    rift.create_frame_link("ops")

    viewer = rift.get_frame_viewer()

    assert rift.get_frame_link_contract("ops").get_selected_contract_name() == "default"
    assert viewer._get_required_frame_acl_configuration("ops").to_json_dict() == (
        nexus.get_current_frame_acl_configuration("ops").to_json_dict()
    )
    assert rift._build_frame_viewer_metadata()["contract_names_by_frame_name"] == {
        "ops": {
            "view": "default",
            "command": "default",
            "codegen": "default",
        }
    }


def test_rift_refresh_runtime_projections_rebuilds_room_owned_viewer_for_one_engaged_frame() -> None:
    """
    Verify Rift refresh rebuilds the room-owned viewer for one engaged frame.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_target_frame_override(True)
    configuration.with_multiple_target_frames(True)
    configuration.with_max_target_frame_count(2)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    rift_configuration = nexus.create_rift_configuration()
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops_rift")
    rift.create_frame_link("ops")

    first_viewer = rift.get_frame_viewer()
    rift.refresh_runtime_projections()
    viewer = rift.get_frame_viewer()

    assert viewer.list_frame_names() == ["ops"]
    assert viewer is first_viewer
    assert viewer.get_view_frame(frame_name="ops")._get_required_frame_descriptor() is (
        viewer._get_required_frame_descriptor("ops")
    )


def test_rift_attaches_room_owned_viewer_to_active_space_and_reads_it_back() -> None:
    """
    Verify targeting a frame attaches the room-owned viewer to the active
    space.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_target_frame_override(True)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    rift_configuration = nexus.create_rift_configuration().with_space_name("main")
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops_rift")
    rift.create_frame_link("ops")
    space = rift.space
    viewer = rift.get_frame_viewer()

    assert viewer is space.frame_viewer
    assert rift.get_frame_viewer() is viewer


def test_rift_space_frame_viewer_asset_exists_before_targeting() -> None:
    """
    Verify Rift exposes the durable viewer asset before any frame is targeted.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    rift = nexus.create_rift(rift_name="alpha")
    viewer = rift.get_frame_viewer()

    assert isinstance(viewer, FrameViewer)
    assert viewer.count_frames() == 0
    assert rift.get_frame_viewer() is viewer


def test_direct_rift_access_can_be_token_gated() -> None:
    """
    Verify direct live-Rift retrieval can be token-gated independently of
    creation.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_rift_access_token_required(True)
    configuration.with_rift_access_token("secret")
    nexus.activate(configuration)

    rift = nexus.create_rift(rift_name="alpha")

    with pytest.raises(ValueError, match="Valid Rift access token"):
        nexus.get_rift(rift.id)

    assert nexus.get_rift(rift.id, access_token="secret") is rift


@pytest.mark.parametrize("given", [None, "", "a-guess"])
def test_a_required_creation_token_that_was_never_set_refuses_everyone(given: Optional[str]) -> None:
    """
    Verify that requiring a creation token without setting one closes creation, whatever the caller passes.

    Args:
        given:
            The token the caller passes, or None for no token.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_creation_token_required(True)
    nexus.activate(configuration)

    with pytest.raises(ValueError, match="requires a token, but none is set"):
        nexus.create_rift(creation_token=given)

    assert nexus.list_rift_ids() == []


@pytest.mark.parametrize("given", [None, "", "a-guess"])
def test_a_required_access_token_that_was_never_set_refuses_everyone(given: Optional[str]) -> None:
    """
    Verify that requiring an access token without setting one closes direct retrieval, by id and by name.

    Args:
        given:
            The token the caller passes, or None for no token.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_rift_access_token_required(True)
    nexus.activate(configuration)
    rift = nexus.create_rift(rift_name="alpha")

    with pytest.raises(ValueError, match="requires a token, but none is set"):
        nexus.get_rift(rift.id, access_token=given)
    with pytest.raises(ValueError, match="requires a token, but none is set"):
        nexus.get_rift_by_name("alpha", access_token=given)


def test_a_set_creation_token_admits_only_itself() -> None:
    """
    Verify a set creation token keeps working as before: nothing and a wrong value are refused, the value passes.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_creation_token_required(True)
    configuration.with_creation_token("make-it")
    nexus.activate(configuration)

    for wrong in (None, "", "a-guess"):
        with pytest.raises(ValueError, match="Valid creation token is required"):
            nexus.create_rift(creation_token=wrong)

    assert nexus.create_rift(creation_token="make-it") is not None


def test_an_empty_token_that_was_set_counts_as_set() -> None:
    """
    Verify an empty string that was set is a token like any other: it passes, and no token doesn't.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_creation_token_required(True)
    configuration.with_creation_token("")
    nexus.activate(configuration)

    with pytest.raises(ValueError, match="Valid creation token is required"):
        nexus.create_rift()

    assert nexus.create_rift(creation_token="") is not None


def test_target_frame_allow_and_deny_lists_are_enforced() -> None:
    """
    Verify target-frame governance uses allow-list and deny-list policy with
    deny precedence.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_target_frame_override(True)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    configuration.with_denied_target_frame_names(("ops",))
    nexus.activate(configuration)

    blocked_rift = nexus.create_rift(rift_name="blocked")
    with pytest.raises(ValueError, match="denied"):
        blocked_rift.create_frame_link("ops")

    replacement_configuration = nexus.create_configuration()
    replacement_configuration.with_rift_creation_enabled(True)
    replacement_configuration.with_target_frame_override(True)
    replacement_configuration.with_allowed_target_frame_names(("default", "ops"))
    replacement_configuration.with_denied_target_frame_names(tuple())
    # An active Nexus refuses another configuration (0.2.8210): deactivate it,
    # then activate the replacement policy.
    nexus.deactivate()
    nexus.activate(replacement_configuration)
    _seed_frame_descriptor("ops")
    rift = nexus.create_rift(rift_name="allowed")
    rift.create_frame_link("ops")

    assert rift.list_assigned_frame_names() == ("ops",)


def test_static_rift_requires_target_frame_ai_profiles() -> None:
    """
    Verify AR refuses to attach to a target frame without AI profiles enabled.

    Returns:
        None.
    """
    _bind_target_frame_configuration("ops", rift_enabled=False)
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_target_frame_override(True)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)

    rift_configuration = nexus.create_rift_configuration().with_space_type(
        RiftSpaceType.static
    )
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops-static")

    with pytest.raises(ValueError, match="rift_enabled"):
        rift.create_frame_link("ops")


def test_codegen_rift_requires_target_frame_ai_native_enabled() -> None:
    """
    Verify codegen AR refuses frames that do not enable AI-native mode.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.dynamic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_target_frame_override(True)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)

    rift_configuration = nexus.create_rift_configuration().with_space_type(
        RiftSpaceType.codegen
    )
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops-codegen")

    with pytest.raises(ValueError, match="ai_native_enabled"):
        rift.create_frame_link("ops")


def test_codegen_rift_requires_dynamic_target_frame_system_state() -> None:
    """
    Verify codegen AR refuses frames that are not in dynamic system_state.

    Returns:
        None.
    """
    with pytest.raises(
        ValueError,
        match="ai_native_enabled requires system_state to be dynamic",
    ):
        _bind_target_frame_configuration(
            "ops",
            rift_enabled=True,
            ai_native_enabled=True,
            system_state=SystemState.automatic,
        )


def test_codegen_rift_can_attach_to_dynamic_ai_native_target_frame() -> None:
    """
    Verify codegen AR attaches successfully when the target frame is fully
    eligible.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=True,
        system_state=SystemState.dynamic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_target_frame_override(True)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    rift_configuration = nexus.create_rift_configuration().with_space_type(
        RiftSpaceType.codegen
    )
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops-codegen")
    rift.create_frame_link("ops")

    assert rift.list_assigned_frame_names() == ("ops",)
    assert rift.configuration.get_property("space_type") == RiftSpaceType.codegen


def test_static_rift_can_attach_to_automatic_target_frame_when_rift_enabled() -> None:
    """
    Verify static AR can attach to an automatic frame when AI profiles are
    enabled.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_target_frame_override(True)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)
    _seed_frame_descriptor("ops")

    rift_configuration = nexus.create_rift_configuration().with_space_type(
        RiftSpaceType.static
    )
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="ops-static")
    rift.create_frame_link("ops")

    assert rift.list_assigned_frame_names() == ("ops",)
    assert rift.configuration.get_property("space_type") == RiftSpaceType.static


def test_target_frame_requires_existing_descriptor_truth() -> None:
    """
    Verify a frame cannot be targeted until descriptor truth exists for it.

    Returns:
        None.
    """
    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_target_frame_override(True)
    configuration.with_allowed_target_frame_names(("default", "ops"))
    nexus.activate(configuration)

    rift = nexus.create_rift(rift_name="ops-static")

    with pytest.raises(ValueError, match="has no descriptor"):
        rift.create_frame_link("ops")


def test_shared_and_private_nexus_frames_are_realized_only_on_request() -> None:
    """
    Verify shared and one-per-workspace Nexus frames are realized only on
    explicit request.

    Returns:
        None.
    """
    shared_nexus = _create_enabled_nexus()
    shared_rift = shared_nexus.create_rift(rift_name="shared")
    assert "aetheric_frame_system" not in Aether()._aetheric_frames
    shared_conduit = shared_rift.create_nexus_frame()
    assert shared_conduit.name == "root"
    assert shared_conduit._aetheric_frame_name == "aetheric_frame_system"
    assert shared_rift.get_nexus_frame() is shared_nexus.get_nexus_frame_for_rift(shared_rift.id)

    isolated_nexus = Nexus()
    configuration = isolated_nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("one_per_workspace")
    configuration.with_max_nexus_frame_count(2)
    # Nexus is a singleton: this is the shared Nexus above, still active. An active
    # Nexus refuses another configuration (0.2.8210), so deactivate it first.
    isolated_nexus.deactivate()
    isolated_nexus.activate(configuration)

    isolated_rift = isolated_nexus.create_rift(rift_name="isolated")
    private_frame_name = "aetheric_frame_system:{0}".format(isolated_rift.id)
    assert private_frame_name not in Aether()._aetheric_frames
    private_conduit = isolated_rift.create_nexus_frame()
    assert private_conduit.name == "root"
    assert private_conduit._aetheric_frame_name == private_frame_name


def test_rift_create_frame_link_rejects_other_private_nexus_frame_in_one_per_workspace_mode(
) -> None:
    """
    Verify one-per-workspace topology is enforced during frame-link creation.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_nexus_frame_mode("one_per_workspace")
    configuration.with_max_nexus_frame_count(3)
    nexus.activate(configuration)

    owner_rift = nexus.create_rift(rift_name="owner")
    other_rift = nexus.create_rift(rift_name="other")
    owner_conduit = owner_rift.create_nexus_frame()
    other_conduit = other_rift.create_nexus_frame()

    owner_rift.create_frame_link(owner_conduit._aetheric_frame_name)

    with pytest.raises(ValueError, match="only access its own private Nexus frame"):
        owner_rift.create_frame_link(other_conduit._aetheric_frame_name)


def test_shared_nexus_frame_survives_until_last_rift_is_removed() -> None:
    """
    Verify the shared Nexus frame stays alive until the last attached Rift is
    removed.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    aether = Aether()
    first = nexus.create_rift(rift_name="first")
    second = nexus.create_rift(rift_name="second")
    shared_frame_name = "aetheric_frame_system"

    shared = first.create_nexus_frame()
    assert second.get_nexus_frame() is shared

    assert shared_frame_name in aether._aetheric_frames

    nexus.remove_rift(first.id)
    assert shared_frame_name in aether._aetheric_frames

    nexus.remove_rift(second.id)
    assert shared_frame_name not in aether._aetheric_frames
    assert nexus.frame_manager.exists(shared_frame_name) is False


def test_one_per_workspace_nexus_frame_is_removed_with_its_rift() -> None:
    """
    Verify a one-per-workspace Nexus frame is disposed when its owning Rift is
    removed.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("one_per_workspace")
    configuration.with_max_nexus_frame_count(2)
    nexus.activate(configuration)

    rift = nexus.create_rift(rift_name="isolated")
    frame_name = rift.create_nexus_frame()._aetheric_frame_name

    assert frame_name in Aether()._aetheric_frames

    nexus.remove_rift(rift.id)

    assert frame_name not in Aether()._aetheric_frames
    assert nexus.frame_manager.exists(frame_name) is False


def test_external_aether_frame_cleanup_clears_nexus_frame_manager_state() -> None:
    """
    Verify direct Aether frame disposal clears the corresponding manager-owned
    Nexus frame state.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    rift = nexus.create_rift(rift_name="alpha")
    frame_name = rift.create_nexus_frame()._aetheric_frame_name

    assert nexus.frame_manager.exists(frame_name) is True

    nexus._aether._ensure_frame(frame_name).cleanup()

    assert nexus.frame_manager.exists(frame_name) is False


def test_shared_mode_exposes_the_same_frame_to_any_rift_while_create_stays_strict() -> None:
    """
    Verify shared mode returns the same Nexus frame to all Rifts.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    first = nexus.create_rift(rift_name="first")
    second = nexus.create_rift(rift_name="second")

    created = first.create_nexus_frame()

    assert second.get_nexus_frame() is created
    with pytest.raises(ValueError, match="already exists"):
        second.create_nexus_frame()


def test_one_per_workspace_mode_rejects_other_rift_frame_access() -> None:
    """
    Verify one-per-workspace mode only returns the calling Rift's private
    Nexus frame.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("one_per_workspace")
    configuration.with_max_nexus_frame_count(3)
    nexus.activate(configuration)

    first = nexus.create_rift(rift_name="first")
    second = nexus.create_rift(rift_name="second")
    second_conduit = second.create_nexus_frame()

    with pytest.raises(ValueError, match="private Nexus frame"):
        nexus.get_nexus_frame_for_rift(
            first.id,
            frame_name=second_conduit._aetheric_frame_name,
        )


def test_one_per_workspace_mode_rejects_immutable_private_frame_creation() -> None:
    """
    Verify one-per-workspace mode forbids immutable private Nexus frames.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("one_per_workspace")
    configuration.with_max_nexus_frame_count(3)
    nexus.activate(configuration)

    rift = nexus.create_rift(rift_name="isolated")

    with pytest.raises(ValueError, match="cannot be immutable"):
        nexus.create_nexus_frame_for_rift(rift.id, immutable=True)


def test_indexed_mode_allows_shared_lookup_by_explicit_name() -> None:
    """
    Verify indexed mode allows a Rift to request another indexed frame by name.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("indexed")
    configuration.with_max_nexus_frame_count(4)
    nexus.activate(configuration)

    first = nexus.create_rift(rift_name="first")
    second = nexus.create_rift(rift_name="second")

    with pytest.raises(ValueError, match="explicit frame_name"):
        first.get_nexus_frame()

    shared_conduit = first.create_nexus_frame(frame_name="ops")
    looked_up_conduit = second.get_nexus_frame(frame_name="ops")

    assert looked_up_conduit is shared_conduit
    assert "ops" in second.list_accessible_nexus_frame_names()


def test_indexed_mode_can_create_explicit_new_frame() -> None:
    """
    Verify indexed mode can create a new named Nexus frame explicitly.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("indexed")
    configuration.with_max_nexus_frame_count(4)
    nexus.activate(configuration)

    rift = nexus.create_rift(rift_name="builder")
    created_conduit = rift.create_nexus_frame(frame_name="ops", immutable=True)

    assert nexus.frame_manager.exists("ops") is True
    assert rift.get_nexus_frame("ops") is created_conduit
    assert "ops" in rift.list_accessible_nexus_frame_names()


def test_viewer_lists_linked_nexus_and_non_nexus_frame_names_separately() -> None:
    """
    Verify the viewer separates linked frames from accessible Nexus and
    non-Nexus frame names.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("indexed")
    configuration.with_max_nexus_frame_count(4)
    configuration.with_allowed_target_frame_names(("managed", "ops", "blocked"))
    nexus.activate(configuration)

    rift = nexus.create_rift(rift_name="alpha")
    rift.create_nexus_frame(frame_name="managed")
    _bind_target_frame_configuration("ops", rift_enabled=True)
    _seed_frame_descriptor("ops")
    _bind_target_frame_configuration("blocked", rift_enabled=False)
    _seed_frame_descriptor("blocked")

    viewer = rift.space.frame_viewer

    assert viewer.list_frame_names() == []
    assert viewer.list_linked_frame_names() == []
    assert viewer.list_nexus_frame_names() == ["managed"]
    assert viewer.list_non_nexus_frame_names() == ["ops"]


def test_codegen_room_filters_non_nexus_frame_names_by_runtime_requirements() -> None:
    """
    Verify non-Nexus frame discovery respects the requesting Rift room posture.

    Returns:
        None.
    """
    nexus = Nexus()
    nexus_configuration = nexus.create_configuration()
    nexus_configuration.with_rift_creation_enabled(True)
    nexus_configuration.with_direct_rift_access(True)
    nexus_configuration.with_allowed_target_frame_names(("ops", "forge"))
    nexus.activate(nexus_configuration)

    rift_configuration = nexus.create_rift_configuration()
    rift_configuration.with_space_type(RiftSpaceType.codegen)
    rift = nexus.create_rift(configuration=rift_configuration, rift_name="cg")

    _bind_target_frame_configuration(
        "ops",
        rift_enabled=True,
        ai_native_enabled=False,
        system_state=SystemState.automatic,
    )
    _seed_frame_descriptor("ops")
    _bind_target_frame_configuration(
        "forge",
        rift_enabled=True,
        ai_native_enabled=True,
        system_state=SystemState.dynamic,
    )
    _seed_frame_descriptor("forge")

    assert rift.list_accessible_non_nexus_frame_names() == ("forge",)
    assert rift.space.frame_viewer.list_non_nexus_frame_names() == ["forge"]


def test_command_system_surfaces_frame_link_and_nexus_root_conduit_helpers() -> None:
    """
    Verify the shared command surface can link frames and return rooted Nexus
    conduits without returning frame objects.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("indexed")
    configuration.with_max_nexus_frame_count(4)
    configuration.with_allowed_target_frame_names(("ops", "managed"))
    nexus.activate(configuration)

    _bind_target_frame_configuration("ops", rift_enabled=True)
    _seed_frame_descriptor("ops")

    rift = nexus.create_rift(rift_name="alpha")
    command_system = rift.space.command_system

    command_system.link_frame("ops")

    assert "ops" in rift.list_assigned_frame_names()
    assert "link_frame" in command_system.list_supported_command_methods()
    assert "get_nexus_frame" in command_system.list_supported_command_methods()

    created_conduit = rift.create_nexus_frame(frame_name="managed")

    assert command_system.get_nexus_frame("managed") is created_conduit


def test_direct_rift_construction_is_not_the_normal_registry_path() -> None:
    """
    Verify directly constructing a Rift does not register it automatically.

    Returns:
        None.
    """
    nexus = _create_enabled_nexus()
    configuration = nexus.create_rift_configuration()
    configuration.finalize()
    rift = Rift(
        nexus,
        configuration=configuration,
        rift_name="manual",
    )

    assert nexus.has_rift(rift.id) is False
    assert rift.is_registered is False


def test_direct_rift_construction_requires_configured_enabled_nexus() -> None:
    """
    Verify direct Rift construction fails fast unless Nexus is configured and
    enabled.

    Returns:
        None.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    rift_configuration = RiftConfiguration().with_defaults().finalize()

    with pytest.raises(RuntimeError, match="configured Nexus"):
        Rift(
            nexus,
            configuration=rift_configuration,
            rift_name="manual",
        )

    nexus.activate(configuration)
    nexus.deactivate()
    with pytest.raises(RuntimeError, match="enabled Nexus"):
        Rift(
            nexus,
            configuration=rift_configuration,
            rift_name="manual",
        )


def test_direct_rift_construction_requires_nexus_argument() -> None:
    """
    Verify direct Rift construction fails if no Nexus is passed in.

    Returns:
        None.
    """
    configuration = RiftConfiguration().with_defaults().finalize()

    with pytest.raises(TypeError, match="nexus cannot be None"):
        Rift(
            None,
            configuration=configuration,
            rift_name="manual",
        )







