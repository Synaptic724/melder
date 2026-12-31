import hashlib
import importlib.metadata
import re
import sys

from typing import TYPE_CHECKING, Any, Dict, Iterable, List, Optional, Set, Tuple, cast

from melder.nexus.rift.command_system.command_system import (
    CommandSystem,
)

if TYPE_CHECKING:
    from melder.mutation_research.mutation_research import MutationResearch
    from melder.nexus.rift.codegen_system.codegen_system import CodegenSystem
    from melder.nexus.rift.codegen_system.codegen_transaction_context import (
        CodegenTransactionContext,
    )
    from melder.nexus.rift.codegen_system.execution.codegen_execution_result import (
        CodegenExecutionResult,
    )
    from melder.nexus.rift.codegen_system.validation.codegen_validation_result import (
        CodegenValidationResult,
    )
    from melder.nexus.rift.rift import Rift
    from melder.nexus.rift.rift_space.codegen_rift_space import CodegenRiftSpace
    from melder.nexus.rift.rift_space.workstation import Workstation


class CodegenCommandSystem(CommandSystem):
    """
    Internal

    Codegen-room command surface.

    Purpose:
        Own the slim runtime-helper plus codegen execution surface for
        `CodegenRiftSpace`.

    Contract:
        - Inherits shared selected-target, ACL, and workstation behavior from
          `CommandSystem`.
        - Owns the explicitly selected conduit/runtime helper subset for
          codegen work without inheriting the full capability command surface.
        - Routes `validate_codegen(...)` and `execute_codegen(...)` into the
          attached `CodegenSystem`.
        - Emits full-source top-level codegen memory records through the
          owning room's `RiftMemorySystem` instead of using the generic
          command-memory metadata shape.
        - Its research commands answer only for versions that a linked world
          holds, writes included (#428): see `CommandSystem`.

    Registration:
        MELDER KERNEL - guarded. Built by `CodegenRiftSpace` during room init
        and attached to that room's `CodegenSystem`.

    Subsystem Context:
        The codegen posture of the command family and the facade over the
        room-owned `CodegenSystem`. It owns the FULL research command family -
        record, organization, campaign, foresight, crystal-well, synthesis, and
        composition - where capability rooms carry reads only.

    System Context:
        This class is a FACADE, not an engine, and the split is deliberate:
        `validate_codegen(...)` and `execute_codegen(...)` are public seams that
        route into the attached `CodegenSystem`, which owns transaction context,
        validation, namespace building, compilation, execution, and monitoring.
        Keeping the command layer thin means the dangerous machinery has one
        owner rather than being spread across a command surface.
        The memory emission is the accountability half. Codegen rooms emit
        FULL-SOURCE records through the room's `RiftMemorySystem` rather than
        the generic command-memory metadata shape, because for generated code
        the source IS the record - metadata alone would leave what actually ran
        unrecoverable.
        `research_preview` is codegen-only for the same reason: it produces a
        read-only candidate mock, which is code-shaped output that capability
        rooms deliberately do not take.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Codegen-room command surface. Melder kernel machinery: read it to
        understand the runtime, do not drive it directly.
    """

    _CODEGEN_RUNTIME_HELPER_METHOD_NAMES: Tuple[str, ...] = (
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
    )
    _CODEGEN_COMMAND_METHOD_NAMES: Tuple[str, ...] = (
        "validate_codegen",
        "execute_codegen",
        "materialize_codegen",
        # Research record reads
        "research_walk",
        "research_history",
        "research_heads",
        "research_residency",
        "research_diff",
        "research_campaign_view",
        "research_recent",
        # Research organization
        "research_create_lane",
        "research_attach",
        "research_detach",
        "research_join",
        "research_archive",
        # Research campaign context
        "research_set_campaign",
        "research_clear_campaign",
        # Research foresight
        "research_source",
        "research_impact",
        "research_module_graph",
        "research_source_drift",
        "research_module",
        "research_part",
        "research_parts",
        "research_part_diff",
        "research_preview",
        # Research synthesis (codegen-workshop composition)
        "research_synthesize",
        "research_stage_ancestry",
        "research_clear_staged_ancestry",
        # Research compositions (GroupedResearchNode subsystems)
        "research_group_register",
        "research_group_recompose",
        "research_group_view",
        "research_group_diff",
        "research_group_impact",
        "research_group_footprint",
        "research_group_drift",
        "research_group_history",
    )

    __slots__ = CommandSystem.__slots__ + [
        "_codegen_system",
    ]

    def __init__(
            self,
            *,
            rift: Rift,
            space: CodegenRiftSpace,
            workstation: Workstation,
            codegen_system: Optional[CodegenSystem] = None,
    ) -> None:
        """
        Initialize one codegen-room command surface.

        Args:
            rift:
                Owning `Rift`.
            space:
                Owning `CodegenRiftSpace`.
            workstation:
                Room-local workstation owned by the same room.
            codegen_system:
                Optional attached `CodegenSystem`. When omitted, the room may
                attach it after room initialization completes.

        Returns:
            None.
        """
        super().__init__(
            rift=rift,
            space=space,
            workstation=workstation,
        )
        self._codegen_system: Optional[CodegenSystem] = codegen_system

    def cleanup(self) -> None:
        """
        Idempotently clear codegen-command references.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._codegen_system = None
        super().cleanup()

    def attach_codegen_system(self, codegen_system: CodegenSystem) -> None:
        """
        Attach the room-owned `CodegenSystem` after room initialization.

        Args:
            codegen_system:
                Root codegen system owned by the same room.

        Returns:
            None.

        Raises:
            TypeError:
                If `codegen_system` is None.
        """
        self.check_cleaned()
        if codegen_system is None:
            raise TypeError("codegen_system cannot be None.")
        with self._lock:
            self._codegen_system = codegen_system

    def get_conduit_cloud(
            self,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the live conduit cloud for one hosted frame.

        Args:
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Live conduit-cloud object for the resolved frame.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_conduit_cloud",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._assert_raw_runtime_object_access_allowed("get_conduit_cloud")
            self._assert_frame_command_enabled(resolved_frame_name)
            frame = self._aether._get_existing_frame(resolved_frame_name)
            return frame._conduit_cloud

    def get_conduit_by_id(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one live conduit object by id, including lesser-conduit fallback.

        Args:
            conduit_id:
                Conduit id to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Live conduit object.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_conduit_by_id",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            return self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )

    def get_conduit_by_name(
            self,
            conduit_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one ACL-authorized root or lesser conduit by its published name.

        Contract:
            Resolves the published identity through existing ID access gates.
            New IDs require explicit projection refresh; same-ID named reuse reads
            current metadata. Returns a borrowed reference without extending lifetime.

        Args:
            conduit_name:
                Conduit name to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Live conduit object.

        Raises:
            ValueError: Name/identity is unavailable, changed or denied by command ACLs.
            RuntimeError: The selected scope was cleaned during the borrowed lookup.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_conduit_by_name",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            return self._get_conduit_by_name_locked(
                conduit_name,
                frame_name=resolved_frame_name,
            )

    def list_conduit_ids(
            self,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[str, ...]:
        """
        Return the command-enabled published conduit ids for one frame.

        Args:
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[str, ...]: Published command-enabled conduit ids.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_conduit_ids",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit_records = self._get_enabled_published_conduit_records(
                resolved_frame_name
            )
            return tuple(record.conduit_id for record in conduit_records)

    def list_conduit_names(
            self,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[str, ...]:
        """
        Return the command-enabled published conduit names for one frame.

        Args:
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[str, ...]: Published command-enabled conduit names.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_conduit_names",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit_records = self._get_enabled_published_conduit_records(
                resolved_frame_name
            )
            return tuple(
                record.payload.conduit_name
                for record in conduit_records
                if record.payload.conduit_name is not None
            )

    def count_conduits(
            self,
            *,
            frame_name: Optional[str] = None,
    ) -> int:
        """
        Return the number of command-enabled published conduits for one frame.

        Args:
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            int: Number of published command-enabled conduits.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="count_conduits",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit_records = self._get_enabled_published_conduit_records(
                resolved_frame_name
            )
            return len(conduit_records)

    def find_conduit_id_by_name(
            self,
            conduit_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Optional[str]:
        """
        Return the published command-enabled conduit id for one conduit name.

        Args:
            conduit_name:
                Conduit name to resolve.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Optional[str]: Matching conduit id, or None when missing.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="find_conduit_id_by_name",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._assert_frame_command_enabled(resolved_frame_name)
            try:
                conduit_id = self._get_required_published_conduit_id_by_name(
                    conduit_name,
                    frame_name=resolved_frame_name,
                )
            except ValueError as exc:
                if "was not found" in str(exc):
                    return None
                raise
            compiled_access_surface = self._get_required_compiled_access_surface(
                resolved_frame_name
            )
            if compiled_access_surface.allows_command_conduit(conduit_id):
                return conduit_id
            return None

    def list_clusters(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[str, ...]:
        """
        Return the cluster names visible from one conduit.

        Args:
            conduit_id:
                Conduit id whose cluster membership view should be queried.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[str, ...]: Cluster names visible from the conduit.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_clusters",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            conduit_cloud = self._aether.get_conduit_cloud(resolved_frame_name)
            return tuple(conduit_cloud.get_clusters_for_conduit(conduit_id))

    def get_links(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Tuple[object, ...]:
        """
        Return the current peer links for one conduit.

        Args:
            conduit_id:
                Conduit id whose peer links should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            Tuple[object, ...]: Linked conduit objects.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_links",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return tuple(conduit.get_links())

    def get_contracted_conduits(
            self,
            conduit_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return the contracted peer conduits for one conduit.

        Args:
            conduit_id:
                Source conduit id whose contracted peers should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Lower-runtime contracted conduit collection.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_contracted_conduits",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_contracted_conduits()

    def get_spell_in_contracts(
            self,
            conduit_id: str,
            spell_id: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return one contracted spell lookup result from a conduit.

        Args:
            conduit_id:
                Source conduit id whose contract view should be queried.
            spell_id:
                Current spell id to resolve inside the conduit's contract set.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Lower-runtime spell-in-contract lookup result.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spell_in_contracts",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_spell_in_contracts(spell_id)

    def get_spells_in_contract_by_conduit_name(
            self,
            conduit_id: str,
            conduit_name: str,
            *,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Return contracted spell data keyed by peer conduit name.

        Args:
            conduit_id:
                Source conduit id whose contract table should be queried.
            conduit_name:
                Peer conduit name whose contract spell data should be returned.
            frame_name:
                Optional frame name. When omitted, the room default frame is
                used.

        Returns:
            object: Lower-runtime contract spell payload for the peer name.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="get_spells_in_contract_by_conduit_name",
                frame_name=frame_name,
        ), self._lock:
            resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
            conduit = self._get_conduit_by_id_locked(
                conduit_id,
                frame_name=resolved_frame_name,
            )
            return conduit.get_spells_in_contract_by_conduit_name(conduit_name)

    def validate_codegen(
            self,
            code: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Dict[str, object]:
        """
        Validate generated Python code through the attached codegen system.

        Purpose:
            Keep the public room-facing validation seam on the command surface
            while delegating real validation work into the internal
            `CodegenSystem`.

        Contract:
            - Delegates validation into the attached `CodegenSystem`.
            - Emits one full-source codegen memory record for the completed
              top-level validation action when room memory is enabled.
            - Requires non-empty `code`. `frame_name` is optional (GitHub #339):
              omitted, it is the room's default runtime frame - its only
              assigned frame - resolved under the command lock as the room's
              other commands resolve it; a `frame_name` given empty is still
              refused.

        Args:
            code:
                Generated Python source to validate later.
            frame_name:
                Target frame whose codegen ACL/namespace policy will later be
                applied; the room's default runtime frame when omitted.

        Returns:
            Dict[str, object]: Public validation payload.

        Raises:
            ValueError: If `code` is empty, `frame_name` is given empty, or
                `frame_name` is omitted in a room without a default runtime
                frame ("Rift has no default runtime frame.").
        """
        self.check_cleaned()
        if not isinstance(code, str) or not code:
            raise ValueError("code cannot be empty.")
        if frame_name is not None and (not isinstance(frame_name, str) or not frame_name):
            raise ValueError("frame_name cannot be empty.")
        # Ticket first, released last (GitHub #274, step 3): admitted before the hook scope, released after the
        # memory record and the post-hooks, so a removal cannot tear the room down under this command's exit.
        rift_gate = self._begin_command_action()
        transaction_context: Optional[CodegenTransactionContext] = None
        validation_result: Optional[CodegenValidationResult] = None
        try:
            with self._entered_action_hook_scope_if_available(
                    category="codegen",
                    action_name="validate_codegen",
            ):
                try:
                    with self._lock:
                        resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
                        codegen_system = self._require_codegen_system()
                        transaction_context, validation_result = (
                            codegen_system.validate_codegen_request(
                                code,
                                frame_name=resolved_frame_name,
                            )
                        )
                        return codegen_system.report_validation_result(validation_result)
                finally:
                    # Memory before the post-hooks, as codegen commands always had it. None once this command system
                    # was cleaned meanwhile: the same thread removed its own Rift, or a teardown did not wait for it.
                    if (
                            transaction_context is not None
                            and validation_result is not None
                            and not self._cleaned
                    ):
                        self._emit_codegen_memory_if_enabled(
                            action_name="validate_codegen",
                            transaction_context=transaction_context,
                            validation_result=validation_result,
                        )
        finally:
            if rift_gate is not None:
                rift_gate.unregister_ticket()

    def execute_codegen(
            self,
            code: str,
            *,
            frame_name: Optional[str] = None,
    ) -> Dict[str, object]:
        """
        Execute generated Python code through the attached codegen system.

        Purpose:
            Keep the public room-facing execution seam on the command surface
            while delegating real validation, namespace construction,
            compile/exec, and lifecycle event publication into the internal
            `CodegenSystem`.

        Contract:
            - Delegates execution into the attached `CodegenSystem`.
            - Returning a value: assign it to a variable named `result`; the
              payload carries it under `result` (`result = {'answer': 42}`
              returns `'result': {'answer': 42}`). A `result` of None, or none
              assigned, adds no `result` key.
            - Printed output: by default what the code prints to stdout comes
              back under `output` (at most the room's
              `RiftConfiguration.codegen_output_limit`, 65,536 characters
              unless set, then one "[output truncated: N more characters not
              kept]" line) and does not reach the host's stdout. A room whose
              configuration turns `codegen_output_capture` off prints to the
              host's stdout instead. `print(..., file=x)` writes to `x`
              (GitHub #337, task 2).
            - State between runs: each run starts from a fresh namespace, so a
              name one run defines is gone when the run ends. Keep what a later
              run needs on the room's workstation, which room code reaches as
              `workstation`: `workstation.bind_object('rows', rows)` in one run,
              `workstation.get('rows')` in a later one. A function bound this way
              keeps working in later runs (GitHub #339).
            - Every payload names its run (`run_id`); a runtime failure in room
              code also names where it failed - the innermost room-code frame of
              the traceback: a line of this run, a line inside a function an
              earlier run defined (that run's id), or the room line that called
              the melder or library code that raised (GitHub #339). The room
              keeps every accepted run's source until it is removed, so the line
              can be quoted.
            - Emits one full-source codegen memory record for the completed
              top-level execution action when room memory is enabled.
            - Requires non-empty `code`. `frame_name` is optional (GitHub #339):
              omitted, it is the room's default runtime frame - its only
              assigned frame - resolved under the command lock as the room's
              other commands resolve it; a `frame_name` given empty is still
              refused.

        Args:
            code:
                Generated Python source to execute.
            frame_name:
                Target frame whose codegen ACL/namespace policy is applied; the
                room's default runtime frame when omitted.

        Returns:
            Dict[str, object]: The execution payload:
                - `accepted` (bool): True when the code passed validation and
                  ran without raising.
                - `frame_name` (str): The target frame.
                - `run_id` (str, always): This run's id - also on a run
                  validation refused.
                - `reason` (str, on refusal): `codegen_execution_validation_failed`
                  or `codegen_execution_runtime_failed`.
                - `validation_issues` (Tuple[str, ...], when validation refused
                  the code): why, one message per issue; the code did not run.
                - `runtime_error` (str, when the code raised): `"<Type>: <message>"`.
                - `runtime_error_line` (int, when the code raised): the line of
                  the innermost room-code frame.
                - `runtime_error_run_id` (str, with `runtime_error_line`): the
                  run whose code holds that line - this run's `run_id`, or an
                  earlier run's.
                - `runtime_error_line_text` (str, when the room kept that run's
                  source): that line, stripped.
                - `result` (object, when the code assigned `result` a value
                  other than None).
                - `output` (str, when the code printed anything): the captured
                  text, also on a run that raised.

        Raises:
            ValueError: If `code` is empty, `frame_name` is given empty, or
                `frame_name` is omitted in a room without a default runtime
                frame ("Rift has no default runtime frame.").

        Threading:
            Reads the attached `CodegenSystem` and resolves the frame under the
            command lock and runs the request - agent code - after releasing
            it, so other commands in the room do not wait on a running script
            and a script that runs a command of this room cannot freeze against
            it (GitHub #274, W5). The engine's own locks are unchanged and still
            take one request at a time.
        """
        self.check_cleaned()
        if not isinstance(code, str) or not code:
            raise ValueError("code cannot be empty.")
        if frame_name is not None and (not isinstance(frame_name, str) or not frame_name):
            raise ValueError("frame_name cannot be empty.")
        # Ticket first, released last (GitHub #274, step 3): admitted before the hook scope, released after the
        # memory record and the post-hooks, so a removal cannot tear the room down under this command's exit.
        rift_gate = self._begin_command_action()
        transaction_context: Optional[CodegenTransactionContext] = None
        execution_result: Optional[CodegenExecutionResult] = None
        try:
            with self._entered_action_hook_scope_if_available(
                    category="codegen",
                    action_name="execute_codegen",
            ):
                try:
                    with self._lock:
                        resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
                        codegen_system = self._require_codegen_system()
                    # The script runs outside the command lock (GitHub #274, W5); the RiftGate ticket stays held.
                    transaction_context, execution_result = (
                        codegen_system.execute_codegen_request(
                            code,
                            frame_name=resolved_frame_name,
                        )
                    )
                    return execution_result.to_payload()
                finally:
                    # Memory before the post-hooks, as codegen commands always had it. None once this command system
                    # was cleaned meanwhile: the same thread removed its own Rift, or a teardown did not wait for it.
                    if (
                            transaction_context is not None
                            and execution_result is not None
                            and not self._cleaned
                    ):
                        self._emit_codegen_memory_if_enabled(
                            action_name="execute_codegen",
                            transaction_context=transaction_context,
                            execution_result=execution_result,
                        )
        finally:
            if rift_gate is not None:
                rift_gate.unregister_ticket()

    def materialize_codegen(
            self,
            code: str,
            *,
            module_name: str,
            frame_name: Optional[str] = None,
    ) -> Dict[str, object]:
        """
        Promote validated codegen source to a live SyntheticModule.

        Purpose:
            The codegen room's missing materialization lane (epic M5, "the
            X"): the residency-ladder Progenitor act. Execution and preview
            lanes stay ephemeral by design; THIS verb is the one explicit
            opt-in step that turns generated source into a durable, importable
            world object. Binding the class inside it afterwards (a Spellbook
            act) mints custody through the landed bind seam and closes the
            codegen -> synthmodule -> bind -> crystal loop.

        Contract:
            - Validation-gated: the source runs through the attached engine's
              full validation policy first; a rejected verdict returns the
              validator's payload marked `materialized: False` and NOTHING is
              registered or published.
            - Accepted source materializes as one SyntheticModule
              (register -> parent shells -> publish -> exec -> importlib
              metadata) with the import hook installed, so plain `import
              <module_name>` resolves onto the world object immediately.
            - Pre-bind sentinel identity: the module carries
              `spell_crystal_id="unbound_codegen"` and
              `binding_signature="codegen_materialized"` until a bind mints
              real custody (rebuild-lane sentinel precedent).
            - Name gate (D-20): after acceptance and before anything is
              registered, a name already in `sys.modules`, under `melder`, a
              standard-library or installed import name, or outside the frame's
              `materialize_modules` generation namespace is refused with a
              `refusal` reason and `materialized: False`.
            - Materialized source runs with the room's filtered builtins, the
              mapping `execute_codegen` gives room code (D-20).
            - R8 no-half-published law: if module exec raises, the module and
              every parent shell this call created are torn down (cleanup)
              before the error propagates, so `sys.modules` is as found.
            - Emits one full-source codegen memory record for the completed
              top-level action when room memory is enabled.
            - `frame_name` is optional (GitHub #339): omitted, it is the room's
              default runtime frame - its only assigned frame - resolved under
              the command lock as the room's other commands resolve it; a
              `frame_name` given empty is still refused.

        Args:
            code:
                Generated Python source to materialize.
            module_name:
                Canonical import name for the new module; every dotted
                segment must be a legal Python identifier.
            frame_name:
                Target frame whose codegen ACL/validation policy applies; the
                room's default runtime frame when omitted.

        Returns:
            Dict[str, object]: `materialized` flag, module identity
            (`module_name`, `source_sha256`, `module_file`), public export
            names, and the validation payload; on a name refusal,
            `materialized` False, `module_name`, the validation payload and
            `refusal`.

        Raises:
            ValueError: If `code` or `module_name` is empty, `frame_name` is
                given empty, `module_name` is not dotted-identifier legal, or
                `frame_name` is omitted in a room without a default runtime
                frame ("Rift has no default runtime frame.").
            RuntimeError: If the room's codegen engine is not attached or the
                command system has been cleaned.
        """
        self.check_cleaned()
        if not isinstance(code, str) or not code:
            raise ValueError("code cannot be empty.")
        if frame_name is not None and (not isinstance(frame_name, str) or not frame_name):
            raise ValueError("frame_name cannot be empty.")
        if not isinstance(module_name, str) or not module_name:
            raise ValueError("module_name cannot be empty.")
        if not all(part.isidentifier() for part in module_name.split(".")):
            raise ValueError(
                "module_name must be dotted-identifier legal; got '{0}'.".format(
                    module_name,
                )
            )
        # Method-local import (Aether `_get_mutation_research` precedent):
        # keeps the crystallizer import chain off nexus module import time.
        from melder.crystallizer.synthetic_module import SyntheticModule
        # Ticket first, released last (GitHub #274, step 3): admitted before the hook scope, released after the
        # memory record and the post-hooks, so a removal cannot tear the room down under this command's exit.
        rift_gate = self._begin_command_action()
        transaction_context: Optional[CodegenTransactionContext] = None
        validation_result: Optional[CodegenValidationResult] = None
        try:
            with self._entered_action_hook_scope_if_available(
                    category="codegen",
                    action_name="materialize_codegen",
            ):
                try:
                    with self._lock:
                        resolved_frame_name = self._resolve_runtime_frame_name(frame_name)
                        codegen_system = self._require_codegen_system()
                        transaction_context, validation_result = (
                            codegen_system.validate_codegen_request(
                                code,
                                frame_name=resolved_frame_name,
                            )
                        )
                        validation_payload = codegen_system.report_validation_result(
                            validation_result,
                        )
                        if not validation_result.accepted:
                            # Refusal lane: the validator's own verdict answers;
                            # no registry or sys.modules mutation happened.
                            return {
                                "materialized": False,
                                "module_name": module_name,
                                "validation": validation_payload,
                            }
                        # D-20 name gate: refuse live, core, stdlib, installed and
                        # out-of-namespace names before anything is registered or
                        # published.
                        refusal = self._refuse_materialize_name(
                            module_name,
                            transaction_context,
                        )
                        if refusal is not None:
                            return {
                                "materialized": False,
                                "module_name": module_name,
                                "validation": validation_payload,
                                "refusal": refusal,
                            }
                        # D-20: materialized code runs with the room's filtered
                        # builtins, the mapping execute_codegen gives room code.
                        room_builtins = codegen_system.build_materialize_builtins(
                            transaction_context,
                        )
                        source_sha256 = hashlib.sha256(
                            code.encode("utf-8"),
                        ).hexdigest()
                        module = SyntheticModule(
                            module_name=module_name,
                            spell_crystal_id="unbound_codegen",
                            source_text=code,
                            source_sha256=source_sha256,
                            binding_signature="codegen_materialized",
                            parent_name=(
                                module_name.rsplit(".", 1)[0]
                                if "." in module_name
                                else None
                            ),
                            is_package=False,
                        )
                        module.merge_namespace({"__builtins__": room_builtins})
                        created_parent_names = self._absent_parent_module_names(
                            module_name,
                            SyntheticModule,
                        )
                        try:
                            module.materialize(install_import_hook=True)
                        except BaseException:
                            # R8 + D-20 (R6): never leave a half-published module
                            # or a parent shell this call created behind.
                            try:
                                module.cleanup()
                            except Exception:
                                pass
                            for parent_name in created_parent_names:
                                with SyntheticModule._registry_lock:
                                    shell = SyntheticModule._registered_modules_by_name.get(
                                        parent_name,
                                    )
                                if shell is not None and not shell.cleaned:
                                    try:
                                        shell.cleanup()
                                    except Exception:
                                        pass
                            raise
                        export_names = sorted(
                            name
                            for name in module.__dict__
                            if not name.startswith("_")
                        )
                        return {
                            "materialized": True,
                            "module_name": module_name,
                            "source_sha256": source_sha256,
                            "module_file": module.__file__,
                            "export_names": export_names,
                            "validation": validation_payload,
                        }
                finally:
                    # Memory before the post-hooks, as codegen commands always had it. None once this command system
                    # was cleaned meanwhile: the same thread removed its own Rift, or a teardown did not wait for it.
                    if (
                            transaction_context is not None
                            and validation_result is not None
                            and not self._cleaned
                    ):
                        self._emit_codegen_memory_if_enabled(
                            action_name="materialize_codegen",
                            transaction_context=transaction_context,
                            validation_result=validation_result,
                        )
        finally:
            if rift_gate is not None:
                rift_gate.unregister_ticket()

    # ------------------------------------------------------------------
    # Research surface (MutationResearch) - full: reads + organization
    # ------------------------------------------------------------------

    @staticmethod
    def _module_name_is_under(module_name: str, module_root: str) -> bool:
        """
        Return whether `module_name` equals `module_root` or sits under it.

        Args:
            module_name:
                Dotted module name.
            module_root:
                Dotted module root.

        Returns:
            bool: True for the root itself or any `root.` descendant.
        """
        return module_name == module_root or module_name.startswith(module_root + ".")

    @staticmethod
    def _absent_parent_module_names(
            module_name: str,
            synthetic_module_type: type,
    ) -> List[str]:
        """
        List the parent package names a materialize would create, deepest first (D-20).

        Contract:
            - A parent counts when it is neither in `sys.modules` nor registered as a SyntheticModule, so the
              failure path removes exactly the shells this call created.

        Args:
            module_name:
                Dotted module name to materialize.
            synthetic_module_type:
                The SyntheticModule class (passed in to keep the crystallizer import method-local).

        Returns:
            List[str]: Parent names, deepest first.
        """
        parts = module_name.split(".")
        parent_names = [".".join(parts[:index]) for index in range(1, len(parts))]
        with synthetic_module_type._registry_lock:
            registered = set(synthetic_module_type._registered_modules_by_name)
        return [
            parent_name
            for parent_name in reversed(parent_names)
            if parent_name not in sys.modules and parent_name not in registered
        ]

    def _refuse_materialize_name(
            self,
            module_name: str,
            transaction_context: Optional[CodegenTransactionContext],
    ) -> Optional[str]:
        """
        Return why `materialize_codegen` refuses `module_name`, or None (D-20).

        Contract:
            - Hard refusals, under every posture: a name already in `sys.modules`; a name under the protected core
              root; a standard-library root; an installed top-level import name.
            - Frame refusals, from the compiled surface: a name under a denied generation root; a name under none
              of the allowed generation roots when the frame declares any. A frame that declares none (and the
              no-projection default) admits any new name that passes the hard refusals (the owner, 2026-10-25).
            - Policy in the room's own process - defence in depth, not isolation.

        Args:
            module_name:
                Dotted-identifier-legal module name.
            transaction_context:
                The accepted request's context; its projection carries the compiled surface.

        Returns:
            Optional[str]: The refusal reason naming the module name, or None.
        """
        from melder.nexus.acl.configurations.profiles.codegen.stdlib_import_sets import (
            PROTECTED_GENERATION_MODULE_ROOTS,
        )
        if module_name in sys.modules:
            return (
                "Module name '{0}' is already loaded; materialize_codegen does not replace a "
                "live module.".format(module_name)
            )
        top_root = module_name.split(".", 1)[0]
        if top_root in PROTECTED_GENERATION_MODULE_ROOTS:
            return "Module name '{0}' is under the protected core root '{1}'.".format(
                module_name,
                top_root,
            )
        if top_root in sys.stdlib_module_names:
            return "Module name '{0}' is a standard-library name ('{1}').".format(
                module_name,
                top_root,
            )
        if top_root in importlib.metadata.packages_distributions():
            return "Module name '{0}' is an installed import name ('{1}').".format(
                module_name,
                top_root,
            )
        projection = (
            transaction_context.projection
            if transaction_context is not None
            else None
        )
        surface = (
            getattr(projection, "compiled_access_surface", None)
            if projection is not None
            else None
        )
        if surface is None:
            return None
        for denied_root in getattr(surface, "denied_generation_module_roots", tuple()):
            if self._module_name_is_under(module_name, denied_root):
                return "Module name '{0}' is under the denied generation root '{1}'.".format(
                    module_name,
                    denied_root,
                )
        allowed_roots = getattr(surface, "generation_module_roots", None)
        if allowed_roots is not None and not any(
                self._module_name_is_under(module_name, allowed_root)
                for allowed_root in allowed_roots
        ):
            return (
                "Module name '{0}' is outside this frame's generation namespace "
                "({1}).".format(
                    module_name,
                    ", ".join(allowed_roots) if allowed_roots else "no roots",
                )
            )
        return None

    def _require_live_mutation_research(self) -> MutationResearch:
        """
        Return the Aether-hosted MutationResearch root, when it is live.

        Contract:
            - Non-constructing peek (the command path never births MR).
            - Teach-grade refusal when research is absent or inactive: a
              user ASKING for research deserves an error, not a None.

        Returns:
            MutationResearch: The live, activated root.

        Raises:
            RuntimeError: If the root does not exist, is cleaned, or is
                not activated.
        """
        research = self._aether._mutation_research
        if research is None or research.cleaned or not research.activated:
            raise RuntimeError(
                "MutationResearch is not active in this world; activate the "
                "root (configuration + activate) before using research "
                "commands."
            )
        return research

    def research_walk(self, lane: str = "default") -> object:
        """
        Return one research lane's line of versions with its ancestry hop.

        Only versions that a linked world holds are listed (#428).

        Args:
            lane: Lane name or id; the default lane when omitted.

        Returns:
            object: Ordered node payloads (detached).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_walk",
                frame_name=None,
        ), self._lock:
            return self._room_research_walk(self._require_live_mutation_research(), lane)

    def research_history(self, spell_id: str) -> object:
        """
        Return everything the research record knows about one identity.

        Only a version that a linked world holds is answered, and others are left out (#428).

        Args:
            spell_id: Binding-signature SHA256 to report on.

        Returns:
            object: History payload (holder lane, record, journal events).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_history",
                frame_name=None,
        ), self._lock:
            return self._room_research_history(self._require_live_mutation_research(), spell_id)

    def research_heads(self) -> object:
        """
        Return the tip identity of every open research lane.

        Contract:
            - Each tip is the newest version recorded on its lane that a linked
              world holds (#428) - the last such one registered there - and
              not the version the spell's SpellIndex has active. After a notch
              back to an older version, the tip still names the newer one;
              `research_residency(spell_id)` says which version is active
              (GitHub #339).
            - Open lanes only; a lane with none that is held, an empty one
              included, maps to None.

        Returns:
            object: lane name -> tip spell id mapping (detached).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_heads",
                frame_name=None,
        ), self._lock:
            return self._room_research_heads(self._require_live_mutation_research())

    def research_residency(self, spell_id: str) -> object:
        """
        Return the query-time residency join for one identity.

        Where the version lives is read from the linked worlds that hold it (#428).

        Args:
            spell_id: Binding-signature SHA256 to locate.

        Returns:
            object: Residency payload (declared/runtime/custody verdicts).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_residency",
                frame_name=None,
        ), self._lock:
            return self._room_research_residency(self._require_live_mutation_research(), spell_id)

    def research_diff(
            self,
            left_spell_id: str,
            right_spell_id: str,
            *,
            strategy: Optional[str] = None,
    ) -> object:
        """
        Return a derived diff between two research identities.

        Both versions must be held by a linked world (#428).

        Args:
            left_spell_id: Left version identity.
            right_spell_id: Right version identity.
            strategy: Registered diff strategy. None picks the kind-aware
                room default: "structural" for spell pairs (the room's
                reasoning layer; "source" for whole-module text, "parts"
                for per-class/function grain), and the root's "members"
                default for composition pairs. An explicit unknown name
                surfaces the engine's KeyError - the room never silently
                reroutes a caller's strategy ask (BUG-044 law).

        Returns:
            object: Detached diff verdict.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_diff",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._room_research_diff(research, left_spell_id, right_spell_id, strategy)

    def research_campaign_view(self, campaign: str) -> object:
        """
        Return everything the record knows about one research campaign.

        Only versions that a linked world holds are listed (#428).

        Args:
            campaign: Campaign stamp to gather.

        Returns:
            object: Campaign payload (nodes, transitions, lanes involved).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_campaign_view",
                frame_name=None,
        ), self._lock:
            return self._room_research_campaign_view(self._require_live_mutation_research(), campaign)

    def research_create_lane(
            self,
            name: str,
            *,
            lane_type: Optional[str] = None,
            attach_to: Optional[str] = None,
            attach_at_spell_id: Optional[str] = None,
            reason: Optional[str] = None,
    ) -> object:
        """
        Create one research lane, optionally anchored onto an existing node.

        The anchor must be held by a linked world (#428).

        Args:
            name: Unique lane name.
            lane_type: Optional policy vocabulary word
                (development/experiment/production/test); experiment when
                omitted.
            attach_to: Optional lane (name or id) to anchor onto.
            attach_at_spell_id: Node identity within `attach_to`.
            reason: Optional reason line.

        Returns:
            object: The new lane's describe() payload (detached).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_create_lane",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            reach = self._research_reach()
            self._research_assert_reached(research, reach, attach_at_spell_id)
            lane = research.research_set().create_lane(
                name,
                lane_type=lane_type,
                attach_to=attach_to,
                attach_at_spell_id=attach_at_spell_id,
                reason=reason,
            )
            return self._research_lane_row(research, reach, lane.describe())

    def research_attach(
            self,
            lane: str,
            *,
            onto: str,
            at_spell_id: str,
            reason: Optional[str] = None,
    ) -> None:
        """
        Anchor one lane's ancestry onto another lane's node.

        The anchor must be held by a linked world (#428).

        Args:
            lane: Lane (name or id) being organized.
            onto: Lane (name or id) to anchor onto.
            at_spell_id: Node identity within `onto`.
            reason: Optional reason line.

        Returns:
            None.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_attach",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            self._research_assert_reached(research, self._research_reach(), at_spell_id)
            research.research_set().attach(
                lane,
                onto=onto,
                at_spell_id=at_spell_id,
                reason=reason,
            )

    def research_detach(
            self,
            lane: str,
            *,
            reason: Optional[str] = None,
    ) -> None:
        """
        Remove one lane's ancestry anchor.

        Args:
            lane: Lane (name or id) being organized.
            reason: Optional reason line.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_detach",
                frame_name=None,
        ), self._lock:
            self._require_live_mutation_research().research_set().detach(
                lane,
                reason=reason,
            )

    def research_join(
            self,
            lane: str,
            *,
            into: str,
            collapse: bool = False,
            force: bool = False,
            reason: Optional[str] = None,
    ) -> object:
        """
        Finish one lane into a receiving lane (divergence-aware).

        The receiving lane names only versions that a linked world holds; a refusal names no other (#428).

        Args:
            lane: Source lane (name or id) to finish.
            into: Receiving lane (name or id).
            collapse: Move only the tip when True.
            force: Permit a divergent join (explicit supersede).
            reason: Optional reason line.

        Returns:
            object: The receiving lane's describe() payload (detached).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_join",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            reach = self._research_reach()
            try:
                receiver = research.research_set().join(
                    lane, into=into, collapse=collapse, force=force, reason=reason,
                )
            except RuntimeError as refusal:
                # A divergent join names both tips, which may be out of the room's reach; no chain to the original.
                raise RuntimeError(self._scrub_research_ids(research, reach, str(refusal))) from None
            return self._research_lane_row(research, reach, receiver.describe())

    def research_archive(
            self,
            lane: str,
            *,
            reason: Optional[str] = None,
    ) -> None:
        """
        Retire one dead-end research lane from the active view.

        Args:
            lane: Lane (name or id) to archive.
            reason: Optional reason line.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_archive",
                frame_name=None,
        ), self._lock:
            self._require_live_mutation_research().research_set().archive(
                lane,
                reason=reason,
            )

    def research_set_campaign(self, campaign: str) -> None:
        """
        Set the ambient research-campaign stamp for this world's records.

        Args:
            campaign: Non-empty campaign name.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_set_campaign",
                frame_name=None,
        ), self._lock:
            self._require_live_mutation_research().set_active_campaign(
                campaign,
            )

    def research_clear_campaign(self) -> None:
        """
        Clear the ambient research-campaign stamp.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_clear_campaign",
                frame_name=None,
        ), self._lock:
            self._require_live_mutation_research().clear_active_campaign()

    # ------------------------------------------------------------------
    # Foresight surface (MutationResearch) - source / impact / graph /
    # drift / candidate preview. Read-only by law: nothing here executes,
    # binds, or records.
    # ------------------------------------------------------------------

    def research_source(
            self,
            spell_id: str,
            *,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Return the code of one spell's module world (or one module of it).

        Only a version that a linked world holds is read (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world to read.
            module_name: Optional single module to return.

        Returns:
            object: Per-module source rows (recorded-first, live-disk
                fallback, honest text_unavailable).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_source",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._research_version_read(
                research, spell_id, lambda version: research.source_view(version, module_name=module_name),
            )

    def research_impact(
            self,
            *,
            spell_id: Optional[str] = None,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Return one blast radius joined with research residency.

        Only versions that a linked world holds are counted and can be at the centre (#428).

        Args:
            spell_id: Optional spell SHA256 at the blast center.
            module_name: Optional canonical module name at the blast center.

        Returns:
            object: Radius payload plus the per-spell `research` join
                (declared/lane/campaign rows).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_impact",
                frame_name=None,
        ), self._lock:
            return self._room_research_impact(self._require_live_mutation_research(), spell_id, module_name)

    def research_module_graph(self, spell_id: str) -> object:
        """
        Return one spell's module world as a walkable graph payload.

        Only a version that a linked world holds is read (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world to walk.

        Returns:
            object: Modules, dependency edges, local reverse edges,
                export surfaces, fingerprints, paths, and load order.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_module_graph",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._research_version_read(research, spell_id, research.module_graph_view)

    def research_source_drift(self) -> object:
        """
        Return the full recorded-vs-disk drift report with radii.

        Only the modules of versions that a linked world holds are reported (#428).

        Returns:
            object: Drift statuses per sealed module plus blast radii for
                every module that is not unchanged.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_source_drift",
                frame_name=None,
        ), self._lock:
            return self._room_research_source_drift(self._require_live_mutation_research())

    def research_module(
            self,
            spell_id: str,
            module_name: str,
    ) -> object:
        """
        Return the full crystal dossier for one module of one version.

        Only a version that a linked world holds is read (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world carries it.
            module_name: Module to gather.

        Returns:
            object: Source (labeled synthetic/user/live_disk), fingerprint,
                path, deps, local importers, export surface, drift.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_module",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._research_version_read(
                research, spell_id, lambda version: research.module_view(version, module_name),
            )

    def research_part(
            self,
            spell_id: str,
            part_name: str,
            *,
            kind: Optional[str] = None,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Return one named top-level function/class's text from a version.

        Only a version that a linked world holds is searched (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world to search.
            part_name: Top-level part name.
            kind: Optional "function" or "class" filter.
            module_name: Optional single module to search.

        Returns:
            object: Part text + span + carrying module, or an honest miss.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_part",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._room_research_part(research, spell_id, part_name, kind, module_name)

    def research_part_diff(
            self,
            left_spell_id: str,
            right_spell_id: str,
            part_name: str,
            *,
            kind: Optional[str] = None,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Unified text diff of one named part between two versions + radius.

        Both versions must be held by a linked world (#428).

        Args:
            left_spell_id: Left version identity.
            right_spell_id: Right version identity.
            part_name: Top-level part name to compare.
            kind: Optional "function" or "class" filter.
            module_name: Optional single module to search on both sides.

        Returns:
            object: Per-side found flags/modules/kinds, unified diff of the
                part text (recorded material only), and the carrying
                module's residency-joined blast radius.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_part_diff",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._room_research_part_diff(research, left_spell_id, right_spell_id, part_name, kind, module_name)

    def research_parts(
            self,
            spell_id: str,
            *,
            module_name: Optional[str] = None,
    ) -> object:
        """
        Return every top-level class/function of a version, with code.

        Only a version that a linked world holds is listed (#428).

        Args:
            spell_id: Binding-signature SHA256 whose world to inventory.
            module_name: Optional single module to inventory.

        Returns:
            object: Per-module part rows (name/kind/span/text) with
                per-module honesty (text_unavailable / parse_error).

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_parts",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._research_version_read(
                research, spell_id, lambda version: research.parts_view(version, module_name=module_name),
            )

    def research_preview(
            self,
            code: str,
            *,
            against_spell_id: Optional[str] = None,
            module_name: Optional[str] = None,
            frame_name: Optional[str] = None,
    ) -> object:
        """
        Mock one candidate codegen and report what would happen next.

        A version compared with must be held by a linked world (#428).

        Purpose:
            The codegen room's foresight centerpiece: BEFORE anything
            executes or binds, report what the candidate defines and
            imports, the would-be source + structural diff against the
            version it would replace, the current blast radius of that
            replacement joined with research residency, and - when a
            frame_name is supplied - the room's normal codegen validation
            verdict for the candidate.

        Contract:
            - Read-only: nothing executes, binds, or records.
            - Validation is optional because it is frame-scoped; without a
              frame_name the `validation` section is None and the agent can
              call validate_codegen separately.

        Args:
            code: Candidate Python source text.
            against_spell_id: Optional current version it would replace.
            module_name: Optional module identity when no against-version
                exists.
            frame_name: Optional frame for the namespace-scoped validation
                pass.

        Returns:
            object: The root preview payload plus a `validation` section.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        validation: Optional[object] = None
        if frame_name is not None:
            validation = self.validate_codegen(code, frame_name=frame_name)
        with self._entered_command_action(
                action_name="research_preview",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            reach = self._research_reach()
            self._research_assert_reached(research, reach, against_spell_id)
            preview: Dict[str, Any] = research.preview_candidate(
                code,
                against_spell_id=against_spell_id,
                module_name=module_name,
            )
            self._keep_research_preview_in_reach(research, reach, preview)
        preview["validation"] = validation
        return preview

    def research_synthesize(
            self,
            base_spell_id: str,
            donor_spell_id: str,
            *,
            take_functions: Optional[object] = None,
            take_classes: Optional[object] = None,
            stage_ancestry: bool = False,
    ) -> object:
        """
        Surgically compose one candidate from two recorded versions.

        Both versions must be held by a linked world (#428).

        Purpose:
            The codegen-workshop composition verb: take named top-level
            functions/classes from the donor version's root module, splice
            them into the base version's, and return the composed source
            with its full foresight preview. With stage_ancestry=True the
            two parents stage for the next world entry, so executing the
            composed candidate mints the multi-parent node automatically.

        Args:
            base_spell_id: Version being upgraded.
            donor_spell_id: Version parts are taken from.
            take_functions: Top-level function names to take.
            take_classes: Top-level class names to take.
            stage_ancestry: Stage [base, donor] as the next entry's parents.

        Returns:
            object: Synthesis verdict incl. composed_source, selections,
                provenance, and the preview payload.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_synthesize",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            reach = self._research_reach()
            self._research_assert_reached(research, reach, base_spell_id, donor_spell_id)
            verdict: Dict[str, Any] = research.synthesize_candidate(
                base_spell_id,
                donor_spell_id,
                take_functions=cast("Optional[List[str]]", take_functions),
                take_classes=cast("Optional[List[str]]", take_classes),
                stage_ancestry=stage_ancestry,
            )
            if verdict["preview"] is not None:
                self._keep_research_preview_in_reach(research, reach, verdict["preview"])
            return verdict

    def research_stage_ancestry(self, parent_spell_ids: object) -> None:
        """
        Stage parent ancestry for the NEXT world entry (one-shot).

        Every parent must be held by a linked world (#428).

        Args:
            parent_spell_ids: Non-empty list of declared parent identities.

        Returns:
            None.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_stage_ancestry",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            if isinstance(parent_spell_ids, list):
                # The research root refuses anything but a list itself.
                self._research_assert_reached(research, self._research_reach(), *parent_spell_ids)
            research.stage_ancestry(cast("List[str]", parent_spell_ids))

    def research_clear_staged_ancestry(self) -> None:
        """
        Clear the staged parent ancestry without consuming it.

        Returns:
            None.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_clear_staged_ancestry",
                frame_name=None,
        ), self._lock:
            self._require_live_mutation_research().clear_staged_ancestry()

    # ------------------------------------------------------------------
    # Composition surface (GroupedResearchNode) - register / recompose
    # are organization verbs (codegen-only); the reads live on both room
    # types. Compositions are PURELY INFORMATIONAL by law.
    # ------------------------------------------------------------------

    def research_group_register(
            self,
            member_spell_ids: object,
            *,
            lane: Optional[str] = None,
            reason: Optional[str] = None,
    ) -> object:
        """
        Declare one subsystem composition over declared versions.

        Every member must be held by a linked world (#428).

        Args:
            member_spell_ids: Non-empty member identities to pin.
            lane: Optional lane (name or id); default lane when omitted.
            reason: Optional reason line.

        Returns:
            object: The new composition node's describe() payload.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_register",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            reach = self._research_reach()
            members = list(cast("Iterable[str]", member_spell_ids)) if member_spell_ids else []
            self._research_assert_reached(research, reach, *members)
            # Root facade (not the set directly): the ambient campaign
            # stamp rides compositions exactly as it rides runtime
            # auto-records (parity law).
            node = research.register_group(
                members,
                lane=lane,
                reason=reason,
            )
            return self._research_node_contents(research, reach, node.describe())

    def research_group_recompose(
            self,
            previous_group_id: str,
            *,
            add: Optional[object] = None,
            remove: Optional[object] = None,
            reason: Optional[str] = None,
    ) -> object:
        """
        Evolve one composition forward (iterate-and-add).

        The composition and every member added or removed must be held by a linked world (#428).

        Args:
            previous_group_id: The composition being evolved.
            add: Member identities to add.
            remove: Member identities to drop.
            reason: Optional reason line.

        Returns:
            object: The new composition node's describe() payload.

        Raises:
            ValueError: If the version named is held by no world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_recompose",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            reach = self._research_reach()
            added = list(cast("Iterable[str]", add)) if add else None
            removed = list(cast("Iterable[str]", remove)) if remove else None
            self._research_assert_reached(research, reach, previous_group_id, *(added or ()), *(removed or ()))
            # Root facade: ambient campaign stamp (parity law).
            node = research.recompose_group(
                previous_group_id,
                add=added,
                remove=removed,
                reason=reason,
            )
            return self._research_node_contents(research, reach, node.describe())

    def research_group_view(self, group_id: str) -> object:
        """
        Return one composition's roster with residence and drift truth.

        Only the members that a linked world holds are listed and counted (#428).

        Args:
            group_id: Composition identity to gather.

        Returns:
            object: Roster + per-member lane joins + behind drift flags.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_view",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_view(self._require_live_mutation_research(), group_id)

    def research_group_diff(
            self,
            left_group_id: str,
            right_group_id: str,
            *,
            strategy: str = "members",
    ) -> object:
        """
        Return a derived diff between two recorded compositions.

        Only the members that a linked world holds are compared (#428).

        Args:
            left_group_id: Left composition identity.
            right_group_id: Right composition identity.
            strategy: Registered grouped strategy ("members" default:
                added/removed members + lane-evidenced version moves).

        Returns:
            object: Detached grouped-diff verdict.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_diff",
                frame_name=None,
        ), self._lock:
            research = self._require_live_mutation_research()
            return self._room_research_group_diff(research, left_group_id, right_group_id, strategy)

    def research_group_impact(self, group_id: str) -> object:
        """
        Return one composition's union blast radius with closure math.

        Only the members and versions that a linked world holds are counted (#428).

        Args:
            group_id: Composition identity at the blast center.

        Returns:
            object: Union radius, internal/outbound split, closure
                fraction, affected compositions, residency join.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_impact",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_impact(self._require_live_mutation_research(), group_id)

    def research_group_footprint(self, group_id: str) -> object:
        """
        Return one composition's physical shadow (module footprint).

        Only the modules of members that a linked world holds are listed (#428).

        Args:
            group_id: Composition identity to shadow.

        Returns:
            object: Union of member module worlds, per-module member map,
                shared modules, honest unknown-custody members.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_footprint",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_footprint(self._require_live_mutation_research(), group_id)

    def research_group_drift(self, group_id: str) -> object:
        """
        Return recorded-vs-disk drift filtered to one composition.

        Only the modules of members that a linked world holds are reported (#428).

        Args:
            group_id: Composition identity to check.

        Returns:
            object: Footprint-narrowed drift statuses, radii, and counts.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_drift",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_drift(self._require_live_mutation_research(), group_id)

    def research_group_history(
            self,
            group_id: str,
            *,
            campaign: Optional[str] = None,
    ) -> object:
        """
        Return the journal story of one subsystem area.

        Members and events of versions that no linked world holds are left out (#428).

        Args:
            group_id: Composition identity to gather around.
            campaign: Optional campaign stamp - narrow the area's story
                to one effort (the WHERE x WHEN join).

        Returns:
            object: Subsystem-lane, member, and member-lane events in
                journal order, campaign stamps intact.

        Raises:
            ValueError: If no member of the composition is held by a world this room is linked to.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_group_history",
                frame_name=None,
        ), self._lock:
            return self._room_research_group_history(self._require_live_mutation_research(), group_id, campaign)

    def research_recent(self, *, limit: int = 50) -> object:
        """
        Return the newest journal events across the whole record.

        Only events of versions that a linked world holds are listed (#428).

        Purpose:
            The cold-landing read: "what happened here lately" in one
            call, before choosing where to work.

        Args:
            limit: Bound on the number of newest entries.

        Returns:
            object: Newest journal entries in journal order, with the
                total entry count and next sequence.
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="research_recent",
                frame_name=None,
        ), self._lock:
            return self._room_research_recent(self._require_live_mutation_research(), limit)

    def _emit_codegen_memory_if_enabled(
            self,
            *,
            action_name: str,
            transaction_context: CodegenTransactionContext,
            validation_result: Optional[CodegenValidationResult] = None,
            execution_result: Optional[CodegenExecutionResult] = None,
    ) -> None:
        """
        Emit one full-source codegen memory record when room memory is enabled.

        Args:
            action_name:
                Stable public action name.
            transaction_context:
                Shared transaction context for the completed action.
            validation_result:
                Optional validation result for `validate_codegen(...)`.
            execution_result:
                Optional execution result for `execute_codegen(...)`.

        Returns:
            None.

        Raises:
            ValueError:
                If neither result object is supplied.
        """
        memory_system = self._get_memory_system_if_available()
        if memory_system is None or not memory_system.memory_enabled:
            return
        if validation_result is None and execution_result is None:
            raise ValueError(
                "One codegen result object must be provided for memory emission."
            )
        metadata: Dict[str, object] = {
            "surface": "codegen",
            "command_system_id": self._id,
            "owner_space_id": self._owner_space_id,
            "transaction_id": transaction_context.transaction_id,
            "code": transaction_context.code,
            "code_hash": transaction_context.code_hash,
        }
        if validation_result is not None:
            metadata["phase"] = "validate"
            metadata["accepted"] = validation_result.accepted
            if validation_result.reason is not None:
                metadata["reason"] = validation_result.reason
            if len(validation_result.validation_issues) > 0:
                metadata["validation_issues"] = validation_result.validation_issues
        if execution_result is not None:
            metadata["phase"] = "execute"
            metadata["accepted"] = execution_result.accepted
            metadata["result_present"] = execution_result.result is not None
            if execution_result.reason is not None:
                metadata["reason"] = execution_result.reason
            if len(execution_result.validation_issues) > 0:
                metadata["validation_issues"] = execution_result.validation_issues
            if execution_result.runtime_error is not None:
                metadata["runtime_error"] = execution_result.runtime_error
        memory_system.create_and_emit_memory(
            frame_name=transaction_context.frame_name,
            action_name=action_name,
            metadata=metadata,
        )

    def _require_codegen_system(self) -> CodegenSystem:
        """
        Return the attached room-owned `CodegenSystem`.

        Returns:
            CodegenSystem: Attached codegen system.

        Raises:
            RuntimeError:
                If the room has not attached a codegen system yet.
        """
        if self._codegen_system is None:
            raise RuntimeError("codegen system is not attached.")
        return self._codegen_system

    def _keep_research_preview_in_reach(
            self,
            research: MutationResearch,
            reach: Set[str],
            preview: Dict[str, Any],
    ) -> None:
        """
        Keep a candidate preview's impact to what the room may see (#428).

        Args:
            research: The live research root.
            reach: `_research_reach()`.
            preview: A `preview_candidate` payload, changed in place.

        Returns:
            None.
        """
        if preview["impact"] is not None:
            modules = self._research_room_modules(research, reach)[0]
            preview["impact"] = self._research_radius_row(reach, preview["impact"], modules)

    def _scrub_research_ids(self, research: MutationResearch, reach: Set[str], message: str) -> str:
        """
        Take out of a research refusal every identity that the room may not see (#428).

        Args:
            research: The live research root.
            reach: `_research_reach()`.
            message: The root's message.

        Returns:
            str: The message, each 64-character hex identity out of reach given as "(out of reach)".
        """
        return re.sub(
            r"\b[0-9a-f]{64}\b",
            lambda found: (
                found.group(0) if self._research_is_reached(research, reach, found.group(0)) else "(out of reach)"
            ),
            message,
        )

    def _list_supported_command_methods_tuple(self) -> Tuple[str, ...]:
        """
        Return the codegen room's command list without any gate or room-policy
        filtering.

        Contract:
            - The two shared frame-navigation names (`link_frame`,
              `get_nexus_frame`), then the selected codegen runtime helpers,
              then the codegen execution seams and research commands, then the
              DevOps commands `devops_list_incidents` and
              `devops_validate_pending` (GitHub #380), then the two help
              commands `describe_commands` and `describe_command` (GitHub
              #339), in stable presentation order.
            - The single source of truth for this room's list:
              `list_supported_command_methods()` returns it inside its gate and
              `run_command` dispatches only these names.

        Returns:
            Tuple[str, ...]: The codegen room's command-method names.
        """
        return (
            ("link_frame", "get_nexus_frame")
            + self._CODEGEN_RUNTIME_HELPER_METHOD_NAMES
            + self._CODEGEN_COMMAND_METHOD_NAMES
            + self._DEVOPS_COMMAND_METHOD_NAMES
            + self._HELP_COMMAND_METHOD_NAMES
        )

    def list_supported_command_methods(self) -> Tuple[str, ...]:
        """
        Return the public command methods supported by codegen rooms.

        Purpose:
            Preserve the explicitly approved shared frame-navigation surface,
            append the selected codegen runtime helpers, then the codegen
            execution seams, then the two DevOps commands, and then the two
            help commands.

        Returns:
            Tuple[str, ...]: Shared frame-navigation names plus selected
                codegen helper and execution method names, then
                `devops_list_incidents` and `devops_validate_pending`, then
                `describe_commands` and `describe_command`
                (`_list_supported_command_methods_tuple()`).
        """
        self.check_cleaned()
        with self._entered_command_action(
                action_name="list_supported_command_methods",
                frame_name=None,
        ):
            return self._list_supported_command_methods_tuple()

