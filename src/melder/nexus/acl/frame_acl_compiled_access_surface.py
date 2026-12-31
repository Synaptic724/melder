import threading
from typing import TYPE_CHECKING, Dict, Optional, Tuple

from melder.nexus.acl.frame_acl_published_access import FrameACLAccessLists
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.id_builder import IDBuilder

if TYPE_CHECKING:
    from melder.nexus.acl.frame_acl_published_access import FrameACLPublishedAccess


class CompiledFrameACLAccessSurface(Cleanable):
    """

    Purpose:
        Hold one derived consumer-facing ACL access surface for a frame.

    Contract:
        - Contains only derived access answers, never raw ACL config objects.
        - The frame-wide answers (payload fields, commands, codegen controls) don't change after construction.
        - With `published` set, the conduit and spell lists are worked out from what the frame publishes each time
          they're read, so a room shows what is there now (GitHub #594); `read()` gives them all from one copy.
          Without it, the lists given at construction are the answers.
        - Uses an instance lock because cleanup clears grouped consumer-facing
          fields together in a nogil runtime.

    Lifecycle:
        Cleanup is idempotent and clears all owned derived data, and cleans the published access it owns.

    Registration:
        MELDER KERNEL - guarded. Produced by `FrameACLCompiler`; never
        user-constructed.

    Subsystem Context:
        The consumer-facing output of ACL compilation and the object the
        viewer, command, and codegen layers actually consult. A Rift stores it
        as projection state.

    System Context:
        "Contains only DERIVED ACCESS ANSWERS, never raw ACL config objects" is
        the boundary that makes this safe downstream. A consumer holding raw
        configuration could inspect or mutate policy while answering an
        authorization question; holding only answers means the worst it can do
        is read a verdict.
        The rules are the other half. A rule change replaces the whole surface
        rather than editing it, so a consumer mid-operation is judged by one set
        of rules. That is why the Nexus refresh path blocks entrants and drains
        before applying new projections. What the rules are asked about is what
        is published now, so a new spell or conduit is judged at its first read.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. CompiledFrameACLAccessSurface runtime object. Melder kernel machinery:
        read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_lock",
        "_frame_name",
        "_configuration_id",
        "_view_profile_name",
        "_view_profile_version",
        "_codegen_profile_name",
        "_codegen_profile_version",
        "_codegen_imports_enabled",
        "_allowed_import_module_roots",
        "_denied_import_module_roots",
        "_denied_builtin_names",
        "_static_only_denied_builtin_names",
        "_generation_module_roots",
        "_denied_generation_module_roots",
        "_codegen_unsafe_reflection_allowed",
        "_codegen_dunder_access_allowed",
        "_codegen_recursive_codegen_allowed",
        "_command_frame_enabled",
        "_allowed_kinds",
        "_allowed_commands",
        "_frame_payload_fields",
        "_visible_conduit_ids",
        "_visible_spell_keys",
        "_visible_spell_index_ids",
        "_enabled_conduit_ids",
        "_enabled_spell_index_ids",
        "_conduit_payload_sections_by_id",
        "_spell_payload_sections_by_key",
        "_metadata",
        "_published",
    ]

    def __init__(
            self,
            *,
            frame_name: str,
            configuration_id: str,
            view_profile_name: str,
            view_profile_version: str,
            codegen_profile_name: str,
            codegen_profile_version: str,
            codegen_imports_enabled: bool = False,
            allowed_import_module_roots: Optional[Tuple[str, ...]] = None,
            denied_import_module_roots: Tuple[str, ...] = tuple(),
            denied_builtin_names: Tuple[str, ...] = tuple(),
            static_only_denied_builtin_names: Tuple[str, ...] = tuple(),
            generation_module_roots: Optional[Tuple[str, ...]] = None,
            denied_generation_module_roots: Tuple[str, ...] = tuple(),
            codegen_unsafe_reflection_allowed: bool = False,
            codegen_dunder_access_allowed: bool = False,
            codegen_recursive_codegen_allowed: bool = False,
            command_frame_enabled: bool = False,
            allowed_kinds: Tuple[str, ...],
            allowed_commands: Tuple[str, ...],
            frame_payload_fields: Tuple[str, ...],
            visible_conduit_ids: Tuple[str, ...],
            visible_spell_keys: Tuple[Tuple[str, str], ...],
            visible_spell_index_ids: Tuple[str, ...],
            enabled_conduit_ids: Tuple[str, ...] = tuple(),
            enabled_spell_index_ids: Tuple[str, ...] = tuple(),
            conduit_payload_sections_by_id: Dict[str, Tuple[str, ...]],
            spell_payload_sections_by_key: Dict[Tuple[str, str], Tuple[str, ...]],
            metadata: Optional[Dict[str, object]] = None,
            published: Optional[FrameACLPublishedAccess] = None,
    ) -> None:
        """
        Initialize one compiled frame ACL access surface.

        Args:
            frame_name:
                Frame name this surface applies to.
            configuration_id:
                Source ACL configuration id.
            view_profile_name:
                Effective reusable view profile name.
            view_profile_version:
                Effective reusable view profile version.
            codegen_profile_name:
                Effective reusable codegen profile name.
            codegen_profile_version:
                Effective reusable codegen profile version.
            command_frame_enabled:
                True when frame-level command access is enabled.
            allowed_kinds:
                Sorted visible kind names.
            allowed_commands:
                Sorted allowed command names.
            frame_payload_fields:
                Sorted frame payload fields currently visible.
            visible_conduit_ids:
                Sorted visible conduit ids.
            visible_spell_keys:
                Sorted visible spell record keys.
            visible_spell_index_ids:
                Sorted visible spell index ids compiled from selector-aware
                spell visibility.
            enabled_conduit_ids:
                Sorted conduit ids enabled for command access.
            enabled_spell_index_ids:
                Sorted spell index ids enabled for command access.
            conduit_payload_sections_by_id:
                Visible conduit payload sections keyed by conduit id.
            spell_payload_sections_by_key:
                Visible spell payload sections keyed by spell record key.
            metadata:
                Optional consumer-facing metadata map.
            published:
                Judges what the frame publishes, for a live surface; the surface then owns it and the list
                arguments aren't read. None for a surface with fixed lists.
        Contract:
            - Stores only derived ACL answers, never raw config or descriptor
              objects.
            - Normalizes sequence/dict inputs into owned tuples and dictionaries
              so the surface remains value-oriented after compilation.
            - Captures the exact profile/config identity used to produce the
              compiled answers.

        Returns:
            None.
        """
        super().__init__()
        self._id: str = IDBuilder.create_id()
        self._lock: threading.RLock = threading.RLock()
        self._frame_name: str = frame_name
        self._configuration_id: str = configuration_id
        self._view_profile_name: str = view_profile_name
        self._view_profile_version: str = view_profile_version
        self._codegen_profile_name: str = codegen_profile_name
        self._codegen_profile_version: str = codegen_profile_version
        self._codegen_imports_enabled: bool = bool(codegen_imports_enabled)
        self._allowed_import_module_roots: Optional[Tuple[str, ...]] = (
            tuple(allowed_import_module_roots) if allowed_import_module_roots is not None else None
        )
        self._denied_import_module_roots: Tuple[str, ...] = tuple(
            denied_import_module_roots
        )
        self._denied_builtin_names: Tuple[str, ...] = tuple(
            denied_builtin_names
        )
        self._static_only_denied_builtin_names: Tuple[str, ...] = tuple(
            static_only_denied_builtin_names
        )
        self._generation_module_roots: Optional[Tuple[str, ...]] = (
            tuple(generation_module_roots)
            if generation_module_roots is not None
            else None
        )
        self._denied_generation_module_roots: Tuple[str, ...] = tuple(
            denied_generation_module_roots
        )
        self._codegen_unsafe_reflection_allowed: bool = bool(
            codegen_unsafe_reflection_allowed
        )
        self._codegen_dunder_access_allowed: bool = bool(
            codegen_dunder_access_allowed
        )
        self._codegen_recursive_codegen_allowed: bool = bool(
            codegen_recursive_codegen_allowed
        )
        self._command_frame_enabled: bool = bool(command_frame_enabled)
        self._allowed_kinds: Tuple[str, ...] = tuple(allowed_kinds)
        self._allowed_commands: Tuple[str, ...] = tuple(allowed_commands)
        self._frame_payload_fields: Tuple[str, ...] = tuple(frame_payload_fields)
        self._visible_conduit_ids: Tuple[str, ...] = tuple(visible_conduit_ids)
        self._visible_spell_keys: Tuple[Tuple[str, str], ...] = tuple(
            visible_spell_keys
        )
        self._visible_spell_index_ids: Tuple[str, ...] = tuple(
            visible_spell_index_ids
        )
        self._enabled_conduit_ids: Tuple[str, ...] = tuple(enabled_conduit_ids)
        self._enabled_spell_index_ids: Tuple[str, ...] = tuple(
            enabled_spell_index_ids
        )
        self._conduit_payload_sections_by_id: Dict[str, Tuple[str, ...]] = {
            conduit_id: tuple(sections)
            for conduit_id, sections in conduit_payload_sections_by_id.items()
        }
        self._spell_payload_sections_by_key: Dict[
            Tuple[str, str],
            Tuple[str, ...],
        ] = {
            record_key: tuple(sections)
            for record_key, sections in spell_payload_sections_by_key.items()
        }
        self._metadata: Dict[str, object] = dict(metadata) if metadata else {}
        self._published: Optional[FrameACLPublishedAccess] = published

    def cleanup(self) -> None:
        """
        Idempotently clear the compiled access surface.

        Contract:
            - Safe to call more than once.
            - Clears owned derived dictionaries before dropping references.
            - Leaves future callers to fail through `check_cleaned()`.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            self._conduit_payload_sections_by_id.clear()
            self._spell_payload_sections_by_key.clear()
            self._metadata.clear()
            if self._published is not None:
                self._published.cleanup()
            del self._published

            del self._frame_name
            del self._configuration_id
            del self._view_profile_name
            del self._view_profile_version
            del self._codegen_profile_name
            del self._codegen_profile_version
            del self._codegen_imports_enabled
            del self._allowed_import_module_roots
            del self._denied_import_module_roots
            del self._denied_builtin_names
            del self._static_only_denied_builtin_names
            del self._generation_module_roots
            del self._denied_generation_module_roots
            del self._codegen_unsafe_reflection_allowed
            del self._codegen_dunder_access_allowed
            del self._codegen_recursive_codegen_allowed
            del self._command_frame_enabled
            del self._allowed_kinds
            del self._allowed_commands
            del self._frame_payload_fields
            del self._visible_conduit_ids
            del self._visible_spell_keys
            del self._visible_spell_index_ids
            del self._enabled_conduit_ids
            del self._enabled_spell_index_ids
            del self._conduit_payload_sections_by_id
            del self._spell_payload_sections_by_key
            del self._metadata
            del self._id
        del self._lock

    @property
    def frame_name(self) -> str:
        """
        Return the frame name this compiled surface applies to.

        Returns:
            str: Target frame name.
        """
        self.check_cleaned()
        return self._frame_name

    @property
    def configuration_id(self) -> str:
        """
        Return the source ACL configuration id.

        Returns:
            str: Configuration id used to compile this surface.
        """
        self.check_cleaned()
        return self._configuration_id

    @property
    def view_profile_name(self) -> str:
        """
        Return the effective view profile name used during compilation.

        Returns:
            str: Effective view profile name.
        """
        self.check_cleaned()
        return self._view_profile_name

    @property
    def view_profile_version(self) -> str:
        """
        Return the effective view profile version used during compilation.

        Returns:
            str: Effective view profile version.
        """
        self.check_cleaned()
        return self._view_profile_version

    @property
    def codegen_profile_name(self) -> str:
        """
        Return the effective codegen profile name used during compilation.

        Returns:
            str: Effective codegen profile name.
        """
        self.check_cleaned()
        return self._codegen_profile_name

    @property
    def codegen_profile_version(self) -> str:
        """
        Return the effective codegen profile version used during compilation.

        Returns:
            str: Effective codegen profile version.
        """
        self.check_cleaned()
        return self._codegen_profile_version

    @property
    def codegen_imports_enabled(self) -> bool:
        """
        Return whether codegen import statements are enabled.

        Returns:
            bool: True when import statements are enabled.
        """
        self.check_cleaned()
        return self._codegen_imports_enabled

    @property
    def allowed_import_module_roots(self) -> Optional[Tuple[str, ...]]:
        """
        Return the allowed import module roots for codegen validation.

        Returns:
            Optional[Tuple[str, ...]]: Allowed import module roots; None when no allow list applies, so only the
                denied ones are refused, and empty when nothing may be imported.
        """
        self.check_cleaned()
        return self._allowed_import_module_roots

    @property
    def denied_import_module_roots(self) -> Tuple[str, ...]:
        """
        Return the denied import module roots for codegen validation.

        Returns:
            Tuple[str, ...]: Denied import module roots.
        """
        self.check_cleaned()
        return self._denied_import_module_roots

    @property
    def denied_builtin_names(self) -> Tuple[str, ...]:
        """
        Return builtin names denied to codegen validation/runtime.

        Returns:
            Tuple[str, ...]: Denied builtin names.
        """
        self.check_cleaned()
        return self._denied_builtin_names

    @property
    def static_only_denied_builtin_names(self) -> Tuple[str, ...]:
        """
        Return builtin names refused by the static codegen gates but kept at run time.

        Contract:
            These names (the `__import__` builtin, wherever an import list applies) are refused by the builtin
            gate and name resolution, but are NOT removed from the room's runtime `__builtins__`; the runtime
            `__import__` is wrapped to check each import's root instead. Empty when no import list applies.

        Returns:
            Tuple[str, ...]: Static-only denied builtin names.
        """
        self.check_cleaned()
        return self._static_only_denied_builtin_names

    @property
    def generation_module_roots(self) -> Optional[Tuple[str, ...]]:
        """
        Return the frame's generation namespace for `materialize_codegen` (D-20).

        Contract:
            None when the frame declares no `materialize_modules` allow rule: then any new name that passes the
            verb's hard refusals materializes. Otherwise only names equal to or under one of these roots do.

        Returns:
            Optional[Tuple[str, ...]]: Allowed generation roots, or None when undeclared.
        """
        self.check_cleaned()
        return self._generation_module_roots

    @property
    def denied_generation_module_roots(self) -> Tuple[str, ...]:
        """
        Return the generation roots `materialize_codegen` refuses for this frame (D-20).

        Returns:
            Tuple[str, ...]: Denied generation roots.
        """
        self.check_cleaned()
        return self._denied_generation_module_roots

    @property
    def codegen_unsafe_reflection_allowed(self) -> bool:
        """
        Return whether unsafe reflection is allowed for codegen.

        Returns:
            bool: True when unsafe reflection is allowed.
        """
        self.check_cleaned()
        return self._codegen_unsafe_reflection_allowed

    @property
    def codegen_dunder_access_allowed(self) -> bool:
        """
        Return whether dunder access is allowed for codegen.

        Returns:
            bool: True when dunder access is allowed.
        """
        self.check_cleaned()
        return self._codegen_dunder_access_allowed

    @property
    def codegen_recursive_codegen_allowed(self) -> bool:
        """
        Return whether recursive codegen is allowed.

        Returns:
            bool: True when recursive codegen is allowed.
        """
        self.check_cleaned()
        return self._codegen_recursive_codegen_allowed

    @property
    def command_frame_enabled(self) -> bool:
        """
        Return whether frame-level command access is enabled.

        Returns:
            bool: True when frame command access is enabled.
        """
        self.check_cleaned()
        return self._command_frame_enabled

    @property
    def allowed_kinds(self) -> Tuple[str, ...]:
        """
        Return the visible high-level kinds in this compiled surface.

        Contract:
            With published access, "conduit" and "spell" are there when one is shown now.

        Returns:
            Tuple[str, ...]: Visible kind names such as frame/conduit/spell.
        """
        self.check_cleaned()
        if self._published is None:
            return self._allowed_kinds
        return self.read_kinds(self._published.read())

    @property
    def allowed_commands(self) -> Tuple[str, ...]:
        """
        Return the effective allowed command names.

        Returns:
            Tuple[str, ...]: Command names allowed by the compiled ACL.
        """
        self.check_cleaned()
        return self._allowed_commands

    @property
    def frame_payload_fields(self) -> Tuple[str, ...]:
        """
        Return the visible frame payload fields.

        Returns:
            Tuple[str, ...]: Frame payload field names visible to consumers.
        """
        self.check_cleaned()
        return self._frame_payload_fields

    @property
    def visible_conduit_ids(self) -> Tuple[str, ...]:
        """
        Return the visible conduit ids.

        Returns:
            Tuple[str, ...]: Conduit ids visible under the compiled ACL.
        """
        self.check_cleaned()
        if self._published is None:
            return self._visible_conduit_ids
        return self._published.read_visible_conduits()[0]

    @property
    def visible_spell_keys(self) -> Tuple[Tuple[str, str], ...]:
        """
        Return the visible spell record keys.

        Returns:
            Tuple[Tuple[str, str], ...]: Visible `(spellbook_id, spell_id)` keys.
        """
        self.check_cleaned()
        if self._published is None:
            return self._visible_spell_keys
        return self._published.read().visible_spell_keys

    @property
    def visible_spell_index_ids(self) -> Tuple[str, ...]:
        """
        Return the visible spell index ids.

        Returns:
            Tuple[str, ...]: Visible stable SpellIndex ids.
        """
        self.check_cleaned()
        if self._published is None:
            return self._visible_spell_index_ids
        return self._published.read().visible_spell_index_ids

    @property
    def enabled_conduit_ids(self) -> Tuple[str, ...]:
        """
        Return conduit ids enabled for command access.

        Returns:
            Tuple[str, ...]: Enabled conduit ids.
        """
        self.check_cleaned()
        if self._published is None:
            return self._enabled_conduit_ids
        return self._published.read_enabled_conduit_ids()

    @property
    def enabled_spell_index_ids(self) -> Tuple[str, ...]:
        """
        Return spell index ids enabled for command access.

        Returns:
            Tuple[str, ...]: Enabled SpellIndex ids.
        """
        self.check_cleaned()
        if self._published is None:
            return self._enabled_spell_index_ids
        return self._published.read().enabled_spell_index_ids

    @property
    def conduit_payload_sections_by_id(self) -> Dict[str, Tuple[str, ...]]:
        """
        Return conduit payload-section visibility keyed by conduit id.

        Contract:
            Returns a detached dictionary so callers cannot mutate internal
            section maps directly.

        Returns:
            Dict[str, Tuple[str, ...]]: Visible conduit payload sections.
        """
        self.check_cleaned()
        if self._published is None:
            return dict(self._conduit_payload_sections_by_id)
        return self._published.read_visible_conduits()[1]

    @property
    def spell_payload_sections_by_key(self) -> Dict[Tuple[str, str], Tuple[str, ...]]:
        """
        Return spell payload-section visibility keyed by spell record key.

        Contract:
            Returns a detached dictionary so callers cannot mutate internal
            section maps directly.

        Returns:
            Dict[Tuple[str, str], Tuple[str, ...]]: Visible spell payload sections.
        """
        self.check_cleaned()
        if self._published is None:
            return dict(self._spell_payload_sections_by_key)
        return self._published.read().spell_payload_sections_by_key

    @property
    def metadata(self) -> Dict[str, object]:
        """
        Return compiled-surface metadata.

        Contract:
            Returns a detached dictionary so callers cannot mutate internal
            metadata directly. With published access, the visible and enabled
            counts are those of what is published now.

        Returns:
            Dict[str, object]: Consumer-facing compiled-surface metadata.
        """
        self.check_cleaned()
        metadata = dict(self._metadata)
        if self._published is not None:
            lists = self._published.read()
            metadata.update({
                "visible_conduit_count": len(lists.visible_conduit_ids),
                "visible_spell_count": len(lists.visible_spell_keys),
                "visible_spell_index_count": len(lists.visible_spell_index_ids),
                "enabled_conduit_count": len(lists.enabled_conduit_ids),
                "enabled_spell_index_count": len(lists.enabled_spell_index_ids),
            })
        return metadata

    def read(self) -> FrameACLAccessLists:
        """
        Return every per-record list at once, all as of one moment.

        Contract:
            A call that needs more than one list takes them here, so they agree with each other.

        Returns:
            FrameACLAccessLists: The lists.

        Raises:
            RuntimeError: If the surface has been cleaned.
        """
        self.check_cleaned()
        if self._published is not None:
            return self._published.read()
        return FrameACLAccessLists(
            visible_conduit_ids=self._visible_conduit_ids,
            conduit_payload_sections_by_id=dict(self._conduit_payload_sections_by_id),
            visible_spell_keys=self._visible_spell_keys,
            visible_spell_index_ids=self._visible_spell_index_ids,
            spell_payload_sections_by_key=dict(self._spell_payload_sections_by_key),
            enabled_conduit_ids=self._enabled_conduit_ids,
            enabled_spell_index_ids=self._enabled_spell_index_ids,
        )

    def read_kinds(self, lists: FrameACLAccessLists) -> Tuple[str, ...]:
        """
        Return the kinds that go with one reading of the lists.

        Args:
            lists: What `read()` returned.

        Returns:
            Tuple[str, ...]: Sorted kind names: "frame" when payload fields show, "conduit" and "spell" when one is
                listed.
        """
        self.check_cleaned()
        if self._published is None:
            return self._allowed_kinds
        kinds = set(self._allowed_kinds)
        if lists.visible_conduit_ids:
            kinds.add("conduit")
        if lists.visible_spell_keys:
            kinds.add("spell")
        return tuple(sorted(kinds))

    def allows_command_conduit(self, conduit_id: str) -> bool:
        """
        Say whether commands may use one conduit, without listing the others.

        Args:
            conduit_id: The conduit id.

        Returns:
            bool: True when enabled.
        """
        self.check_cleaned()
        if self._published is None:
            return conduit_id in self._enabled_conduit_ids
        return self._published.allows_command_conduit(conduit_id)

    def allows_command_spell_index(self, spell_index_id: str) -> bool:
        """
        Say whether commands may use one spell index, without listing the others.

        Args:
            spell_index_id: The stable spell index id.

        Returns:
            bool: True when enabled.
        """
        self.check_cleaned()
        if self._published is None:
            return spell_index_id in self._enabled_spell_index_ids
        return self._published.allows_command_spell_index(spell_index_id)

    def clone(self) -> CompiledFrameACLAccessSurface:
        """
        Return a copy that the caller owns, with published access of its own.

        Returns:
            CompiledFrameACLAccessSurface: The copy.
        """
        self.check_cleaned()
        return CompiledFrameACLAccessSurface(
            frame_name=self._frame_name,
            configuration_id=self._configuration_id,
            view_profile_name=self._view_profile_name,
            view_profile_version=self._view_profile_version,
            codegen_profile_name=self._codegen_profile_name,
            codegen_profile_version=self._codegen_profile_version,
            codegen_imports_enabled=self._codegen_imports_enabled,
            allowed_import_module_roots=self._allowed_import_module_roots,
            denied_import_module_roots=self._denied_import_module_roots,
            denied_builtin_names=self._denied_builtin_names,
            static_only_denied_builtin_names=self._static_only_denied_builtin_names,
            generation_module_roots=self._generation_module_roots,
            denied_generation_module_roots=self._denied_generation_module_roots,
            codegen_unsafe_reflection_allowed=self._codegen_unsafe_reflection_allowed,
            codegen_dunder_access_allowed=self._codegen_dunder_access_allowed,
            codegen_recursive_codegen_allowed=self._codegen_recursive_codegen_allowed,
            command_frame_enabled=self._command_frame_enabled,
            allowed_kinds=self._allowed_kinds,
            allowed_commands=self._allowed_commands,
            frame_payload_fields=self._frame_payload_fields,
            visible_conduit_ids=self._visible_conduit_ids,
            visible_spell_keys=self._visible_spell_keys,
            visible_spell_index_ids=self._visible_spell_index_ids,
            enabled_conduit_ids=self._enabled_conduit_ids,
            enabled_spell_index_ids=self._enabled_spell_index_ids,
            conduit_payload_sections_by_id=self._conduit_payload_sections_by_id,
            spell_payload_sections_by_key=self._spell_payload_sections_by_key,
            metadata=self._metadata,
            published=self._published.clone() if self._published is not None else None,
        )
