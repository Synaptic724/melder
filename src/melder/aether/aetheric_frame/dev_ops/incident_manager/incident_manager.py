import threading
import time
from collections import deque
from typing import Deque, Dict, List, Optional, Iterable, Mapping, Sequence, Set, Tuple, TYPE_CHECKING, ClassVar

# Melder imports
from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident import Incident
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentRecord
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_severity import IncidentSeverity
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.spellbook.spell_compiler.system.system_diagnostic import SystemDiagnosticSeverity
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError
from melder.utilities.general_base.cleanable import Cleanable
if TYPE_CHECKING:
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.spell_compiler.system.system_diagnostic import SystemDiagnostic



class IncidentManager(Cleanable):
    """
    Frame-local registry of `Incident` records.

    `IncidentManager` is the descriptive side of the DevOps surface. It owns
    the incident objects for one frame, allocates their ids, and provides the
    lookup/filtering entrypoints that tooling, operators, or higher-level
    automation can use to inspect that frame's incident history.

    Since 0.2.8335 (patch incidents_and_change_records_2026_12_15) it keeps
    the incidents of a dynamic frame, each pinned to the Book that owns its
    lineage:
    - `spell_broken` (error): a spell whose own check failed - the root, with
      its root cause and the change that surfaced it or the check that found
      it (`open_broken_spell_incident`);
    - `impacted_by_dependency` (warning): a spell broken only because a spell
      it depends on is; it points at its root, the root lists it, and it
      resolves with its root;
    - `validation_required` (warning): a version a notch or a late bind made
      active that still owes its full check, or a class that takes one
      `cleanup_spell` removed (`open_validation_required_incident`);
    - the ownership transfer's per-event kinds (`create_incident`).
    Melder opens them at its producers and resolves them when the RiskManager
    announces a lineage settled in a Book or gone from it
    (`on_lineage_settled`, registered by `DevOpsManager`).

    Contract:
    - The manager owns every `Incident` it creates.
    - Incident ids are allocated sequentially for the lifetime of the manager.
    - At most one unresolved `spell_broken`, `impacted_by_dependency` or
      `validation_required` incident per (Book, lineage) - the key; a
      re-detection refreshes it, a failed check converts the other two into
      `spell_broken` in place, and a check that fails only for a class it is
      built on converts `spell_broken` or `validation_required` into
      `impacted_by_dependency` under that class's root (GitHub #529). Per-event
      incidents stay outside the key.
    - A root and its dependents are linked both ways, in one locked section.
    - Only melder opens and resolves incidents; labels are an agent's only
      acts. The manager writes no verdict, reason or flag, and meld never
      reads it.
    - A check that passes closes a Book's incidents of the lineage, with two
      exceptions: a dependent closes with its root, and an incident that owes a
      repair (`Incident.repair_owed`, 0.2.8355, GitHub #475) closes only when the
      lineage leaves the Book. Both can be open with their Book's flag down.
    - Retention: the latest `RESOLVED_RETENTION` resolved incidents are kept
      per frame, older resolved ones dropped and cleaned; an unresolved
      incident is never dropped.
    - Query methods return current registry state only; no policy decisions are
      made here.
    - Argument errors raise before anything changes; after cleanup every method
      but `on_lineage_settled` raises RuntimeError.
    - Cleanup is idempotent and tears down child incidents before clearing the
      registry itself.

    Owned State:
    - `_incidents_by_id`: every retained incident, in opening order.
    - `_unresolved_by_key`: (Book id, lineage id) -> the unresolved keyed
      incident's id.
    - `_unresolved_ids_by_lineage`: lineage id -> the unresolved incident ids
      of every kind and Book, in opening order.
    - `_resolved_order`: resolved incident ids, oldest first (retention).

    Threading:
        Registry mutation and id allocation are serialized internally.
        Sequential id allocation means ids are frame-local and monotonic, not
        globally unique across frames.
        The lock is a leaf: while holding it the manager calls nothing outside
        itself and its own `Incident` objects - no RiskManager,
        SpellSystemStates, Spellbook, Spell or mediator - so a producer may call
        in under a spell's window and lock or a Book's lock, and the
        RiskManager's listener call (made with its own lock released, on any
        thread) can never deadlock. Inside, the order is manager lock, then
        incident lock.

    Lifecycle / Cleanup:
        Owned by `DevOpsManager`. Cleanup cleans child incidents FIRST and only
        then clears the registry - children before container, matching the
        repo-wide teardown posture. The RiskManager holds `on_lineage_settled`
        as a borrowed callback until its own cleanup; an announcement after
        this manager's cleanup returns without effect.

    Registration:
        MELDER KERNEL - guarded. Frame-owned; reached through `DevOpsManager`.

    Subsystem Context:
        The DESCRIPTIVE side of DevOps, deliberately opposite the decisive
        side. `RiskManager` and `ChangeControlManager` change what the runtime
        DOES; this manager only records what happened. Its records are read by
        tooling and agents, never by meld.

    System Context:
        "No policy decisions are made here" is the whole contract and it is
        worth respecting strictly. An incident registry that also gated
        behaviour would make recording a problem indistinguishable from
        reacting to one, and every diagnostic write would become a runtime
        risk. Keeping description inert means tooling can record freely -
        including speculative or noisy conditions - without any chance of
        perturbing resolution.
        This is also why the manager exposes filtering and lookup rather than
        subscriptions or hooks: consumers pull the current state when they want
        it, so an operator query can never inject latency into the runtime that
        produced the record.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Frame-local registry of `Incident` records. Melder kernel machinery:
        read it to understand the runtime, do not drive it directly.
    """

    # Resolved incidents kept per frame (settled choice 2); unresolved ones are never dropped.
    RESOLVED_RETENTION: ClassVar[int] = 256
    # The keyed kinds: at most one unresolved incident of these per (Book, lineage).
    KIND_SPELL_BROKEN: ClassVar[str] = "spell_broken"
    KIND_IMPACTED_BY_DEPENDENCY: ClassVar[str] = "impacted_by_dependency"
    KIND_VALIDATION_REQUIRED: ClassVar[str] = "validation_required"
    # The checks that find a broken spell with no change of their own (`found_by`).
    FOUND_BY_MELD: ClassVar[str] = "meld"
    FOUND_BY_VALIDATE_RESOLUTION: ClassVar[str] = "validate_resolution"
    # `resolved_by` of a dependent resolved with its root; the other two are the RiskManager's settled outcomes.
    RESOLVED_WITH_ROOT: ClassVar[str] = "root_resolved"
    # Root-cause codes when no recorded error names one (`root_cause_of`'s `failure_code`).
    CAUSE_STRUCTURE_NOT_VALID: ClassVar[str] = "STRUCTURE_NOT_VALID"
    CAUSE_RESOLUTION_NOT_VALID: ClassVar[str] = "RESOLUTION_NOT_VALID"
    # The diagnostic of a class a Book can't see: the refused class's own problem (`fault_sources`, design D99).
    CAUSE_VISIBILITY_GAP: ClassVar[str] = "visibility_gap_dependency_filtered"
    # The order `list_records` returns: open first, resolved last (opening order inside each).
    _RECORD_STATUS_ORDER: ClassVar[Tuple[IncidentStatus, ...]] = (
        IncidentStatus.open,
        IncidentStatus.acknowledged,
        IncidentStatus.suppressed,
        IncidentStatus.resolved,
    )

    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_incidents_by_id",
        "_next_numeric_id",
        "_devops_information_registry",
        "_unresolved_by_key",
        "_unresolved_ids_by_lineage",
        "_resolved_order",
    ]

    def __init__(
            self,
            devops_information_registry: DevopsInformationRegistry,
    ) -> None:
        """
        Initialize the incident registry.

        Contract:
        - Starts with an empty `incident_id -> Incident` map and empty
          lifecycle indexes (keys, lineages, resolved order).
        - Numeric incident ids begin at `inc-1` for a fresh manager lifetime.
        - Borrows the frame-owned dev-ops information registry for future
          reporting/enrichment consumers.

        Returns:
            None.
        """
        super().__init__()
        if devops_information_registry is None:
            raise ValueError("devops_information_registry cannot be None")
        self._lock: threading.RLock = threading.RLock()
        # incident_id -> Incident
        self._incidents_by_id: Dict[str, Incident] = {}
        self._next_numeric_id: int = 1
        self._devops_information_registry: DevopsInformationRegistry = (
            devops_information_registry
        )
        # (Book id, lineage id) -> id of the unresolved spell_broken / impacted_by_dependency / validation_required
        self._unresolved_by_key: Dict[Tuple[str, str], str] = {}
        # lineage id -> ids of the unresolved incidents of every kind and Book, opening order
        self._unresolved_ids_by_lineage: Dict[str, List[str]] = {}
        # resolved incident ids, oldest first: retention drops from the left
        self._resolved_order: Deque[str] = deque()

    def cleanup(self) -> None:
        """
        Finalize the incident registry and its owned incidents.

        Contract:
        - Idempotent cleanup.
        - Cleans child `Incident` objects before clearing the registry.
        - Clears and drops the lifecycle indexes, drops registry references and
          zeroes the numeric id counter, then drops the lock.

        Returns:
            None.
        """
        if self._cleaned:
            return

        with self._lock:
            if self._cleaned:
                return

            self._cleaned = True

            if self._incidents_by_id is not None:
                # Clean child incidents first.
                for incident in list(self._incidents_by_id.values()):
                    if incident is not None:
                        incident.cleanup()
                self._incidents_by_id.clear()
                del self._incidents_by_id
            for incident_ids in self._unresolved_ids_by_lineage.values():
                incident_ids.clear()
            self._unresolved_ids_by_lineage.clear()
            self._unresolved_by_key.clear()
            self._resolved_order.clear()
            del self._unresolved_ids_by_lineage
            del self._unresolved_by_key
            del self._resolved_order
            self._next_numeric_id = 0
            del self._devops_information_registry

        del self._lock

    @property
    def devops_information_registry(self) -> DevopsInformationRegistry:
        """
        Return the borrowed frame-owned dev-ops information registry.

        Returns:
            DevopsInformationRegistry:
                Borrowed topology/transaction registry for this frame.
        """
        
        with self._lock:
            return self._devops_information_registry

    def _allocate_id(self) -> str:
        """
        Allocate the next incident id.

        Caller contract:
        - `self._lock` must already be held before this helper is called.
        """
        incident_id = f"inc-{self._next_numeric_id}"
        self._next_numeric_id += 1
        return incident_id

    def create_incident(
        self,
        *,
        kind: str,
        severity: IncidentSeverity,
        summary: str,
        spellbook_id: str,
        spell_index_id: str,
        root_cause_code: str,
        root_cause_details: str,
        root_ids: Optional[Iterable[str]] = None,
        details: Optional[Mapping[str, object]] = None,
        conduit_ids: Sequence[str] = (),
        change_id: Optional[str] = None,
        found_by: Optional[str] = None,
        repair_owed: bool = False,
    ) -> Incident:
        """
        Create and register one new per-event `Incident`.

        This is the manager-owned construction path for the incidents that are
        recorded once per event - the ownership transfer's
        `ownership_transfer_failed` and `ownership_transfer_needs_revalidation`.
        The new incident is built under the registry lock, assigned a fresh id,
        inserted into the registry, and then returned as the registry-owned
        object.

        Contract:
            - No dedupe and no key: every call records a new incident, beside
              any keyed incident of the same (Book, lineage).
            - It is unresolved until its Book announces the lineage settled or
              gone (`on_lineage_settled`), like every kind but the dependents.
              With `repair_owed` only "gone" closes it.
            - Argument errors - and a detail that is not a plain value - raise
              before the lock is taken: nothing is recorded and no id is spent.
            - The caller runs the post-open check itself (lifecycle P, step 3).

        Args:
            kind: Incident kind code, for example
                `"ownership_transfer_failed"`; non-empty.
            severity: `IncidentSeverity` value for the new incident.
            summary: Short description of the incident; non-empty.
            spellbook_id: The Book the incident is pinned to (the lineage's
                owner Book); non-empty.
            spell_index_id: The SpellIndex id the incident is tied to;
                non-empty.
            root_cause_code: The failure's code (the transfer passes its
                error's type name); non-empty.
            root_cause_details: The failure's text.
            root_ids: Optional iterable of impacted root spell ids.
            details: Optional structured metadata copied into the incident,
                plain values only (`IncidentRecord.value_details`).
            conduit_ids: The conduits involved (the transfer's source and
                target).
            change_id: The change that surfaced the incident (the transfer's
                TRANSFER_OWNERSHIP request id), if any.
            found_by: The check that found the incident, if any.
            repair_owed: Whether something is missing that no check can bring
                back (an ownership transfer whose undo was incomplete).

        Returns:
            Incident: Newly created, registry-owned incident object.

        Raises:
            ValueError: If `kind`, `summary`, `spellbook_id`,
                `spell_index_id` or `root_cause_code` is empty.
            TypeError: If `details` holds a key that is not a str or a value
                that is not a plain value.
            RuntimeError: If the manager has already been cleaned.

        Threading:
            Takes the manager's leaf lock for the registration only.
        """
        self.check_cleaned()
        subject = f"record a {kind or '<no kind>'} incident"
        self._require_text(subject, "kind", kind)
        self._require_text(subject, "summary", summary)
        self._require_text(subject, "spellbook_id", spellbook_id)
        self._require_text(subject, "spell_index_id", spell_index_id)
        self._require_text(subject, "root_cause_code", root_cause_code)
        # Converted before the lock: a detail that is not a plain value fails here, before any id is spent.
        checked_details = IncidentRecord.value_details(details) if details else None
        with self._lock:
            self.check_cleaned()
            incident = Incident(
                incident_id=self._allocate_id(),
                kind=kind,
                severity=severity,
                summary=summary,
                spellbook_id=spellbook_id,
                opened_at=time.time(),
                spell_index_id=spell_index_id,
                root_ids=root_ids,
                details=checked_details,
                conduit_ids=conduit_ids,
                change_id=change_id,
                found_by=found_by,
                root_cause_code=root_cause_code,
                root_cause_details=root_cause_details,
                repair_owed=repair_owed,
            )
            self._register_locked(incident, keyed=False)
            return incident

    def get_incident(self, incident_id: str) -> Optional[Incident]:
        """
        Return one incident by id, if present.

        Args:
            incident_id: Identifier previously returned by `create_incident()`.

        Returns:
            Optional[Incident]: Matching incident, or `None` if not found.

        Raises:
            RuntimeError: If the manager has already been cleaned.
        """
        
        with self._lock:
            return self._incidents_by_id.get(incident_id)

    def list_incidents(
        self,
        *,
        status: Optional[IncidentStatus] = None,
        spell_index_id: Optional[str] = None,
        kind: Optional[str] = None,
    ) -> List[Incident]:
        """
        Return a filtered snapshot of the incident registry.

        Filtering is additive: every supplied filter must match for the
        incident to be included in the returned snapshot.

        Args:
            status: Optional `IncidentStatus` filter.
            spell_index_id: Optional SpellIndex-id filter.
            kind: Optional incident-kind filter.

        Returns:
            List[Incident]: Snapshot of matching incidents.

        Raises:
            RuntimeError: If the manager has already been cleaned.
        """
        
        with self._lock:
            result: List[Incident] = []
            for inc in self._incidents_by_id.values():
                if status is not None and inc.status is not status:
                    continue
                if (
                    spell_index_id is not None
                    and inc.spell_index_id != spell_index_id
                ):
                    continue
                if kind is not None and inc.kind != kind:
                    continue
                result.append(inc)

            return result

    def open_broken_spell_incident(
        self,
        *,
        spellbook_id: str,
        spell_index_id: str,
        spell_id: str,
        spell_name: str,
        summary: str,
        root_cause_code: str,
        root_cause_details: str,
        change_id: Optional[str],
        found_by: Optional[str],
        conduit_ids: Sequence[str],
        dependents: Sequence[Tuple[str, str]],
    ) -> str:
        """
        Open or refresh the `spell_broken` root of (Book, lineage), and the dependents it explains.

        Purpose:
            The producers' call when a spell's own check failed (a late bind, a
            notch, the meld gate, `validate_resolution()`): record the root
            cause once per key, and name each spell broken only because of it.

        Contract (lifecycle O, one locked section):
            - O1: no unresolved keyed incident on the key - a new `spell_broken`
              root (severity error) opens with every field given and
              `root_ids=(spell_id,)`.
            - O2: a `spell_broken` root holds the key - it is refreshed: count
              + 1, summary, root cause and root ids replaced, conduit ids added,
              and the change id and found_by filled only where it has none.
            - O3: a `validation_required` or `impacted_by_dependency` incident
              holds the key - it converts into the `spell_broken` root in
              place (same id, count + 1), keeping its change id or found_by
              where the call gives none; a converted dependent leaves its
              former root's list and points at no root.
            - O4: for each dependent pair (owner Book, lineage), first
              occurrence only and never the root's own key, an unresolved key
              that holds nothing opens an `impacted_by_dependency` incident
              (severity warning) pinned to its own Book, with the root's cause,
              the call's change id or found_by and conduits, and one summary
              line naming the root; root and dependent are linked both ways. A
              key holding `impacted_by_dependency` is refreshed and stays with
              the root that opened it; a key holding `spell_broken` or
              `validation_required` is left as it is and not linked (U21).
            - Labels are kept through refresh and conversion. Nothing about the
              RiskManager is read here: the producer filters the dependents
              (`lineage_has_open_reason`) and runs the post-open check.

        Args:
            spellbook_id: The lineage's owner Book; non-empty.
            spell_index_id: The broken spell's lineage; non-empty.
            spell_id: The broken version's spell id; non-empty.
            spell_name: The broken spell's name, named in the dependents'
                summary line and in argument errors; non-empty.
            summary: One line naming the failure; non-empty.
            root_cause_code: The failure's code (`root_cause_of`); non-empty.
            root_cause_details: The failure's text.
            change_id: The change that surfaced the failure, or None.
            found_by: The check that found it (`FOUND_BY_MELD`,
                `FOUND_BY_VALIDATE_RESOLUTION`), or None. Exactly one of
                `change_id` and `found_by` is given.
            conduit_ids: The conduits involved.
            dependents: (owner Book id, lineage id) pairs of the spells broken
                only because of this one.

        Returns:
            str: The root incident's id.

        Raises:
            ValueError: Before anything changes, for an empty Book, lineage,
                spell id, spell name, summary or root-cause code, an empty
                string as change id or found_by, both or neither of them given,
                or a dependent pair with an empty member.
            RuntimeError: If the manager has been cleaned.

        Threading:
            One hold of the manager's leaf lock covers the root and every
            dependent, so the links are never seen half made.
        """
        self.check_cleaned()
        self._check_broken_spell_arguments(
            spellbook_id=spellbook_id, spell_index_id=spell_index_id, spell_id=spell_id, spell_name=spell_name,
            summary=summary, root_cause_code=root_cause_code, change_id=change_id, found_by=found_by,
            dependents=dependents,
        )
        with self._lock:
            self.check_cleaned()
            now = time.time()
            root = self._open_root_locked(
                spellbook_id=spellbook_id, spell_index_id=spell_index_id, spell_id=spell_id, summary=summary,
                root_cause_code=root_cause_code, root_cause_details=root_cause_details, change_id=change_id,
                found_by=found_by, conduit_ids=conduit_ids, now=now,
            )
            self._open_dependents_locked(
                root,
                summary=self._dependent_line(
                    spell_name=spell_name, spell_id=spell_id, spellbook_id=spellbook_id, root_id=root.id,
                ),
                root_key=(spellbook_id, spell_index_id), root_cause_code=root_cause_code,
                root_cause_details=root_cause_details, change_id=change_id, found_by=found_by,
                conduit_ids=conduit_ids, dependents=dependents, now=now,
            )
            return root.id

    def broken_spell_incident_id(self, spellbook_id: str, spell_index_id: str) -> Optional[str]:
        """
        Return the id of the unresolved `spell_broken` incident of (Book, lineage), or None.

        Purpose:
            A producer that points a class at its cause asks this before it checks the cause again.

        Contract:
            - Reads only.

        Args:
            spellbook_id: The Book.
            spell_index_id: The lineage.

        Returns:
            Optional[str]: The incident's id, or None when the key holds no unresolved `spell_broken`.

        Raises:
            RuntimeError: If the manager has been cleaned.

        Threading:
            One hold of the manager's leaf lock.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            held = self._held_locked((spellbook_id, spell_index_id))
            return held.id if held is not None and held.kind == self.KIND_SPELL_BROKEN else None

    def open_impacted_by_dependency_incident(
        self,
        *,
        spellbook_id: str,
        spell_index_id: str,
        causes: Sequence[Tuple[str, str, str]],
        change_id: Optional[str],
        found_by: Optional[str],
        conduit_ids: Sequence[str],
    ) -> Optional[str]:
        """
        Point a class refused only for what it is built on at the incident of its cause (GitHub #529, design D25).

        Purpose:
            The producers' call when a class's full check failed on faults of other classes alone, after those
            classes have their own `spell_broken` incidents.

        Contract:
            - The root is the first of `causes` - (Book id, lineage id, spell name) - whose key holds an unresolved
              `spell_broken` incident; with none, nothing changes and None is returned.
            - The class's key holds nothing: an `impacted_by_dependency` incident (severity warning) opens under the
              root, with the root's cause, the given change id or check and conduits, and the line naming the root;
              both are linked.
            - `validation_required`, or a `spell_broken` incident of its own that the class no longer has a fault
              for: converted in place (same id, count + 1) into `impacted_by_dependency` under the root, and what
              pointed to it points to the root.
            - `impacted_by_dependency` already: left under its root, unchanged (an incident keeps one cause).
            - The root's own key: unchanged.

        Args:
            spellbook_id: The Book the class is pinned to; non-empty.
            spell_index_id: The class's lineage; non-empty.
            causes: The candidate causes, in the order they are tried.
            change_id: The change that surfaced the failure, or None.
            found_by: The check that found it, or None. Exactly one of `change_id` and `found_by` is given.
            conduit_ids: The conduits involved.

        Returns:
            Optional[str]: The id of the class's incident, or None when no cause has a `spell_broken` incident.

        Raises:
            ValueError: Before anything changes, for an empty Book or lineage, an empty string as change id or
                found_by, or both or neither of them.
            RuntimeError: If the manager has been cleaned.

        Threading:
            One hold of the manager's leaf lock covers the root and the class, so the link is never seen half made.
        """
        self.check_cleaned()
        subject = f"open an impacted_by_dependency incident for lineage {spell_index_id}"
        self._require_text(subject, "spellbook_id", spellbook_id)
        self._require_text(subject, "spell_index_id", spell_index_id)
        if (change_id is None) == (found_by is None):
            raise ValueError(f"Cannot {subject}: give exactly one of change_id and found_by.")
        self._require_text(subject, "change_id" if found_by is None else "found_by", change_id or found_by)
        with self._lock:
            self.check_cleaned()
            for cause_book, cause_lineage, cause_name in causes:
                root = self._held_locked((cause_book, cause_lineage))
                if root is not None and root.kind == self.KIND_SPELL_BROKEN:
                    return self._point_at_root_locked(
                        root, root_name=cause_name, key=(spellbook_id, spell_index_id), change_id=change_id,
                        found_by=found_by, conduit_ids=conduit_ids, now=time.time(),
                    )
            return None

    def _point_at_root_locked(
        self,
        root: Incident,
        *,
        root_name: str,
        key: Tuple[str, str],
        change_id: Optional[str],
        found_by: Optional[str],
        conduit_ids: Sequence[str],
        now: float,
    ) -> str:
        """
        Internal

        Open or convert the class's incident into a dependent of `root` (`open_impacted_by_dependency_incident`).

        Caller contract:
            `self._lock` must already be held; `root` is an unresolved `spell_broken` incident.

        Returns:
            str: The id of the incident now on the key.
        """
        held = self._held_locked(key)
        if held is not None and (held is root or held.kind == self.KIND_IMPACTED_BY_DEPENDENCY):
            return held.id
        summary = self._dependent_line(
            spell_name=root_name, spell_id=root.root_ids[0], spellbook_id=root.spellbook_id, root_id=root.id,
        )
        if held is None:
            held = Incident(
                incident_id=self._allocate_id(),
                kind=self.KIND_IMPACTED_BY_DEPENDENCY,
                severity=IncidentSeverity.warning,
                summary=summary,
                spellbook_id=key[0],
                opened_at=now,
                spell_index_id=key[1],
                conduit_ids=conduit_ids,
                change_id=change_id,
                found_by=found_by,
                root_cause_code=root.root_cause_code,
                root_cause_details=root.root_cause_details,
                root_incident_id=root.id,
            )
            self._register_locked(held, keyed=True)
        else:
            moved = held.dependent_incident_ids
            held._convert(
                kind=self.KIND_IMPACTED_BY_DEPENDENCY, severity=IncidentSeverity.warning, summary=summary,
                root_cause_code=root.root_cause_code, root_cause_details=root.root_cause_details, root_ids=(),
                conduit_ids=conduit_ids, change_id=change_id, found_by=found_by, seen_at=now,
                root_incident_id=root.id,
            )
            # What pointed to this class fails for the root now, too.
            for dependent_id in moved:
                held._remove_dependent(dependent_id)
                dependent = self._incidents_by_id.get(dependent_id)
                if dependent is not None and dependent.status is not IncidentStatus.resolved:
                    dependent._relink(
                        root_incident_id=root.id, summary=summary, root_cause_code=root.root_cause_code,
                        root_cause_details=root.root_cause_details,
                    )
                    root._add_dependent(dependent_id)
        root._add_dependent(held.id)
        return held.id

    def open_validation_required_incident(
        self,
        *,
        spellbook_id: str,
        spell_index_id: str,
        spell_id: str,
        spell_name: str,
        summary: str,
        change_id: str,
        conduit_ids: Sequence[str],
    ) -> str:
        """
        Open or refresh the `validation_required` incident of (Book, lineage).

        Purpose:
            The producers' call when a notch or a late bind made a version
            active that was not found broken and still owes its full check
            (every phase, as a meld runs them), or when `cleanup_spell` removed
            a class that it takes (GitHub #387).

        Contract (lifecycle V):
            - V1: the key holds nothing unresolved - a `validation_required`
              incident (severity warning) opens with the change id,
              `root_ids=(spell_id,)` and no root cause.
            - V2: the key holds `validation_required` - it is refreshed and the
              latest change wins: summary, root ids and change id replaced,
              conduit ids added, count + 1. The owed check is now the version
              this call names.
            - A key holding `spell_broken` or `impacted_by_dependency` is left
              as it is and its id returned (U22).

        Args:
            spellbook_id: The lineage's owner Book; non-empty.
            spell_index_id: The version's lineage; non-empty.
            spell_id: The version made active; non-empty.
            spell_name: The version's name, named in argument errors;
                non-empty.
            summary: One line naming the owed check; non-empty.
            change_id: The notch's or late bind's change id; non-empty.
            conduit_ids: The conduits involved.

        Returns:
            str: The id of the incident now on the key.

        Raises:
            ValueError: Before anything changes, for any empty argument.
            RuntimeError: If the manager has been cleaned.

        Threading:
            One hold of the manager's leaf lock.
        """
        self.check_cleaned()
        subject = f"open a validation_required incident for spell '{spell_name}' (spell_id {spell_id})"
        for name, value in (
            ("spellbook_id", spellbook_id), ("spell_index_id", spell_index_id), ("spell_id", spell_id),
            ("spell_name", spell_name), ("summary", summary), ("change_id", change_id),
        ):
            self._require_text(subject, name, value)
        with self._lock:
            self.check_cleaned()
            now = time.time()
            held = self._held_locked((spellbook_id, spell_index_id))
            if held is None:
                incident = Incident(
                    incident_id=self._allocate_id(),
                    kind=self.KIND_VALIDATION_REQUIRED,
                    severity=IncidentSeverity.warning,
                    summary=summary,
                    spellbook_id=spellbook_id,
                    opened_at=now,
                    spell_index_id=spell_index_id,
                    root_ids=(spell_id,),
                    conduit_ids=conduit_ids,
                    change_id=change_id,
                )
                self._register_locked(incident, keyed=True)
                return incident.id
            if held.kind == self.KIND_VALIDATION_REQUIRED:
                # The latest change wins: the owed check is now the version this call names (melder_0, 2026-12-15).
                held._refresh(
                    seen_at=now, summary=summary, root_ids=(spell_id,), conduit_ids=conduit_ids, change_id=change_id,
                )
            return held.id

    def on_lineage_settled(self, spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """
        Resolve the incidents a RiskManager announcement settles - the RiskManager's lineage-settled listener.

        Purpose:
            Melder resolves an incident when its spell has nothing left to
            check in its Book, or when its lineage leaves its Book or the
            frame. `DevOpsManager` registers this bound method with
            `RiskManager.add_lineage_settled_listener`; producers also call it
            for their post-open check.

        Contract (lifecycle S):
            - `RiskManager.LINEAGE_SETTLED_VALIDATED` with a Book: that Book's
              unresolved incidents of the lineage resolve "validated", except
              dependents (a dependent resolves with its root) and those that owe
              a repair, which a passed check doesn't bring.
            - `RiskManager.LINEAGE_SETTLED_REMOVED` with a Book (the lineage
              left that Book's buckets: a disposal, a transfer out): that
              Book's unresolved incidents of the lineage resolve "removed", of
              every kind. With None (the lineage left the frame): every Book's.
            - Then every unresolved dependent of each `spell_broken` root just
              resolved resolves with it, `resolved_by="root_resolved"`.
            - Then retention: while more than `RESOLVED_RETENTION` incidents
              are resolved, the oldest resolved one is dropped and cleaned.
            - Idempotent: an unknown lineage, or one with nothing unresolved, is
              a no-op, so a repeated announcement changes nothing.
            - The one non-throwing method after cleanup: an announcement can
              race frame teardown, so once the manager is cleaned it returns
              without effect (before validating anything).

        Args:
            spellbook_id: The Book the lineage settled in or left, or None when
                it left the frame.
            lineage_id: The lineage (SpellIndex id); non-empty.
            outcome: One of the RiskManager's two outcomes, read from it at
                call time.

        Returns:
            None.

        Raises:
            ValueError: For an empty lineage, an empty-string Book, an outcome
                other than the RiskManager's two, or "validated" without a
                Book - a RiskManager bug, which the RiskManager logs at ERROR.

        Threading:
            Called by the RiskManager with its own lock released, on any
            thread; one hold of the manager's leaf lock. A call that races
            the cleanup itself can meet the lock already deleted and raise
            AttributeError, which the RiskManager logs like any listener error.
        """
        # Checked first through the `cleaned` property, then again under the lock: an announcement can race teardown.
        if self.cleaned:
            return
        self._check_settlement(spellbook_id, lineage_id, outcome)
        with self._lock:
            if self._cleaned:
                return
            now = time.time()
            chosen = self._settled_incidents_locked(spellbook_id, lineage_id, outcome)
            for incident in chosen:
                self._resolve_locked(incident, resolved_by=outcome, resolved_at=now)
            # Settled choice 6: a dependent resolves with its root.
            for incident in chosen:
                if incident.kind == self.KIND_SPELL_BROKEN:
                    self._resolve_dependents_locked(incident, resolved_at=now)
            self._enforce_retention_locked()

    def list_records(
        self,
        *,
        spellbook_id: str,
        status: Optional[IncidentStatus] = None,
    ) -> Tuple[IncidentRecord, ...]:
        """
        Return one Book's incidents as detached records, open first.

        Purpose:
            The read behind a Nexus room's `devops_list_incidents` (through
            `Conduit._list_incidents`): agents receive `IncidentRecord`s, never
            the live incidents.

        Contract (lifecycle Q):
            - Every retained incident pinned to the Book, optionally only those
              of one status, each as a record taken under its own lock.
            - Ordered by status - open, acknowledged, suppressed, resolved -
              and by opening order inside each status.
            - The tuple and its records are detached: a later change to an
              incident does not reach them.

        Args:
            spellbook_id: The Book; non-empty.
            status: Only incidents of this status, or None for all.

        Returns:
            Tuple[IncidentRecord, ...]: The records.

        Raises:
            ValueError: If `spellbook_id` is empty.
            TypeError: If `status` is neither None nor an `IncidentStatus`
                member (a plain str included).
            RuntimeError: If the manager has been cleaned.

        Threading:
            One hold of the manager's leaf lock.
        """
        self.check_cleaned()
        self._require_text("list a Book's incident records", "spellbook_id", spellbook_id)
        # Read as `object`: the annotation states the contract, this enforces it (a plain str is refused).
        given_status: object = status
        if given_status is not None and not isinstance(given_status, IncidentStatus):
            raise TypeError(
                f"status must be None or an IncidentStatus member; got {given_status!r} of type "
                f"{type(given_status).__name__}."
            )
        with self._lock:
            self.check_cleaned()
            # Records first: each is one consistent snapshot, so filtering and ordering never see a label change.
            records = [
                incident.to_record()
                for incident in self._incidents_by_id.values()
                if incident.spellbook_id == spellbook_id
            ]
        chosen = [record for record in records if status is None or record.status == status]
        chosen.sort(key=lambda record: self._RECORD_STATUS_ORDER.index(IncidentStatus(record.status)))
        return tuple(chosen)

    @staticmethod
    def root_cause_of(
        spell: Spell,
        *,
        diagnostics: Sequence[SystemDiagnostic] = (),
        failure_code: Optional[str] = None,
    ) -> Tuple[str, str]:
        """
        Name the root cause of a spell's failure as (code, details).

        Purpose:
            Producers pass a root cause with every `spell_broken` incident;
            this names it the same way at every producer (lifecycle C).

        Contract (first match wins):
            1. The spell's own Phase-4 errors: the first error whose code is not
               superseded by another code present
               (`SpellbookValidationError.SUPERSEDED_BY`), with its message and,
               when there are others, " (also: <codes>)" naming the other
               distinct codes in issue order, superseded ones left out.
            2. Else the first ERROR diagnostic naming the spell - as its
               `spell_id` or its `root_id`.
            3. Else the first ERROR diagnostic (a visibility failure records its
               ERROR under the missing dependency's id, not the spell's).
            4. Else `failure_code` (None meaning `CAUSE_STRUCTURE_NOT_VALID`)
               and a line naming the spell and its spell id.
            - Pure: reads the spell and the diagnostics, changes nothing, takes
              no lock of the manager's. The Spellbook's producers call it with
              the spell alone (a broken spell always has a Phase-4 error).

        Args:
            spell: The spell whose failure is named.
            diagnostics: What the conduit recorded for its resolution
                (`ConduitResolutionState.list_diagnostics()`), for a failed
                full check.
            failure_code: The code when no recorded error names one.

        Returns:
            Tuple[str, str]: The root-cause code and its text.

        Raises:
            RuntimeError: Only when a diagnostic it reads was cleaned by a
                concurrent `record_diagnostics` (never for a missing cause).
        """
        fallback_code = failure_code if failure_code is not None else IncidentManager.CAUSE_STRUCTURE_NOT_VALID
        result = spell.validation_result_phase4
        errors = result.errors if result is not None else []
        if errors:
            present = {issue.code for issue in errors}
            shown = [
                issue for issue in errors if SpellbookValidationError.SUPERSEDED_BY.get(issue.code) not in present
            ]
            first = shown[0] if shown else errors[0]
            others: List[str] = []
            for issue in shown:
                if issue.code != first.code and issue.code not in others:
                    others.append(issue.code)
            if others:
                return first.code, f"{first.message} (also: {', '.join(others)})"
            return first.code, first.message
        error_diagnostics = [
            diagnostic for diagnostic in diagnostics if diagnostic.severity is SystemDiagnosticSeverity.ERROR
        ]
        for diagnostic in error_diagnostics:
            if spell.spell_id in (diagnostic.spell_id, diagnostic.root_id):
                return diagnostic.code, diagnostic.message
        if error_diagnostics:
            return error_diagnostics[0].code, error_diagnostics[0].message
        return fallback_code, f"No recorded validation error names '{spell.spell_name}' (spell_id {spell.spell_id})."

    @staticmethod
    def fault_sources(spell_id: str, diagnostics: Sequence[SystemDiagnostic]) -> Tuple[bool, Tuple[str, ...]]:
        """
        Tell whether a failed full check of a class found a fault of the class's own, and which other classes it
        found faults in (GitHub #529, design D25 and D99).

        Purpose:
            A check of a class walks the classes it is built on, so it finds their faults too. A class refused only
            for those points at their incidents instead of being recorded as broken itself.

        Contract:
            - Only ERROR diagnostics count.
            - A fault of the class's own: a diagnostic naming it as `spell_id`; a class it can't see
              (`visibility_gap_dependency_filtered`, whatever class it names: a borrower's missing part is the
              borrower's own, D99); or a diagnostic naming no class that isn't only a restatement
              (`SpellbookValidationError.RESTATING_CODES`).
            - The other classes: each other `spell_id` a diagnostic names, in first-occurrence order.
            - Pure: reads the diagnostics and changes nothing, takes no lock of the manager's.

        Args:
            spell_id: The checked class.
            diagnostics: What the conduit recorded for the check.

        Returns:
            Tuple[bool, Tuple[str, ...]]: (whether the class has a fault of its own, the other classes named).

        Raises:
            RuntimeError: When a diagnostic was cleaned meanwhile.
        """
        own_fault = False
        others: Dict[str, None] = {}
        for diagnostic in diagnostics:
            if diagnostic.severity is not SystemDiagnosticSeverity.ERROR:
                continue
            if diagnostic.code == IncidentManager.CAUSE_VISIBILITY_GAP or diagnostic.spell_id == spell_id:
                own_fault = True
            elif diagnostic.spell_id is None:
                own_fault = own_fault or diagnostic.code not in SpellbookValidationError.RESTATING_CODES
            else:
                others[diagnostic.spell_id] = None
        return own_fault, tuple(others)

    @staticmethod
    def only_visibility_gaps(diagnostics: Sequence[SystemDiagnostic]) -> bool:
        """
        Report whether a failed check found only classes the Book can't see (GitHub #529, design D99).

        Purpose:
            A borrower refused for a part it doesn't hold has a fault of its own, and nothing is recorded on the
            lender's class for it.

        Contract:
            - True when there is an ERROR diagnostic and every ERROR diagnostic is a
              `visibility_gap_dependency_filtered`.
            - Pure: reads the diagnostics and changes nothing.

        Args:
            diagnostics: What the conduit recorded for the check.

        Returns:
            bool: Whether only missing classes were found.

        Raises:
            RuntimeError: When a diagnostic was cleaned meanwhile.
        """
        errors = [item for item in diagnostics if item.severity is SystemDiagnosticSeverity.ERROR]
        return bool(errors) and all(item.code == IncidentManager.CAUSE_VISIBILITY_GAP for item in errors)

    def _open_root_locked(
        self,
        *,
        spellbook_id: str,
        spell_index_id: str,
        spell_id: str,
        summary: str,
        root_cause_code: str,
        root_cause_details: str,
        change_id: Optional[str],
        found_by: Optional[str],
        conduit_ids: Sequence[str],
        now: float,
    ) -> Incident:
        """
        Internal

        Open, refresh or convert the `spell_broken` root of a key (`open_broken_spell_incident`'s O1-O3).

        Caller contract:
            `self._lock` must already be held; the arguments are validated.

        Returns:
            Incident: The root now on the key.
        """
        held = self._held_locked((spellbook_id, spell_index_id))
        if held is None:
            root = Incident(
                incident_id=self._allocate_id(),
                kind=self.KIND_SPELL_BROKEN,
                severity=IncidentSeverity.error,
                summary=summary,
                spellbook_id=spellbook_id,
                opened_at=now,
                spell_index_id=spell_index_id,
                root_ids=(spell_id,),
                conduit_ids=conduit_ids,
                change_id=change_id,
                found_by=found_by,
                root_cause_code=root_cause_code,
                root_cause_details=root_cause_details,
            )
            self._register_locked(root, keyed=True)
            return root
        if held.kind == self.KIND_SPELL_BROKEN:
            # A re-detection: the change that surfaced the root, or the check that found it, is filled, never replaced.
            held._refresh(
                seen_at=now, summary=summary, root_cause_code=root_cause_code, root_cause_details=root_cause_details,
                root_ids=(spell_id,), conduit_ids=conduit_ids,
                change_id=change_id if held.change_id is None else None,
                found_by=found_by if held.found_by is None else None,
            )
            return held
        if held.kind == self.KIND_IMPACTED_BY_DEPENDENCY:
            self._unlink_from_root_locked(held)
        held._convert(
            kind=self.KIND_SPELL_BROKEN, severity=IncidentSeverity.error, summary=summary,
            root_cause_code=root_cause_code, root_cause_details=root_cause_details, root_ids=(spell_id,),
            conduit_ids=conduit_ids, change_id=change_id, found_by=found_by, seen_at=now,
        )
        return held

    def _open_dependents_locked(
        self,
        root: Incident,
        *,
        summary: str,
        root_key: Tuple[str, str],
        root_cause_code: str,
        root_cause_details: str,
        change_id: Optional[str],
        found_by: Optional[str],
        conduit_ids: Sequence[str],
        dependents: Sequence[Tuple[str, str]],
        now: float,
    ) -> None:
        """
        Internal

        Open or refresh the dependents a root explains (`open_broken_spell_incident`'s O4).

        Caller contract:
            `self._lock` must already be held; the pairs are validated.

        Returns:
            None.
        """
        seen: Set[Tuple[str, str]] = {root_key}
        for dependent_book, dependent_lineage in dependents:
            key = (dependent_book, dependent_lineage)
            if key in seen:
                continue
            seen.add(key)
            held = self._held_locked(key)
            if held is None:
                dependent = Incident(
                    incident_id=self._allocate_id(),
                    kind=self.KIND_IMPACTED_BY_DEPENDENCY,
                    severity=IncidentSeverity.warning,
                    summary=summary,
                    spellbook_id=dependent_book,
                    opened_at=now,
                    spell_index_id=dependent_lineage,
                    conduit_ids=conduit_ids,
                    change_id=change_id,
                    found_by=found_by,
                    root_cause_code=root_cause_code,
                    root_cause_details=root_cause_details,
                    root_incident_id=root.id,
                )
                self._register_locked(dependent, keyed=True)
                root._add_dependent(dependent.id)
            elif held.kind == self.KIND_IMPACTED_BY_DEPENDENCY:
                # Seen again; it stays with the root that opened it.
                held._refresh(seen_at=now)
            # A key holding spell_broken or validation_required is left as it is and not linked (U21).

    def _unlink_from_root_locked(self, dependent: Incident) -> None:
        """
        Internal

        Take a dependent off its root's list before it converts into a root of its own.

        Caller contract:
            `self._lock` must already be held. The dependent's own link is
            cleared by its `_convert`.

        Returns:
            None.
        """
        root_id = dependent.root_incident_id
        if root_id is None:
            return
        root = self._incidents_by_id.get(root_id)
        if root is not None:
            root._remove_dependent(dependent.id)

    def _settled_incidents_locked(
        self, spellbook_id: Optional[str], lineage_id: str, outcome: str,
    ) -> List[Incident]:
        """
        Internal

        Choose the unresolved incidents of a lineage that one announcement resolves, in opening order.

        Caller contract:
            `self._lock` must already be held; the announcement is validated.

        Returns:
            List[Incident]: The incidents to resolve with the announced outcome.
        """
        chosen: List[Incident] = []
        for incident_id in self._unresolved_ids_by_lineage.get(lineage_id, ()):
            incident = self._incidents_by_id[incident_id]
            if outcome == RiskManager.LINEAGE_SETTLED_REMOVED:
                if spellbook_id is None or incident.spellbook_id == spellbook_id:
                    chosen.append(incident)
            elif (
                    incident.spellbook_id == spellbook_id
                    and incident.kind != self.KIND_IMPACTED_BY_DEPENDENCY
                    and not incident.repair_owed
            ):
                chosen.append(incident)
        return chosen

    def _resolve_dependents_locked(self, root: Incident, *, resolved_at: float) -> None:
        """
        Internal

        Resolve every unresolved dependent of a root that just resolved, "root_resolved".

        Caller contract:
            `self._lock` must already be held.

        Returns:
            None.
        """
        for dependent_id in root.dependent_incident_ids:
            dependent = self._incidents_by_id.get(dependent_id)
            if dependent is not None and dependent.status is not IncidentStatus.resolved:
                self._resolve_locked(dependent, resolved_by=self.RESOLVED_WITH_ROOT, resolved_at=resolved_at)

    def _resolve_locked(self, incident: Incident, *, resolved_by: str, resolved_at: float) -> None:
        """
        Internal

        Resolve one incident and take it off the unresolved indexes, onto the resolved order.

        Caller contract:
            `self._lock` must already be held; the incident is unresolved and
            on the indexes.

        Returns:
            None.
        """
        incident.resolve(resolved_at=resolved_at, resolved_by=resolved_by)
        lineage_id = self._lineage_of(incident)
        key = (incident.spellbook_id, lineage_id)
        if self._unresolved_by_key.get(key) == incident.id:
            del self._unresolved_by_key[key]
        incident_ids = self._unresolved_ids_by_lineage[lineage_id]
        incident_ids.remove(incident.id)
        if not incident_ids:
            del self._unresolved_ids_by_lineage[lineage_id]
        self._resolved_order.append(incident.id)

    def _enforce_retention_locked(self) -> None:
        """
        Internal

        Drop and clean the oldest resolved incidents while more than `RESOLVED_RETENTION` are kept.

        Caller contract:
            `self._lock` must already be held.

        Contract:
            Only resolved incidents are dropped; a link to a dropped incident
            stays an id string that `get_incident` answers with None.

        Returns:
            None.
        """
        while len(self._resolved_order) > self.RESOLVED_RETENTION:
            dropped = self._incidents_by_id.pop(self._resolved_order.popleft())
            dropped.cleanup()

    def _register_locked(self, incident: Incident, *, keyed: bool) -> None:
        """
        Internal

        Register a new incident: by id, by lineage and, for a keyed kind, by (Book, lineage).

        Caller contract:
            `self._lock` must already be held; a keyed incident's key holds
            nothing unresolved.

        Returns:
            None.
        """
        lineage_id = self._lineage_of(incident)
        self._incidents_by_id[incident.id] = incident
        if keyed:
            self._unresolved_by_key[(incident.spellbook_id, lineage_id)] = incident.id
        self._unresolved_ids_by_lineage.setdefault(lineage_id, []).append(incident.id)

    def _held_locked(self, key: Tuple[str, str]) -> Optional[Incident]:
        """
        Internal

        Return the unresolved keyed incident on (Book, lineage), or None.

        Caller contract:
            `self._lock` must already be held.
        """
        incident_id = self._unresolved_by_key.get(key)
        return None if incident_id is None else self._incidents_by_id[incident_id]

    @staticmethod
    def _lineage_of(incident: Incident) -> str:
        """
        Internal

        Return the lineage of an incident this manager recorded.

        Raises:
            RuntimeError: If the incident names no lineage - never true of an
                incident this manager built, every path supplies one.
        """
        lineage_id = incident.spell_index_id
        if lineage_id is None:
            raise RuntimeError(f"Incident {incident.id} names no lineage; the IncidentManager records none such.")
        return lineage_id

    @staticmethod
    def _dependent_line(*, spell_name: str, spell_id: str, spellbook_id: str, root_id: str) -> str:
        """
        Internal

        The one-line summary of a dependent: the root spell, its spell id, its Book and its incident.

        Returns:
            str: The line.
        """
        return (
            f"Broken only because spell '{spell_name}' (spell_id {spell_id}) in Spellbook {spellbook_id}, which it "
            f"depends on, is broken (incident {root_id}); it resolves with that incident."
        )

    @staticmethod
    def _require_text(action: str, name: str, value: object) -> None:
        """
        Internal

        Refuse an argument that is not a non-empty str.

        Args:
            action: What the caller was doing ("open a spell_broken incident for ..."), for the message.
            name: The argument's name.
            value: Its value.

        Raises:
            ValueError: If `value` is not a non-empty str.
        """
        if not isinstance(value, str) or not value:
            raise ValueError(f"Cannot {action}: {name} must be a non-empty string, got {value!r}.")

    def _check_broken_spell_arguments(
        self,
        *,
        spellbook_id: str,
        spell_index_id: str,
        spell_id: str,
        spell_name: str,
        summary: str,
        root_cause_code: str,
        change_id: Optional[str],
        found_by: Optional[str],
        dependents: Sequence[Tuple[str, str]],
    ) -> None:
        """
        Internal

        Validate `open_broken_spell_incident`'s arguments before anything changes.

        Raises:
            ValueError: For an empty required argument, an empty string as
                change id or found_by, both or neither of them given, or a
                dependent pair with an empty member.
        """
        subject = f"open a spell_broken incident for spell '{spell_name}' (spell_id {spell_id})"
        for name, value in (
            ("spellbook_id", spellbook_id), ("spell_index_id", spell_index_id), ("spell_id", spell_id),
            ("spell_name", spell_name), ("summary", summary), ("root_cause_code", root_cause_code),
        ):
            self._require_text(subject, name, value)
        if change_id is not None:
            self._require_text(subject, "change_id", change_id)
        if found_by is not None:
            self._require_text(subject, "found_by", found_by)
        if (change_id is None) == (found_by is None):
            raise ValueError(
                f"Cannot {subject}: give exactly one of change_id (the change that surfaced it) and found_by "
                f"(the check that found it); got change_id={change_id!r}, found_by={found_by!r}."
            )
        for pair in dependents:
            dependent_book, dependent_lineage = pair
            if not dependent_book or not dependent_lineage:
                raise ValueError(
                    f"Cannot {subject}: every dependent is an (owner Book id, lineage id) pair of non-empty "
                    f"strings; got {pair!r}."
                )

    @staticmethod
    def _check_settlement(spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """
        Internal

        Validate one RiskManager announcement before anything changes.

        Raises:
            ValueError: For an empty lineage, an empty-string Book, an outcome
                other than the RiskManager's two, or "validated" without a
                Book.
        """
        if not lineage_id:
            raise ValueError("A settled announcement names its lineage; lineage_id is empty.")
        if spellbook_id is not None and not spellbook_id:
            raise ValueError(f"A settled announcement for lineage {lineage_id} names its Book or None; got ''.")
        if outcome == RiskManager.LINEAGE_SETTLED_VALIDATED:
            if spellbook_id is None:
                raise ValueError(
                    f"A '{outcome}' announcement for lineage {lineage_id} names the Book it settled in; got None."
                )
        elif outcome != RiskManager.LINEAGE_SETTLED_REMOVED:
            raise ValueError(
                f"Unknown settled outcome {outcome!r} for lineage {lineage_id}; expected "
                f"{RiskManager.LINEAGE_SETTLED_VALIDATED!r} or {RiskManager.LINEAGE_SETTLED_REMOVED!r}."
            )
