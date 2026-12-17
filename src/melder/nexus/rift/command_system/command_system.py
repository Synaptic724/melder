import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, Callable, ClassVar, Dict, List, Literal, Mapping, Optional, Tuple
if TYPE_CHECKING:
    from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
    from melder.aether.conduit.conduit import Conduit
    from melder.aether.spellbook.spell import Spell
    from melder.nexus.acl.frame_acl_compiled_access_surface import (
        CompiledFrameACLAccessSurface,
    )
    from melder.nexus.frame_descriptor.spell_record import SpellRecord
    from melder.nexus.rift.rift import Rift
    from melder.nexus.rift.rift_space.devops_system.rift_devops_system import RiftDevOpsSystem
    from melder.nexus.rift.rift_space.rift_space import RiftSpace
    from melder.nexus.rift.rift_space.workstation import Workstation

from melder.aether.aether import Aether
from melder.nexus.rift.command_system.command_catalog import CommandCatalog
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder


class CommandSystem(Cleanable):
    """
    Internal

    Room-local shared command infrastructure plus common read/target helpers.

    Purpose:
        Provide shared command infrastructure above the viewer/workstation
        split without owning every room-specific command vocabulary.

    Contract:
        - Uses the owning `Rift` command projections as the shared command
          substrate.
        - Enforces compiled command ACL state on direct fetch paths before
          exposing frame/conduit/spell runtime objects.
        - Uses the owned workstation for active-target attribute/method getters
          and method execution.
        - Does not store results itself. Callers that want persistence must
          bind returned values into the workstation explicitly.
        - Leaves room-owned topology mutation and spell activation commands to
          room-specific subclasses instead of pretending every room owns the
          same broad public surface.
        - Gives every room a command line read from its commands' live
          signatures and docstrings through `CommandCatalog` (GitHub #339):
          `describe_commands()` and `describe_command(name)`, which are in
          every room's command list, at its end; `run_command(name,
          arguments)`, which dispatches only a name in that list and refuses a
          bad call with a refusal payload instead of raising; and
          `tool_definitions()`. The list itself is
          `_list_supported_command_methods_tuple()`, which each room
          subclass overrides.
        - Serves the DevOps commands `devops_list_incidents` and
          `devops_validate_pending` through the `RiftDevOpsSystem` its room
          attaches (`attach_devops_system`; the capability and codegen rooms
          do, the static room does not); each room's list decides which of
          the two it serves (GitHub #380).

    Lifecycle:
        Owned by one `RiftSpace`. Cleanup drops references to the owning room
        and workstation but does not clean those children itself.

    Threading:
        Room-confined: it holds no cross-room state, and the ACL projections it
        enforces against are refreshed by the owning Rift. Every public command
        holds a `RiftGate` ticket for its whole run: it is admitted before it
        enters the room's action-hook scope and releases the ticket only after
        its post-hooks and its memory record, so a removal or an ACL refresh
        waiting on the room never tears down or swaps under a command's own
        exit (GitHub #274, step 3); a command nested in another call of the same
        Rift passes by re-entry. Most commands also do their work under the
        command lock (`self._lock`), so those commands take turns within one
        room. The target commands -
        `get_target_attribute`, `get_target_method` and `execute_target_method` -
        take no command lock: reading an attribute or calling a method of the
        target runs agent code, the workstation's own lock covers the target
        lookup, and agents sharing the room must not wait on each other's
        target code (GitHub #274, W5). (Corrected 2026-11-08: this said the
        class takes no lock of its own.)

    Registration:
        MELDER KERNEL. The three postures are melder-internal and constructed by their
        owning room (for example `CapabilityRiftSpace` builds
        `CapabilityCommandSystem`), with no user injection seam.

    Subsystem Context:
        The MEDIATED command layer above the viewer/workstation split.
        `FrameViewer` answers read questions, `Workstation` holds bindings and
        the active target, and this class is the controlled surface through
        which getters and executes actually run. Room-specific subclasses add
        the vocabulary that does not belong to every room.

    System Context:
        Two rules define this class and both are about refusing convenience.
        First, ACL IS ENFORCED ON THE DIRECT FETCH PATH - compiled command ACL
        state is checked BEFORE any frame, conduit, or spell runtime object is
        exposed. Checking after would mean the object had already escaped.
        Second, IT DOES NOT STORE RESULTS. A caller that wants persistence must
        bind the returned value into the workstation explicitly. Auto-storing
        would make every read silently extend object lifetime and quietly
        populate a room's canvas with things nobody chose to keep.
        The subclass split exists because pretending every room owns the same
        broad public surface is exactly the lie the room modes exist to prevent:
        `CapabilityCommandSystem` owns topology mutation and direct activation,
        `StaticCommandSystem` owns live-only retrieval and reuse-only
        activation, and `CodegenCommandSystem` owns the validate/execute seams
        plus the full research command family.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Room-local shared command infrastructure plus common read/target
        helpers. Melder kernel machinery: read it to understand the runtime, do not drive it
        directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_owner_space_id",
        "_lock",
        "_rift",
        "_space",
        "_workstation",
        "_devops_system",
    ]
    _DENIED_RAW_RUNTIME_OBJECT_ACCESS_METHOD_NAMES: frozenset[str] = frozenset()
    _RAW_RUNTIME_OBJECT_ACCESS_DENIED_MESSAGE_TEMPLATE: str = (
        "Command surface does not allow raw runtime-object access method '{0}'."
    )
    # The shared command vocabulary every room built on this base carries, in presentation order.
    _SHARED_COMMAND_METHOD_NAMES: ClassVar[Tuple[str, ...]] = (
        "link_frame",
        "get_nexus_frame",
        "describe_spells_in_conduit",
        "get_resolution_state",
        "get_active_spellspace",
        "find_spell_id",
        "find_spell_key",
        "get_spell_permissions",
        "snapshot_state",
        "get_spell_by_source_id",
        "get_spell_by_index_id",
        "get_spell_by_spell_id",
        "get_target_attribute",
        "get_target_method",
        "execute_target_method",
    )
    # The help commands, appended at the END of every room's command list so the existing order is unchanged.
    _HELP_COMMAND_METHOD_NAMES: ClassVar[Tuple[str, ...]] = (
        "describe_commands",
        "describe_command",
    )
    # The DevOps read, served by the capability room: its commands meet incidents but leave no owed check (GitHub #380).
    _DEVOPS_READ_COMMAND_METHOD_NAMES: ClassVar[Tuple[str, ...]] = (
        "devops_list_incidents",
    )
    # Both DevOps commands, served by the codegen room, whose code can notch and bind (GitHub #380).
    _DEVOPS_COMMAND_METHOD_NAMES: ClassVar[Tuple[str, ...]] = (
        "devops_list_incidents",
        "devops_validate_pending",
    )
    _aether = Aether()

    def __init__(
            self,
            *,
            rift: Rift,
            space: RiftSpace,
            workstation: Workstation,
    ) -> None:
        """
        Internal

        Initialize one room-local command system.

        Contract:
            - Starts with no DevOps system: the capability and codegen rooms
              attach theirs after their own initialization
              (`attach_devops_system`); the static room attaches none.

        Args:
            rift:
                Owning `Rift` that manages applied projection state.
            space:
                Owning `RiftSpace`.
            workstation:
                Room-local workstation owned by the same space.

        Returns:
            None.

        Raises:
            TypeError:
                If `space` or `workstation` is None.
        """
        super().__init__()
        if rift is None:
            raise TypeError("rift cannot be None.")
        if space is None:
            raise TypeError("space cannot be None.")
        if workstation is None:
            raise TypeError("workstation cannot be None.")
        type(self)._aether = Aether()
        self._id: str = IDBuilder.create_id()
        self._owner_space_id: str = space.space_id
        self._lock: threading.RLock = threading.RLock()
        self._rift: Rift = rift
        self._space: RiftSpace = space
        self._workstation: Workstation = workstation
        # The room's DevOps system; None until the room attaches one (the static room never does).
        self._devops_system: Optional[RiftDevOpsSystem] = None

    def cleanup(self) -> None:
        """
        Internal

        Idempotently clear command-system-owned references.

        Contract:
            - Safe to call more than once.
            - Clears only command-system-owned references.
            - Does not cleanup the owning `RiftSpace` or its workstation,
              because those remain owned by the room itself.
            - Drops the reference to the room's DevOps system without
              cleaning it; the room owns and cleans it.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            del self._owner_space_id
            del self._rift
            del self._space
            del self._workstation
            del self._devops_system
            del self._id
        del self._lock

    @property
    def command_system_id(self) -> str:
        """
        Return the stable command-system identifier.

        Returns:
            str: Stable command-system id.
        """
        self.check_cleaned()
        with self._lock:
            return self._id

    @property
    def owner_space_id(self) -> str:
        """
        Return the owning room identifier.

        Returns:
            str: Owning `RiftSpace` id.
        """
        self.check_cleaned()
        with self._lock:
            return self._owner_space_id

    def attach_devops_system(self, devops_system: RiftDevOpsSystem) -> None:
        """
        Internal

        Attach the room-owned `RiftDevOpsSystem` after room initialization.

        Contract:
            - The capability and codegen rooms attach theirs once, right after
              their base initialization; the static room attaches none, so its
              DevOps commands - which it does not list - refuse.
            - The room keeps ownership: this command system never cleans the
              DevOps system and only drops its reference at cleanup.

        Args:
            devops_system:
                The DevOps system owned by the same room.

        Returns:
            None.

        Raises:
            TypeError:
                If `devops_system` is None.
            RuntimeError:
                If this command system has been cleaned.
        """
        self.check_cleaned()
        if devops_system is None:
            raise TypeError("devops_system cannot be None.")
        with self._lock:
            self._devops_system = devops_system

    def _require_devops_system(self) -> RiftDevOpsSystem:
        """
        Return the room's attached `RiftDevOpsSystem`, or refuse.

        Contract:
            - Reads the attached system; the caller holds the command lock.

        Returns:
            RiftDevOpsSystem: The room-owned DevOps system.

        Raises:
            RuntimeError:
                If no DevOps system is attached - the static room, which serves
                no DevOps command.
        """
        if self._devops_system is None:
            raise RuntimeError(
                "This room has no DevOps system: DevOps commands are served by capability and codegen rooms."
            )
        return self._devops_system

    def _get_conduit_by_id_locked(
            self,
            conduit_id: str,
            *,
            frame_name: str,
    ) -> Conduit:
        """
        Resolve one conduit object while the command lock is already held.

        Contract:
            - Enforces raw-runtime access, frame command enablement, and
              conduit-level ACL checks before touching Aether runtime state.
            - Resolves through `Aether.get_conduit_by_id`, which covers the
              frame's live roots and their attached lesser lineage, named or
              anonymous, at any depth.
            - Keeps this surface's errors: a missing frame raises the frame
              error from `_get_required_runtime_frame`, and an id that is not
              live in the frame raises "Conduit id '<id>' was not found in
              frame '<frame>'." chained from Aether's error.
            - Requires the caller to hold `self._lock`.

        Args:
            conduit_id:
                Conduit id to resolve.
            frame_name:
                Resolved hosted frame name.

        Returns:
            object: Live conduit object or matching lesser conduit object.

        Raises:
            ValueError:
                If runtime-object access is denied, the frame/conduit ACL gate
                fails, or the conduit cannot be found in the frame.
        """
        self._assert_raw_runtime_object_access_allowed("get_conduit_by_id")
        self._assert_frame_command_enabled(frame_name)
        self._assert_conduit_command_enabled(
            conduit_id,
            frame_name=frame_name,
        )
        try:
            return self._aether.get_conduit_by_id(
                conduit_id,
                frame_name,
            )
        except ValueError as error:
            # Re-raise in this surface's wording: the frame error first, else the id error.
            self._get_required_runtime_frame(frame_name)
            raise ValueError(
                "Conduit id '{0}' was not found in frame '{1}'.".format(
                    conduit_id,
                    frame_name,
                )
            ) from error

    def _get_conduit_by_name_locked(
            self,
            conduit_name: str,
            *,
            frame_name: str,
    ) -> Conduit:
        """
        Resolve the exact authorized identity published under a conduit name.

        Contract:
            The caller holds the command lock. Raw/frame access precedes published
            selection; the existing ID resolver enforces the selected ID's ACL and
            searches root and lesser runtime scopes. Never resolve a second time
            by name: a released name may already identify an unauthorized new ID.
            Reject same-shell reuse under a different name. The returned object is
            borrowed; this does not grant a lease or prevent subsequent cleanup.

        Args:
            conduit_name: Exact published name of an active root or lesser scope.
            frame_name: Resolved frame whose command projection supplies authority.

        Returns:
            Conduit: Live scope matching the selected ID and requested name.

        Raises:
            ValueError: Access denied, name missing/ambiguous, ID retired or the
                live name changed during lookup. Refresh/retry against current state.
            RuntimeError: The selected conduit was cleaned during the borrowed read.
        """
        self._assert_raw_runtime_object_access_allowed("get_conduit_by_name")
        self._assert_frame_command_enabled(frame_name)
        conduit_id = self._get_required_published_conduit_id_by_name(
            conduit_name, frame_name=frame_name,
        )
        conduit = self._get_conduit_by_id_locked(conduit_id, frame_name=frame_name)
        if conduit.name != conduit_name:
            raise ValueError(
                f"Conduit name '{conduit_name}' changed during lookup in frame '{frame_name}'. "
                "Retry discovery against the current named scope."
            )
        return conduit

    def _get_spell_by_index_id_locked(
            self,
            spell_index_id: str,
            *,
            frame_name: str,
    ) -> object:
        """
        Resolve one spell runtime object by stable spell-index id while the command
        lock is already held.

        Contract:
            - Enforces raw-runtime access plus frame/spell command ACL checks
              before touching runtime conduit state.
            - Resolves through the command projection descriptor truth rather
              than viewer state.
            - Requires the caller to hold `self._lock`.

        Args:
            spell_index_id:
                Stable SpellIndex spell-index id to resolve.
            frame_name:
                Resolved hosted frame name.

        Returns:
            object: Live spell runtime object.

        Raises:
            ValueError:
                If the spell-index id is empty, unpublished, command-disabled, or
                not found in the owner spellbooks for the frame.
        """
        if not spell_index_id:
            raise ValueError("spell_index_id cannot be empty.")
        self._assert_raw_runtime_object_access_allowed(
            "get_spell_by_index_id"
        )
        self._assert_frame_command_enabled(frame_name)
        self._assert_spell_command_enabled(
            spell_index_id,
            frame_name=frame_name,
        )
        descriptor = self._rift._get_required_command_projection(
            frame_name
        ).frame_descriptor
        matching_spell_records = [
            spell_record
            for spell_record in descriptor.spell_records_by_key.values()
            if spell_record.spell_index_id == spell_index_id
        ]
        if len(matching_spell_records) == 0:
            raise ValueError(
                "Spell index id '{0}' was not found in frame '{1}'.".format(
                    spell_index_id,
                    frame_name,
                )
            )
        for spell_record in matching_spell_records:
            owner_conduit_id = spell_record.owner_conduit_id
            if not owner_conduit_id:
                continue
            owner_conduit = self._get_conduit_by_id_locked(
                owner_conduit_id,
                frame_name=frame_name,
            )
            spell = owner_conduit.get_spell_by_index_id(spell_index_id)
            if spell is not None:
                return spell
        raise ValueError(
            "Spell index id '{0}' was not found in the owner spellbooks for frame '{1}'.".format(
                spell_index_id,
                frame_name,
            )
        )

    def _get_spell_by_record_locked(
            self,
            spell_record: SpellRecord,
            *,
            frame_name: str,
    ) -> Spell:
        """
        Resolve the Spell one published record names while the command lock is
        already held.

        Purpose:
            The exact counterpart of `_get_spell_by_index_id_locked`: a record
            names one spell by its spell_id, and this returns that spell - active
            or parked - from the Spellbook of the record's owner conduit, never
            the spell the record's SpellIndex has active.

        Contract:
            - Enforces the frame command gate and the spell-index ACL of the
              record's index before touching runtime state, then resolves the
              owner conduit through `_get_conduit_by_id_locked`, which applies the
              conduit ACL.
            - Reads the owner's Spellbook with `find_spell_by_spell_id`, a
              lock-free read of its two id maps; the Spell returned is borrowed.
            - Requires the caller to hold `self._lock`.

        Args:
            spell_record:
                Published spell record whose spell should be returned.
            frame_name:
                Resolved hosted frame name.

        Returns:
            Spell: The spell the record's spell_id names.

        Raises:
            ValueError:
                If command ACL denies frame, spell or conduit access, if the record
                has no owner conduit, if the owner conduit has no Spellbook, or if
                that Spellbook no longer holds the spell_id.
        """
        source_id = "{0}:{1}".format(
            spell_record.origin_spellbook_id,
            spell_record.spell_id,
        )
        self._assert_frame_command_enabled(frame_name)
        self._assert_spell_command_enabled(
            spell_record.spell_index_id,
            frame_name=frame_name,
        )
        owner_conduit_id = spell_record.owner_conduit_id
        if not owner_conduit_id:
            raise ValueError(
                "Spell '{0}' has no owner conduit in frame '{1}'.".format(
                    source_id,
                    frame_name,
                )
            )
        owner_conduit = self._get_conduit_by_id_locked(
            owner_conduit_id,
            frame_name=frame_name,
        )
        spellbook = owner_conduit._spellbook
        if spellbook is None:
            raise ValueError(
                "Owner conduit for spell '{0}' has no spellbook.".format(
                    spell_record.spell_id
                )
            )
        spell = spellbook.find_spell_by_spell_id(spell_record.spell_id)
        if spell is not None:
            return spell
        raise ValueError(
            "Spell '{0}' was not found in the owner spellbook for frame '{1}'.".format(
                source_id,
                frame_name,
            )
        )

    def _get_target_method(
            self,
            method_name: str,
    ) -> Callable[..., object]:
        """
        Resolve one callable from the current workstation target.

        Contract:
            - Takes no command lock: the workstation's own lock covers the
              target lookup, and the attribute read can run agent code (a
              property), which must not run under a Melder lock (GitHub #274,
              W5). Renamed from `_get_target_method_locked`, which required the
              command lock, when that requirement went.
            - Enforces the same validation contract as
              `get_target_method(...)`.

        Args:
            method_name:
                Method name to resolve from the active workstation target.

        Returns:
            Callable[..., object]: Bound callable from the current target.

        Raises:
            ValueError:
                If `method_name` is empty.
            AttributeError:
                If the current target does not expose the requested attribute.
            RuntimeError:
                If the resolved attribute is not callable.
        """
        if not method_name:
            raise ValueError("method_name cannot be empty.")
        target = self._workstation.get_target()
        method = getattr(target, method_name)
        if not callable(method):
            raise RuntimeError(
                "Target attribute '{0}' is not callable.".format(method_name)
            )
        return method

    def _list_supported_command_methods_tuple(self) -> Tuple[str, ...]:
        """
        Return this room's command list without any gate or room-policy
        filtering.

        Contract:
            - Acts as the single source of truth for the room's command list:
              `list_supported_command_methods()` returns it inside its gate,
              and `run_command`, `describe_commands`, `describe_command` and
              `tool_definitions` serve exactly these names.
            - The base surface is the shared vocabulary
              (`_SHARED_COMMAND_METHOD_NAMES`) followed by the two help
              commands (`_HELP_COMMAND_METHOD_NAMES`). Each room subclass
              overrides this method with its own composition, the help
              commands always last (GitHub #339).
            - Returns stable presentation order for discovery/reporting.
            - Does not perform gating, memory emission, or room-specific
              filtering; reads class constants only, so it takes no lock.

        Returns:
            Tuple[str, ...]: The room's command-method names in stable order.
        """
        return self._SHARED_COMMAND_METHOD_NAMES + self._HELP_COMMAND_METHOD_NAMES


    def describe_spells_in_conduit(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        """
        Return the spell description payloads exposed by one conduit.

        Purpose:
            Provide a structured spell-description surface for one runtime
            conduit through the shared command API.

        Contract:
            - Resolves the conduit through command ACL and descriptor truth
              before touching runtime conduit state.
            - Returns the lower conduit runtime's current spell description
              payloads as a list without additional filtering.
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            conduit_id:
                Conduit id whose spell descriptions should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            List[dict[str, Any]]: Runtime spell description payloads for the
            conduit.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="describe_spells_in_conduit",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.describe_spells_in_conduit()

    def get_resolution_state(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the conduit-scoped resolution state for one conduit.

        Purpose:
            Expose the lower conduit runtime's current resolution-state object
            through the shared command surface.

        Contract:
            - Resolves the conduit through command ACL and descriptor truth
              before touching runtime conduit state.
            - Returns the live lower-runtime resolution-state object directly.
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            conduit_id:
                Conduit id whose resolution state should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Live conduit-scoped resolution-state object.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_resolution_state",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_resolution_state()

    def get_active_spellspace(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the active spellspace for one conduit, if any.

        Purpose:
            Expose the lower conduit runtime's active spellspace surface
            through the shared command API.

        Contract:
            - Resolves the conduit through command ACL and descriptor truth
              before touching runtime conduit state.
            - Returns the currently active spellspace object or whatever the
              lower runtime exposes for the no-active-spellspace case.
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            conduit_id:
                Conduit id whose active spellspace should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Active spellspace object or lower-runtime sentinel value.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_active_spellspace",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_active_spellspace()

    def find_spell_id(
            self,
            conduit_id: str,
            spellframe: str,
            spell_name: str,
            binding_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the current spell id resolved from logical spell identifiers.

        Purpose:
            Mirror the lower conduit spell-id lookup on the shared command
            surface using logical spell identity fields.

        Contract:
            - Resolves the conduit through command ACL and descriptor truth
              before touching runtime conduit state.
            - Defers lookup semantics to the lower conduit runtime instead of
              re-implementing spell identity matching in the command layer.
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            conduit_id:
                Conduit id whose spell inventory should be queried.
            spellframe:
                Logical spellframe key.
            spell_name:
                Logical spell name.
            binding_name:
                Logical binding name.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Current spell id resolved by the lower conduit runtime.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="find_spell_id",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.find_spell_id(spellframe, spell_name, binding_name)

    def find_spell_key(
            self,
            conduit_id: str,
            spellframe: str,
            spell_name: str,
            binding_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the spellbook key resolved from logical spell identifiers.

        Purpose:
            Mirror the lower conduit spellbook-key lookup on the shared command
            surface using logical spell identity fields.

        Contract:
            - Resolves the conduit through command ACL and descriptor truth
              before touching runtime conduit state.
            - Defers lookup semantics to the lower conduit runtime instead of
              re-implementing spell identity matching in the command layer.
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            conduit_id:
                Conduit id whose spell inventory should be queried.
            spellframe:
                Logical spellframe key.
            spell_name:
                Logical spell name.
            binding_name:
                Logical binding name.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Spellbook key resolved by the lower conduit runtime.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="find_spell_key",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.find_spell_key(spellframe, spell_name, binding_name)

    def get_spell_permissions(
            self,
            conduit_id: str,
            spell_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the permissions string for one spell inside one conduit.

        Purpose:
            Expose one lower-runtime spell-permissions lookup through the
            shared command surface.

        Contract:
            - Resolves the conduit through command ACL and descriptor truth
              before touching runtime conduit state.
            - Returns the exact permissions value exposed by the lower conduit
              runtime.
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            conduit_id:
                Conduit id whose spell permissions should be queried.
            spell_id:
                Current spell id to inspect.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Lower-runtime permissions value for the spell.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spell_permissions",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_spell_permissions(spell_id)

    def snapshot_state(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Return a detached snapshot of one conduit state payload.

        Purpose:
            Expose one lower-runtime conduit state snapshot through the shared
            command surface.

        Contract:
            - Resolves the conduit through command ACL and descriptor truth
              before touching runtime conduit state.
            - Returns the lower conduit runtime's detached snapshot payload.
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            conduit_id:
                Conduit id whose state snapshot should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Dict[str, Any]: Detached conduit state snapshot payload.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="snapshot_state",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.snapshot_state()

    def get_spell_by_source_id(
            self,
            spell_source_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the Spell a published spell source id names.

        Purpose:
            Hand out the runtime Spell behind one published record, addressed the
            way the frame viewer addresses it: `spellbook_id:spell_id`.

        Contract:
            - Answers exactly the spell the source id names, from its owner's
              Spellbook (`find_spell_by_spell_id`), never another version of its
              SpellIndex; the version an index has active is
              `get_spell_by_index_id`'s answer. Nexus publishes the version an
              index has active, so a published record names that version. Until
              0.2.8253 this method resolved the record's index and returned the
              spell the index had active.
            - Enforces raw-runtime access, the frame command gate, the record's
              spell-index ACL and the owner conduit's ACL before touching runtime
              state (`_get_spell_by_record_locked`).
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            spell_source_id:
                Published spell source id in `spellbook_id:spell_id` form.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: The live `Spell` the source id names.

        Raises:
            ValueError:
                If the spell source id is empty, malformed, not published or
                ambiguous in the selected frame, if command ACL denies frame,
                spell or conduit access, if the record has no owner conduit, or
                if the owner's Spellbook no longer holds the spell_id.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spell_by_source_id",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            spell_record = self._get_required_published_spell_record_by_source_id(
                spell_source_id,
                frame_name=resolved_frame_name,
            )
            self._assert_raw_runtime_object_access_allowed(
                "get_spell_by_source_id"
            )
            return self._get_spell_by_record_locked(
                spell_record,
                frame_name=resolved_frame_name,
            )

    def get_spell_by_index_id(
            self,
            spell_index_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one live spell object by stable spell index id.

        Args:
            spell_index_id:
                Stable SpellIndex spell-index id to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Live spell object.

        Raises:
            ValueError:
                If the spell index is not published in the selected frame or
                command ACL denies spell access.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spell_by_index_id",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            return self._get_spell_by_index_id_locked(
                spell_index_id,
                frame_name=resolved_frame_name,
            )

    def get_spell_by_spell_id(
            self,
            spell_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the Spell that owns a spell_id.

        Purpose:
            Hand out the runtime Spell behind one spell_id - the SHA256 `bind`
            and `bind_inactive` return - through the shared command surface.

        Contract:
            - Answers exactly the spell that owns the spell_id, never another
              version of its SpellIndex; the version an index has active is
              `get_spell_by_index_id`'s answer. The spell_id must be published in
              the room's projection of the frame, and Nexus publishes the version
              an index has active, so a parked version's spell_id is refused
              (ValueError), not answered with the active one. Renamed from
              `get_spell_by_id` in 0.2.8253, whose owner-Book lookup answered a
              parked spell_id with the spell its index had active.
            - Enforces raw-runtime access, the frame command gate and the
              spell-index ACL of the published record before touching runtime
              state, then reads the owner Spellbook's id maps
              (`Spellbook.find_spell_by_spell_id`) without walking its live index
              map.
            - Uses one top-level command action boundary for gate admission and
              memory emission.

        Args:
            spell_id:
                The spell_id to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: The live `Spell` that owns the spell_id.

        Raises:
            ValueError:
                If the spell_id is empty, not published or published under more
                than one index in the selected frame, if command ACL denies frame
                or spell access, if no conduit of the frame claims the spell_id,
                if the owner conduit has no Spellbook, or if that Spellbook no
                longer holds the spell_id.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spell_by_spell_id",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._assert_raw_runtime_object_access_allowed("get_spell_by_spell_id")
            self._assert_frame_command_enabled(resolved_frame_name)
            spell_index_id = self._get_required_published_spell_index_id_by_spell_id(
                spell_id,
                frame_name=resolved_frame_name,
            )
            self._assert_spell_command_enabled(
                spell_index_id,
                frame_name=resolved_frame_name,
            )
            owner_conduit = self._aether._get_conduit_by_spell_id(
                spell_id,
                resolved_frame_name,
            )
            spellbook = owner_conduit._spellbook
            if spellbook is None:
                raise ValueError(
                    "Owner conduit for spell '{0}' has no spellbook.".format(spell_id)
                )
            # The owner Book's id maps answer the spell_id lookup in O(1) - the spell that owns the
            # spell_id, active or parked - without walking its live index map, which a concurrent
            # bind or removal could resize mid-walk.
            spell = spellbook.find_spell_by_spell_id(spell_id)
            if spell is not None:
                return spell
            raise ValueError(
                "Spell id '{0}' was not found in the owner spellbook.".format(spell_id)
            )

    def get_target_attribute(self, attribute_name: str) -> object:
        """
        Return one attribute value from the current workstation target.

        Args:
            attribute_name:
                Attribute name to retrieve from the active target.

        Returns:
            object: Retrieved attribute value.

        Raises:
            ValueError:
                If `attribute_name` is empty.
            AttributeError:
                If the target does not expose the requested attribute.

        Threading:
            Holds a `RiftGate` ticket but no command lock: the attribute read
            can run agent code (a property), and the workstation's own lock
            covers the target lookup (GitHub #274, W5).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_target_attribute",
                frame_name=None,
        ):
            if not attribute_name:
                raise ValueError("attribute_name cannot be empty.")
            target = self._workstation.get_target()
            return getattr(target, attribute_name)

    def get_target_method(
            self,
            method_name: str,
    ) -> Callable[..., object]:
        """
        Return one method/callable from the current workstation target.

        Args:
            method_name:
                Method name to retrieve from the active target.

        Returns:
            Callable[..., object]: Bound callable from the target.

        Raises:
            ValueError:
                If `method_name` is empty.
            AttributeError:
                If the target does not expose the requested method.
            RuntimeError:
                If the resolved attribute is not callable.

        Threading:
            Holds a `RiftGate` ticket but no command lock, as
            `get_target_attribute` (GitHub #274, W5).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_target_method",
                frame_name=None,
        ):
            return self._get_target_method(method_name)

    def execute_target_method(
            self,
            method_name: str,
            *args: Any,
            bind_as_name: Optional[str] = None,
            bind_as_store: str = "objects",
            bind_result_weak_ref: Optional[bool] = None,
            **kwargs: Any
    ) -> object:
        """
        Execute one method on the current workstation target.

        Args:
            method_name:
                Method name to execute on the active target.
            *args:
                Positional arguments passed to the method.
            bind_as_name:
                Optional workstation binding name for the return value.
            bind_as_store:
                Store to use when binding the return value.
            bind_result_weak_ref:
                Optional workstation reference-mode override for the bound
                result. `True` forces weak storage, `False` forces strong
                storage, and `None` uses the room/workstation default.
            **kwargs:
                Keyword arguments passed to the method.

        Returns:
            object: Method return value.

        Threading:
            Holds a `RiftGate` ticket but no command lock while the method -
            agent code - runs, so other commands in the room do not wait on it
            and a method that runs a command of this room cannot freeze against
            it (GitHub #274, W5). Binding the result takes the workstation's
            own lock.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="execute_target_method",
                frame_name=None,
        ):
            method = self._get_target_method(method_name)
            result = method(*args, **kwargs)
            if bind_as_name is not None:
                self._bind_result(
                    bind_as_name=bind_as_name,
                    bind_as_store=bind_as_store,
                    value=result,
                    bind_result_weak_ref=bind_result_weak_ref,
                )
            return result

    def link_frame(self, frame_name: str) -> None:
        """
        Engage one target frame on this Rift through the shared command surface.

        Args:
            frame_name:
                Target frame name to link.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="link_frame",
                frame_name=frame_name,
        ), self._lock:
            self._rift.create_frame_link(frame_name)

    def get_nexus_frame(self, frame_name: Optional[str] = None) -> object:
        """
        Return one rooted Nexus-managed conduit through the shared command surface.

        Args:
            frame_name:
                Optional explicit Nexus frame name.

        Returns:
            object: Root conduit for the resolved Nexus-managed frame.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_nexus_frame",
                frame_name=frame_name,
        ), self._lock:
            return self._rift.get_nexus_frame(frame_name=frame_name)

    def devops_list_incidents(
            self,
            conduit_id: str,
            *,
            status: Optional[Literal["open", "acknowledged", "resolved", "suppressed"]] = None,
            frame_name: Optional[str] = None,
    ) -> Tuple[IncidentRecord, ...]:
        """
        List what melder found broken or still owed in one reachable conduit's Spellbook, as detached records.

        Purpose:
            The agent's view of a dynamic Book's incidents (GitHub #380): a spell whose check failed
            (`spell_broken`), a spell broken only because one it depends on is (`impacted_by_dependency`, pointing
            at its root through `root_incident_id`), a version a notch or a late bind made active that still owes its
            full check (`validation_required`), and a failed ownership transfer's incidents. Melder opens and
            resolves them; fixing the spell, and the check that then passes, is how one ends. Served by the
            capability and codegen rooms.

        Contract:
            - Resolves the conduit through the room's access checks - raw-runtime access, the frame's command
              enablement and the conduit's command ACL - before reading anything.
            - Returns the room DevOps system's read: the incidents pinned to the conduit's Book, open first, then
              acknowledged, suppressed and resolved, in opening order within each; each a frozen `IncidentRecord`
              copy. A lesser conduit lists its root's Book. An automatic frame records none.
            - Uses one top-level command action for gate admission and memory emission, and reads under the
              command lock.

        Args:
            conduit_id:
                Id of the conduit whose Book to read.
            status:
                The one status to list - "open", "acknowledged", "resolved" or "suppressed"; None (the default) for
                every status.
            frame_name:
                Optional frame name; the room's default runtime frame when omitted.

        Returns:
            Tuple[IncidentRecord, ...]: The Book's incident records; empty when it has none.

        Raises:
            ValueError:
                If the conduit is outside the room's reach or not in the frame, or `status` is a str other than the
                four values.
            TypeError:
                If `status` is neither None nor a str.
            RuntimeError:
                If the room's gate refuses the command, the room has no DevOps system, or the conduit or its frame
                has been cleaned.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="devops_list_incidents",
                frame_name=frame_name,
        ), self._lock:
            devops_system = self._require_devops_system()
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return devops_system.list_incidents(conduit, status=status)

    def devops_validate_pending(
            self,
            conduit_id: str,
            *,
            spell_ids: Optional[List[str]] = None,
            frame_name: Optional[str] = None,
    ) -> Tuple[str, ...]:
        """
        Run, in one call, the full checks that notches and late binds left owed in one reachable conduit's Spellbook.

        Purpose:
            A notch or a late bind makes a version active that still owes its full check - every phase, as a meld
            runs them - and records it as a `validation_required` incident (GitHub #380). The version's next direct
            meld runs that check; this runs the owed checks of a whole batch at once, after a series of notches, and
            settles what passes, building nothing. Served by the codegen room.

        Contract:
            - Resolves the conduit through the room's access checks - raw-runtime access, the frame's command
              enablement and the conduit's command ACL - under the command lock, then runs the checks after
              releasing it, still inside the command action, so the room's other commands are not held up behind a
              batch; the room's gate ticket spans the whole command.
            - The batch is the active version of each lineage with an unresolved `validation_required` incident in
              the conduit's Book, narrowed to the lineages `spell_ids` names; the checks run one at a time, each
              holding one ticket of the conduit's creation gate. A passing check resolves its incident; a failing
              one converts it into `spell_broken`, and the batch goes on.
            - Returns the passed spell ids, in check order; raises one SpellbookValidationError after the batch when
              any check failed, naming every failed spell. An automatic frame returns ().

        Args:
            conduit_id:
                Id of the conduit whose Book to check.
            spell_ids:
                The spell ids whose lineages to check; None (the default) for every pending lineage.
            frame_name:
                Optional frame name; the room's default runtime frame when omitted.

        Returns:
            Tuple[str, ...]: The spell ids of the versions whose full check passed, in check order.

        Raises:
            ValueError:
                If the conduit is outside the room's reach or not in the frame, or `spell_ids` holds an empty id.
            TypeError:
                If `spell_ids` is a str, not a sequence, or holds a value that is not a str.
            RuntimeError:
                If the room's gate refuses the command, the room has no DevOps system, the conduit has been
                cleaned, or its creation gate is closed.
            SpellbookValidationError:
                After the whole batch, when at least one full check failed.
            MeldExecutionError:
                At once, when a check meets a late bind of another thread or a dirty root.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="devops_validate_pending",
                frame_name=frame_name,
        ):
            with self._lock:
                devops_system = self._require_devops_system()
                resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
                conduit = self._get_conduit_by_id_locked(
                    conduit_id,
                    frame_name=resolved_frame_name,
                )
            # Outside the command lock on purpose: the checks can run long, build nothing and run no agent code,
            # and each holds its own creation-gate ticket (patch devops_room_commands_2026_12_17, code description).
            return devops_system.validate_pending(conduit, spell_ids=spell_ids)

    def list_supported_command_methods(self) -> Tuple[str, ...]:
        """
        Return the public command methods supported by this room surface.

        Purpose:
            Give callers a cheap, explicit way to discover the current
            command-surface vocabulary instead of guessing from room type or
            trial-and-error errors.

        Contract:
            - Returns `_list_supported_command_methods_tuple()`, which ends with
              the help commands `describe_commands` and `describe_command`
              (GitHub #339). `run_command` dispatches only these names.

        Returns:
            Tuple[str, ...]: Supported public command method names in stable
                presentation order.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_supported_command_methods",
                frame_name=None,
        ):
            return self._list_supported_command_methods_tuple()

    def run_command(
            self,
            command_name: str,
            arguments: Optional[Mapping[str, object]] = None,
    ) -> object:
        """
        Run one command of this room's command list by name with keyword arguments.

        Purpose:
            Give an agent, or a harness relaying an agent's tool call, one entry
            point that runs any command the room serves and tells it plainly when
            the call is wrong, instead of a `getattr(room, name)(**kwargs)` that
            raises Python's TypeError in the caller and reaches any attribute -
            `cleanup` or a private method - the room has (GitHub #339).

        Contract:
            - A name outside `list_supported_command_methods()` is refused:
              `accepted: False`, `command`, `reason: command_not_supported`,
              `message` and `supported_commands`. `run_command` and
              `tool_definitions` are not in the list, so they are refused too.
            - Arguments that do not bind to the command's signature are refused:
              `reason: command_arguments_invalid`, with `missing_arguments` (its
              parameters without defaults that were not given) and
              `unknown_arguments` (given names no parameter takes; none when the
              command takes `**kwargs`); the message names the command, the
              problem and its signature. Nothing runs. Argument values are never
              type-checked: only the bind is.
            - A call that binds returns exactly what the command returns -
              successes are not wrapped - and everything the command raises
              propagates unchanged: `run_command` never catches it.
            - Adds no reach: it dispatches only names in the room's own command
              list, and the command runs its own gates, locks, hooks and memory
              records exactly as a direct call does. `*args` cannot be passed.

        Args:
            command_name:
                Name of a command in this room's command list.
            arguments:
                Argument name -> value, passed as keyword arguments; None for a
                command called without arguments.

        Returns:
            object: The command's own return value, or the refusal payload
            (`Dict[str, object]`) described above.

        Raises:
            TypeError:
                If `arguments` is neither None nor a mapping, or one of its keys
                is not a string - a caller bug, not an agent's call to refuse.
            RuntimeError:
                If this command system has been cleaned.
            Exception:
                Whatever the dispatched command raises, unchanged.

        Threading:
            Takes no lock and no `RiftGate` ticket of its own: the dispatched
            command's own admission is the only one, so a by-name call costs the
            command exactly what a direct call costs it.
        """
        self.check_cleaned()
        given_arguments = CommandCatalog.require_argument_mapping(arguments)
        supported_commands = self._list_supported_command_methods_tuple()
        if command_name not in supported_commands:
            return CommandCatalog.refuse_unsupported_command(command_name, supported_commands)
        # A dynamic name taken from this room's own command list, never an arbitrary attribute.
        method = getattr(self, command_name)
        missing_arguments, unknown_arguments = CommandCatalog.binding_problems(method, given_arguments)
        if len(missing_arguments) > 0 or len(unknown_arguments) > 0:
            return CommandCatalog.refuse_invalid_arguments(
                command_name,
                method,
                missing_arguments,
                unknown_arguments,
            )
        return method(**given_arguments)

    def describe_commands(self) -> Tuple[Dict[str, object], ...]:
        """
        Return one catalog entry per command this room serves.

        Purpose:
            Let an agent learn the room's commands in one call: what each is
            called, how to call it and what it does, read from the commands' live
            signatures and docstrings so the catalog cannot drift from the code
            (GitHub #339).

        Contract:
            - Covers exactly `list_supported_command_methods()`, in its order.
            - Each entry is `command`, `signature` (the command's name and
              signature, annotations as the source spells them:
              `execute_codegen(code: str, *, frame_name: Optional[str] = None) ->
              Dict[str, object]`) and `summary` (its docstring's first line).
            - Annotations are read without being evaluated.
            - Uses one top-level command action boundary for gate admission and
              memory emission, as `list_supported_command_methods()` does.

        Returns:
            Tuple[Dict[str, object], ...]: The catalog entries.

        Raises:
            RuntimeError:
                If this command system has been cleaned, or the room's gate
                refuses the command.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="describe_commands",
                frame_name=None,
        ):
            return tuple(
                # Dynamic names taken from this room's own command list.
                CommandCatalog.describe_command_summary(command_name, getattr(self, command_name))
                for command_name in self._list_supported_command_methods_tuple()
            )

    def describe_command(self, command_name: str) -> Dict[str, object]:
        """
        Return one command's help: its signature, its arguments and its docstring.

        Purpose:
            Tell an agent how to call one command before it calls it (GitHub
            #339).

        Contract:
            - For a command in `list_supported_command_methods()`: `accepted:
              True`, `command`, `signature`, `arguments` - one row per named
              parameter, in signature order: `name`, `type` (the annotation as
              the source spells it), `required`, and `default` only when not
              required; `*args` and `**kwargs` are not rows - and `doc`, the full
              docstring.
            - Any other name answers the refusal `run_command` gives it:
              `accepted: False`, `command`, `reason: command_not_supported`,
              `message` and `supported_commands`.
            - Uses one top-level command action boundary for gate admission and
              memory emission, as `list_supported_command_methods()` does.

        Args:
            command_name:
                Name of the command to describe.

        Returns:
            Dict[str, object]: The command's help, or the refusal payload.

        Raises:
            RuntimeError:
                If this command system has been cleaned, or the room's gate
                refuses the command.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="describe_command",
                frame_name=None,
        ):
            supported_commands = self._list_supported_command_methods_tuple()
            if command_name not in supported_commands:
                return CommandCatalog.refuse_unsupported_command(command_name, supported_commands)
            # A dynamic name taken from this room's own command list.
            return CommandCatalog.describe_command_help(command_name, getattr(self, command_name))

    def tool_definitions(self) -> Tuple[Dict[str, object], ...]:
        """
        Return one tool definition per command this room serves.

        Purpose:
            Hand a harness the room's commands as tools an agent can call
            through `run_command`, generated from the commands' signatures and
            docstrings (GitHub #339).

        Contract:
            - Covers exactly `list_supported_command_methods()`, in its order;
              `tool_definitions` itself and `run_command` serve the caller and
              are not in that list.
            - Each definition is exactly `{name, description, input_schema}`:
              `description` is the docstring's text before its first `Args:`,
              `Returns:`, `Raises:` or `Yields:` line; `input_schema` is a JSON
              Schema object of the command's keyword-passable parameters, each
              described by its `Args:` entry, else its annotation text, whose
              `required` is the parameters without defaults and whose
              `additionalProperties` is true only for a command taking
              `**kwargs` (the mapping rules are `CommandCatalog`'s).
            - Pure reads: no command action, so no gate ticket, hooks or memory
              record.

        Returns:
            Tuple[Dict[str, object], ...]: The tool definitions,
            JSON-serializable.

        Raises:
            RuntimeError:
                If this command system has been cleaned.
        """
        self.check_cleaned()
        return tuple(
            # Dynamic names taken from this room's own command list.
            CommandCatalog.tool_definition(command_name, getattr(self, command_name))
            for command_name in self._list_supported_command_methods_tuple()
        )

    @contextmanager
    def _entered_command_action(
            self,
            *,
            action_name: str,
            frame_name: Optional[str],
            category: str = "command",
    ) -> Any:
        """
        Enter one explicit top-level public command action.

        Contract:
            - TICKET FIRST, RELEASED LAST (GitHub #274, step 3): the command is
              admitted at the room's `RiftGate` before it enters the action-hook
              scope. On the way out the memory record is emitted inside the hook
              scope - before the post-hooks, the order commands always had - then
              the hook scope exits (post-hooks), then the ticket is released. The
              ticket spans the hooks and the memory record so a removal cannot
              tear the room down under the command's own exit; a hook or memory
              callback that re-enters its own Rift passes by re-entry.
            - A refused admission (closed gate, or "raise" entry mode on a
              disabled gate) raises before any hook runs.
            - Memory is emitted only for a command whose body succeeded, and not
              when this command system was cleaned during the call (the thread
              removed its own Rift, design 5c, or a teardown did not wait).
            - The ticket is released even when the memory record or a post-hook
              raises; its release after a cleaned gate is a quiet no-op.

        Args:
            action_name:
                Stable public command method name that completed successfully.
            frame_name:
                Optional caller-supplied frame name associated with the action.
            category:
                Action-hook category the command runs under.

        Returns:
            Any: Context manager that guarantees symmetric RiftGate release and
            successful top-level memory emission.

        Raises:
            RuntimeError: If the room's gate refuses the command.
        """
        rift_gate = self._begin_command_action()
        try:
            with self._entered_action_hook_scope_if_available(
                    category=category,
                    action_name=action_name,
            ):
                command_succeeded = False
                try:
                    yield
                    command_succeeded = True
                finally:
                    # Memory before the post-hooks, as commands always had it; the ticket outlives both (below).
                    self._finish_command_action(
                        action_name=action_name,
                        frame_name=frame_name,
                        emit_memory=command_succeeded,
                    )
        finally:
            if rift_gate is not None:
                rift_gate.unregister_ticket()

    def _begin_command_action(self) -> Optional[Any]:
        """
        Enter one top-level command action under RiftGate control.

        Contract:
            - Verifies that the command system is still live.
            - Resolves the owning room Rift gate when one is available.
            - Admits the command with `admit_ticket()` - ticket-first, and a
              thread already inside the Rift passes by re-entry - BEFORE the
              caller enters the action-hook scope.
            - Returns the gate object so the caller can guarantee symmetric
              release in a `finally` block, after its memory record and hooks.

        Returns:
            Optional[Any]: Owning room Rift gate, or None when no gate is bound
            to the room.

        Raises:
            RuntimeError: If the gate refuses the command (terminally closed, or
                disabled in "raise" entry mode).
        """
        self.check_cleaned()
        rift_gate = self._get_rift_gate_if_available()
        if rift_gate is None:
            return None
        # Ticket-first admission (drain-race fix 2026-07-12): one verb
        # acquires a VISIBLE ticket before validating state, so a
        # projection refresh's drain can never observe zero tickets while
        # this command sits between admit and register.
        rift_gate.admit_ticket()
        return rift_gate

    def _finish_command_action(
            self,
            *,
            action_name: str,
            frame_name: Optional[str],
            emit_memory: bool,
    ) -> None:
        """
        Exit one top-level command action and optionally emit command memory.

        Contract:
            - Runs inside the action-hook scope, before the post-hooks, while the
              command still holds its RiftGate ticket: the ticket spans the
              memory record and the hooks, and `_entered_command_action`
              releases it after both, so a removal waiting on this command cannot
              tear the room down under its exit (GitHub #274, step 3). A memory
              callback that re-enters its own Rift passes the gate by re-entry.
            - Emits command memory only when the caller marks the command as a
              successful top-level action, and skips it when this command system
              was cleaned during the call - the thread removed its own Rift
              (design 5c), or a teardown did not wait for it.

        Args:
            action_name:
                Stable public command method name.
            frame_name:
                Optional caller-supplied frame name.
            emit_memory:
                True when the command completed successfully and should emit one
                memory record.

        Returns:
            None.
        """
        if emit_memory and not self._cleaned:
            self._emit_command_memory_if_enabled(
                action_name=action_name,
                frame_name=frame_name,
            )

    def _emit_command_memory_if_enabled(
            self,
            *,
            action_name: str,
            frame_name: Optional[str],
    ) -> None:
        """
        Emit one command memory record when the owning room enables memory output.

        Args:
            action_name:
                Stable public command method name.
            frame_name:
                Optional caller-supplied frame name.

        Returns:
            None.
        """
        memory_system = self._get_memory_system_if_available()
        if memory_system is None or not memory_system.memory_enabled:
            return
        resolved_frame_name = self._resolve_memory_frame_name(frame_name)
        if resolved_frame_name is None:
            return
        memory_system.create_and_emit_memory(
            frame_name=resolved_frame_name,
            action_name=action_name,
            metadata={
                "surface": "command",
                "command_system_id": self._id,
                "owner_space_id": self._owner_space_id,
            },
        )

    def _get_memory_system_if_available(self) -> Optional[Any]:
        """
        Return the owning room's memory system when one is available.

        Returns:
            Optional[Any]: Room-local memory system, or None when unavailable.
        """
        try:
            return self._space.memory_system
        except AttributeError:
            return None

    def _get_rift_gate_if_available(self) -> Optional[Any]:
        """
        Return the owning room's Rift gate when one is available.

        Returns:
            Optional[Any]: Room-local Rift gate, or None when unavailable.
        """
        try:
            return self._space.rift_gate
        except AttributeError:
            return None

    @contextmanager
    def _entered_action_hook_scope_if_available(
            self,
            *,
            category: str,
            action_name: str,
    ) -> Any:
        """
        Enter the owning room's action-hook scope when one is available.

        Args:
            category:
                Action category.
            action_name:
                Stable public action name.

        Returns:
            Any: Hook scope context manager.
        """
        try:
            action_scope = self._space._entered_action_hook_scope(
                category=category,
                action_name=action_name,
            )
        except AttributeError:
            yield
            return
        with action_scope:
            yield

    def _resolve_memory_frame_name(
            self,
            frame_name: Optional[str],
    ) -> Optional[str]:
        """
        Resolve the frame name that should be recorded in emitted command memories.

        Args:
            frame_name:
                Optional caller-supplied frame name.

        Returns:
            Optional[str]: Concrete frame name for memory emission, or None when
                the command has no resolvable frame context.
        """
        try:
            return self._resolve_runtime_frame_name(frame_name)
        except Exception:
            return None

    def _assert_raw_runtime_object_access_allowed(
            self,
            method_name: str,
    ) -> None:
        """
        Enforce raw runtime-object access policy for this command surface.

        Contract:
            - Base `CommandSystem` owns the shared raw-runtime getter
              vocabulary and defaults to allowing it.
            - Denials are represented explicitly through the class-level
              `_DENIED_RAW_RUNTIME_OBJECT_ACCESS_METHOD_NAMES` set instead of
              hidden no-op hook overrides.
            - Subclasses that need room-specific wording may override the class
              message template without replacing the assertion method itself.

        Args:
            method_name:
                Public command-system method attempting raw runtime-object
                exposure.

        Returns:
            None.

        Raises:
            ValueError:
                If the requesting method is denied raw runtime-object access in
                the current command-surface mode.
        """
        if method_name not in type(self)._DENIED_RAW_RUNTIME_OBJECT_ACCESS_METHOD_NAMES:
            return
        raise ValueError(
            type(self)._RAW_RUNTIME_OBJECT_ACCESS_DENIED_MESSAGE_TEMPLATE.format(
                method_name
            )
        )

    def _assert_frame_command_enabled(self, frame_name: str) -> None:
        """
        Enforce frame-level command access for one hosted frame.

        Args:
            frame_name:
                Hosted frame whose command gate should be checked.

        Returns:
            None.

        Raises:
            ValueError:
                If the frame does not enable command access.
        """
        compiled_access_surface = self._get_required_compiled_access_surface(frame_name)
        if compiled_access_surface.command_frame_enabled:
            return
        raise ValueError(
            "Command access is disabled for frame '{0}'.".format(frame_name)
        )

    def _assert_conduit_command_enabled(
            self,
            conduit_id: str,
            *,
            frame_name: str,
    ) -> None:
        """
        Enforce conduit-level command access for one published conduit id.

        Args:
            conduit_id:
                Published conduit id being resolved.
            frame_name:
                Hosted frame the conduit belongs to.

        Returns:
            None.

        Raises:
            ValueError:
                If the conduit is not command-enabled in the target frame.
        """
        compiled_access_surface = self._get_required_compiled_access_surface(frame_name)
        if conduit_id in compiled_access_surface.enabled_conduit_ids:
            return
        raise ValueError(
            "Command access to conduit '{0}' is disabled in frame '{1}'.".format(
                conduit_id,
                frame_name,
            )
        )

    def _assert_spell_command_enabled(
            self,
            spell_index_id: str,
            *,
            frame_name: str,
    ) -> None:
        """
        Enforce spell-level command access for one stable spell index id.

        Args:
            spell_index_id:
                Stable spell index id being resolved.
            frame_name:
                Hosted frame the spell belongs to.

        Returns:
            None.

        Raises:
            ValueError:
                If the spell index is not command-enabled in the target
                frame.
        """
        compiled_access_surface = self._get_required_compiled_access_surface(frame_name)
        if spell_index_id in compiled_access_surface.enabled_spell_index_ids:
            return
        raise ValueError(
            "Command access to spell index '{0}' is disabled in frame '{1}'.".format(
                spell_index_id,
                frame_name,
            )
        )

    def _get_enabled_published_conduit_records(
            self,
            frame_name: str,
    ) -> Tuple[Any, ...]:
        """
        Return published conduit records that are command-enabled in one frame.

        Args:
            frame_name:
                Hosted frame to query.

        Returns:
            Tuple[Any, ...]: Published conduit records enabled for command
                access in the target frame.

        Raises:
            ValueError:
                If command access is disabled for the frame.
        """
        self._assert_frame_command_enabled(frame_name)
        compiled_access_surface = self._get_required_compiled_access_surface(frame_name)
        enabled_conduit_ids = set(compiled_access_surface.enabled_conduit_ids)
        descriptor = self._rift._get_required_command_projection(
            frame_name
        ).frame_descriptor
        return tuple(
            conduit_record
            for conduit_record in descriptor.conduit_records_by_id.values()
            if conduit_record.conduit_id in enabled_conduit_ids
        )

    def _get_required_published_conduit_id_by_name(
            self,
            conduit_name: str,
            *,
            frame_name: str,
    ) -> str:
        """
        Return the published conduit id matching one conduit name.

        Contract:
            - Resolves against published descriptor truth, not runtime conduit
              registries.
            - Raises on missing or ambiguous published matches.

        Args:
            conduit_name:
                Published conduit name to resolve.
            frame_name:
                Hosted frame to query.

        Returns:
            str: Published conduit id for the named conduit.

        Raises:
            ValueError:
                If the conduit name is empty, missing, or ambiguous.
        """
        if not conduit_name:
            raise ValueError("conduit_name cannot be empty.")
        descriptor = self._rift._get_required_command_projection(
            frame_name
        ).frame_descriptor
        matching_conduit_ids = [
            conduit_record.conduit_id
            for conduit_record in descriptor.conduit_records_by_id.values()
            if conduit_record.payload.conduit_name == conduit_name
        ]
        if len(matching_conduit_ids) == 0:
            raise ValueError(
                "Conduit name '{0}' was not found in frame '{1}'.".format(
                    conduit_name,
                    frame_name,
                )
            )
        if len(matching_conduit_ids) > 1:
            raise ValueError(
                "Conduit name '{0}' is ambiguous in frame '{1}'.".format(
                    conduit_name,
                    frame_name,
                )
            )
        return matching_conduit_ids[0]

    def _get_required_published_spell_index_id_by_spell_id(
            self,
            spell_id: str,
            *,
            frame_name: str,
    ) -> str:
        """
        Return the stable spell index id matching one published spell id.

        Contract:
            - Resolves through published descriptor truth so ACL checks stay on
              stable spell-index identity.
            - Accepts multiple matching records only when they collapse to one
              spell-index id.

        Args:
            spell_id:
                Current published spell id to resolve.
            frame_name:
                Hosted frame to query.

        Returns:
            str: Stable published spell index id.

        Raises:
            ValueError:
                If the spell id is empty, missing, or ambiguous across
                published spell indexes.
        """
        if not spell_id:
            raise ValueError("spell_id cannot be empty.")
        descriptor = self._rift._get_required_command_projection(
            frame_name
        ).frame_descriptor
        matching_spell_index_ids = {
            spell_record.spell_index_id
            for spell_record in descriptor.spell_records_by_key.values()
            if spell_record.spell_id == spell_id
        }
        if len(matching_spell_index_ids) == 0:
            raise ValueError(
                "Spell id '{0}' was not found in frame '{1}'.".format(
                    spell_id,
                    frame_name,
                )
            )
        if len(matching_spell_index_ids) > 1:
            raise ValueError(
                "Spell id '{0}' is ambiguous in frame '{1}'.".format(
                    spell_id,
                    frame_name,
                )
            )
        return next(iter(matching_spell_index_ids))

    def _get_required_published_spell_record_by_source_id(
            self,
            spell_source_id: str,
            *,
            frame_name: str,
    ) -> Any:
        """
        Return the published spell record matching one spell source id.

        Args:
            spell_source_id:
                Published spell source id in `spellbook_id:spell_id` form.
            frame_name:
                Hosted frame to query.

        Returns:
            Any: Matching published spell record.
        """
        if not spell_source_id:
            raise ValueError("spell_source_id cannot be empty.")
        if ":" not in spell_source_id:
            raise ValueError(
                "spell_source_id must be in 'spellbook_id:spell_id' form."
            )
        origin_spellbook_id, spell_id = spell_source_id.split(":", 1)
        descriptor = self._rift._get_required_command_projection(
            frame_name
        ).frame_descriptor
        matching_spell_records = [
            spell_record
            for spell_record in descriptor.spell_records_by_key.values()
            if (
                spell_record.origin_spellbook_id == origin_spellbook_id
                and spell_record.spell_id == spell_id
            )
        ]
        if len(matching_spell_records) == 0:
            raise ValueError(
                "Spell '{0}' was not found in frame '{1}'.".format(
                    spell_source_id,
                    frame_name,
                )
            )
        if len(matching_spell_records) > 1:
            raise ValueError(
                "Spell '{0}' is ambiguous in frame '{1}'.".format(
                    spell_source_id,
                    frame_name,
                )
            )
        return matching_spell_records[0]

    def _get_required_compiled_access_surface(
            self,
            frame_name: str,
    ) -> CompiledFrameACLAccessSurface:
        """
        Return the compiled ACL access surface for one hosted frame.

        Args:
            frame_name:
                Hosted frame whose compiled ACL surface is required.

        Returns:
            CompiledFrameACLAccessSurface:
                Compiled frame ACL access surface for the target frame.

        Raises:
            ValueError:
                If the room has no command projection for the requested frame.
        """
        return self._rift._get_required_command_projection(
            frame_name
        ).compiled_access_surface

    def _bind_result(
            self,
            *,
            bind_as_name: str,
            bind_as_store: str,
            value: object,
            bind_result_weak_ref: Optional[bool] = None,
    ) -> None:
        """
        Bind a returned value back into the workstation.

        Contract:
            - Routes binding into exactly one workstation store.
            - Raises for unsupported stores instead of silently discarding the
              value.

        Args:
            bind_as_name:
                Binding name for the returned value.
            bind_as_store:
                Target workstation store.
            value:
                Value to bind.
            bind_result_weak_ref:
                Optional workstation reference-mode override for the bound
                result.

        Returns:
            None.
        """
        if bind_as_store == "objects":
            self._workstation.bind_object(
                bind_as_name,
                value,
                weak_ref=bind_result_weak_ref,
            )
            return
        if bind_as_store == "attributes":
            self._workstation.bind_attribute(
                bind_as_name,
                value,
                weak_ref=bind_result_weak_ref,
            )
            return
        if bind_as_store == "methods":
            self._workstation.bind_method(
                bind_as_name,
                value,
                weak_ref=bind_result_weak_ref,
            )
            return
        raise ValueError(
            "Unsupported workstation store '{0}'.".format(bind_as_store)
        )

    def _resolve_runtime_frame_name(
            self,
            frame_name: Optional[str],
    ) -> str:
        """
        Resolve the runtime frame name for direct Aether-backed getters.

        Args:
            frame_name:
                Optional explicit frame name.

        Returns:
            str: Resolved runtime frame name.
        """
        resolved_frame_name = (
            frame_name
            if frame_name is not None
            else self._rift._get_default_runtime_frame_name()
        )
        if resolved_frame_name is None:
            raise ValueError("Rift has no default runtime frame.")
        return resolved_frame_name

    def _get_required_runtime_frame(self, frame_name: str) -> object:
        """
        Return one live Aether frame by name or raise.

        Args:
            frame_name:
                Runtime frame name to resolve.

        Returns:
            object: Live `AethericFrame`.
        """
        try:
            return self._aether._aetheric_frames[frame_name]
        except KeyError as exc:
            raise ValueError(
                "Aetheric frame '{0}' does not exist.".format(frame_name)
            ) from exc


