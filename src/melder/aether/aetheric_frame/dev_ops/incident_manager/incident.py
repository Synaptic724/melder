from threading import RLock
from typing import Dict, List, Optional, Iterable, Mapping, Tuple, TYPE_CHECKING, ClassVar

# Melder imports
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_record import IncidentDetail, IncidentRecord
from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_status import IncidentStatus
from melder.utilities.general_base.cleanable import Cleanable

if TYPE_CHECKING:
    from melder.aether.aetheric_frame.dev_ops.incident_manager.incident_severity import (
        IncidentSeverity,
    )


class Incident(Cleanable):
    """
    Mutable incident record with controlled status transitions.

    `Incident` is the concrete object stored by `IncidentManager`. It carries
    the descriptive payload for one operational problem or noteworthy runtime
    condition, plus a small mutable status field so tooling and operators can
    mark the incident as acknowledged or suppressed over time, while melder
    alone resolves it (patch incidents_and_change_records_2026_12_15).

    Identity and scope:
    - `id`: stable incident identifier allocated by the manager
    - `kind`: incident kind code - `"spell_broken"`, `"impacted_by_dependency"`
      and `"validation_required"` (the IncidentManager's keyed kinds), or a
      per-event kind such as `"ownership_transfer_failed"`
    - `severity`: structured severity level
    - `spellbook_id`: the Book the incident is pinned to (the lineage's owner)
    - `spell_index_id`: optional SpellIndex id primarily associated with the
      incident (every incident the manager records has one)
    - `root_ids`: optional impacted root spell ids
    - `conduit_ids`: the conduits involved

    Content:
    - `summary`: short human/AI-readable description
    - `details`: structured diagnostic payload for tooling, stored as plain
      values (`IncidentRecord.value_details`)
    - `root_cause_code` / `root_cause_details`: what failed (None only for
      `validation_required`, which names no failure)
    - `change_id` / `found_by`: the change that surfaced it, or the check that
      found it

    Life:
    - `occurrence_count`, `opened_at`, `last_seen_at`: one detection on open,
      one more per re-detection (`_refresh`) or conversion (`_convert`)
    - `root_incident_id` / `dependent_incident_ids`: the links between a
      `spell_broken` root and the `impacted_by_dependency` incidents it opened
    - `resolved_at` / `resolved_by`: set once, when melder resolves it
    - `repair_owed`: True when something is missing that no check can bring back
      (an ownership transfer whose undo was incomplete); fixed at construction

    Contract:
    - Read-only properties expose snapshots or scalar values under the lock.
    - Status transitions are explicit methods rather than direct field writes.
    - Labels (`acknowledge`, `suppress`) move freely between open, acknowledged
      and suppressed, and refuse a resolved incident: a status is one field, so
      a label on a resolved incident would reopen what only melder resolves.
    - `resolve` is final: the first resolution stands, and a resolved incident
      is never refreshed, converted or linked again.
    - The underscore methods (`_refresh`, `_convert`, `_relink`,
      `_add_dependent`, `_remove_dependent`) and `resolve` are for the
      IncidentManager only, which calls them under its own lock; agents receive
      `IncidentRecord`s (`to_record`), never an `Incident`.
    - Cleanup releases internal references and invalidates the record for
      future use.

    Threading:
        Read-only properties expose snapshots or scalars UNDER THE LOCK, so a
        reader never observes a partially applied transition. The lock is an
        RLock and a leaf: no method calls out while holding it. The
        IncidentManager calls the manager-only methods while holding its own
        lock (manager lock, then incident lock); an agent's label takes the
        incident lock alone, so a label racing a resolution either lands first
        or raises.

    Lifecycle / Cleanup:
        Created and owned by `IncidentManager`, and cleaned by it before the
        registry clears - or earlier, when retention drops it as one of the
        oldest resolved incidents of the frame.

    Registration:
        MELDER KERNEL - guarded. Allocated by `IncidentManager`; users read
        incidents, they do not construct them.

    Subsystem Context:
        The record type behind `IncidentManager`, using `IncidentSeverity` and
        `IncidentStatus` as its vocabulary. It is the descriptive counterpart
        to the control-plane state objects (`SpellSystemState`,
        `ConduitResolutionState`), which describe CURRENT truth rather than
        historical events.

    System Context:
        This class is mutable where almost everything adjacent is not, and the
        reason is that an incident has a LIFE: it is raised, seen again,
        acknowledged or suppressed by agents, and resolved by melder, by
        different actors at different times.
        Immutability would force a new record per transition and turn one
        operational problem into a scatter of rows nobody can correlate.
        Mutation is deliberately constrained to explicit status-transition
        METHODS rather than field writes, which keeps the legal transitions in
        one place and prevents tooling from writing an incoherent status
        directly.
        The `summary` / `details` split serves the two audiences named
        throughout this subsystem: `summary` is the short human- or
        agent-readable line for a board or log, while `details` carries the
        structured payload tooling actually parses. Collapsing them would make
        one of those two consumers do string surgery.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Mutable incident record with controlled status transitions. Melder
        kernel machinery: read it to understand the runtime, do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_id",
        "_kind",
        "_severity",
        "_status",
        "_spell_index_id",
        "_root_ids",
        "_summary",
        "_details",
        "_spellbook_id",
        "_conduit_ids",
        "_change_id",
        "_found_by",
        "_root_cause_code",
        "_root_cause_details",
        "_root_incident_id",
        "_dependent_incident_ids",
        "_occurrence_count",
        "_opened_at",
        "_last_seen_at",
        "_resolved_at",
        "_resolved_by",
        "_repair_owed",
    ]

    def __init__(
        self,
        incident_id: str,
        kind: str,
        severity: IncidentSeverity,
        summary: str,
        *,
        spellbook_id: str,
        opened_at: float,
        spell_index_id: Optional[str] = None,
        root_ids: Optional[Iterable[str]] = None,
        details: Optional[Mapping[str, object]] = None,
        conduit_ids: Optional[Iterable[str]] = None,
        change_id: Optional[str] = None,
        found_by: Optional[str] = None,
        root_cause_code: Optional[str] = None,
        root_cause_details: Optional[str] = None,
        root_incident_id: Optional[str] = None,
        repair_owed: bool = False,
    ) -> None:
        """
        Create one incident record.

        Purpose:
            Capture the descriptive payload and initial lifecycle state for one
            manager-owned operational incident.

        Contract:
            - New incidents always start in `IncidentStatus.open`, with
              `occurrence_count` 1, `last_seen_at == opened_at`, no resolution
              and no dependents.
            - `root_ids`, `conduit_ids` and `details` are copied into
              incident-owned containers so later callers cannot mutate
              construction inputs out from under the record. `conduit_ids`
              keeps the first occurrence of each id, in order.
            - `details` is stored through `IncidentRecord.value_details`: an
              Enum member becomes its value and anything that is not a plain
              value is refused, here, at the producer's call.

        Args:
            incident_id: Stable incident identifier allocated by the manager.
            kind: Incident kind code (the manager's keyed kinds or a
                per-event kind).
            severity: Severity classification for the incident.
            summary: Short human/AI-readable description.
            spellbook_id: The Book the incident is pinned to (the lineage's
                owner Book); non-empty.
            opened_at: Wall-clock seconds (`time.time()`) of the first
                detection.
            spell_index_id: Optional SpellIndex id primarily associated with the
                incident. The IncidentManager always supplies one; only an
                incident built outside it can lack one, and such an incident
                has no record (`to_record`).
            root_ids: Optional impacted root spell ids.
            details: Optional structured diagnostic payload, plain values only.
            conduit_ids: Optional conduits involved.
            change_id: The change that surfaced the incident, if any.
            found_by: The check that found the incident, if any.
            root_cause_code: The failure's code; None for an incident that
                names no failure (`validation_required`).
            root_cause_details: The failure's text; None with the code.
            root_incident_id: For a dependent, the id of the root it resolves
                with.
            repair_owed: Whether something is missing that no check can bring
                back, so that a passed check must not close the incident.

        Raises:
            ValueError: If `incident_id`, `kind`, `summary` or `spellbook_id`
                is empty.
            TypeError: If `details` holds a key that is not a str or a value
                that is not a plain value (`IncidentRecord.value_details`).

        Returns:
            None.
        """
        if not incident_id:
            raise ValueError("incident_id cannot be empty")
        if not kind:
            raise ValueError("kind cannot be empty")
        if not summary:
            raise ValueError("summary cannot be empty")
        if not spellbook_id:
            raise ValueError("spellbook_id cannot be empty: every incident is pinned to the Book that owns its lineage")
        stored_details: Dict[str, IncidentDetail] = IncidentRecord.value_details(details) if details else {}

        super().__init__()

        self._lock: RLock = RLock()

        self._id: str = incident_id
        self._kind: str = kind
        self._severity: IncidentSeverity = severity
        self._status: IncidentStatus = IncidentStatus.open
        self._spell_index_id: Optional[str] = spell_index_id
        self._summary: str = summary
        self._root_ids: List[str] = list(root_ids or [])
        self._details: Dict[str, IncidentDetail] = stored_details
        self._spellbook_id: str = spellbook_id
        self._conduit_ids: List[str] = []
        self._merge_ids(self._conduit_ids, conduit_ids or ())
        self._change_id: Optional[str] = change_id
        self._found_by: Optional[str] = found_by
        self._root_cause_code: Optional[str] = root_cause_code
        self._root_cause_details: Optional[str] = root_cause_details
        self._root_incident_id: Optional[str] = root_incident_id
        self._dependent_incident_ids: List[str] = []
        self._occurrence_count: int = 1
        self._opened_at: float = opened_at
        self._last_seen_at: float = opened_at
        # Both None until melder resolves the incident; set once, by `resolve`.
        self._resolved_at: Optional[float] = None
        self._resolved_by: Optional[str] = None
        self._repair_owed: bool = repair_owed

    def cleanup(self) -> None:
        """
        Finalize the incident record and release its payload.

        Contract:
        - Idempotent and lock-guarded.
        - Clears root-id, conduit-id, dependent-id and details containers
          before dropping scalar fields.
        - After cleanup, public properties and state-transition methods fail
          through `check_cleaned()`.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return

            self._cleaned = True

            if self._root_ids is not None:
                self._root_ids.clear()
            if self._details is not None:
                self._details.clear()
            self._conduit_ids.clear()
            self._dependent_incident_ids.clear()

            del self._root_ids
            del self._details
            del self._conduit_ids
            del self._dependent_incident_ids
            del self._spell_index_id
            del self._spellbook_id
            del self._summary
            del self._kind
            del self._severity
            del self._status
            del self._change_id
            del self._found_by
            del self._root_cause_code
            del self._root_cause_details
            del self._root_incident_id
            del self._occurrence_count
            del self._opened_at
            del self._last_seen_at
            del self._resolved_at
            del self._resolved_by
            del self._repair_owed
            del self._id
        del self._lock

    @property
    def id(self) -> str:
        """
        Return the stable manager-assigned incident identifier.
        """
        
        with self._lock:
            return self._id

    @property
    def repair_owed(self) -> bool:
        """
        Return whether something is missing that no check can bring back.

        Contract:
            Fixed at construction. The IncidentManager passes over such an incident when a check passes, and closes it
            when its lineage leaves its Book (0.2.8355, GitHub #475).

        Returns:
            bool: True for an ownership transfer whose undo was incomplete, else False.
        """
        with self._lock:
            return self._repair_owed

    @property
    def kind(self) -> str:
        """
        Return the free-form incident kind code used for grouping/filtering.
        """
        
        with self._lock:
            return self._kind

    @property
    def severity(self) -> IncidentSeverity:
        """
        Return the current severity classification for the incident.
        """
        
        with self._lock:
            return self._severity

    @property
    def status(self) -> IncidentStatus:
        """
        Return the current operational lifecycle status of the incident.
        """
        
        with self._lock:
            return self._status

    @property
    def spell_index_id(self) -> Optional[str]:
        """
        Return the SpellIndex id primarily associated with the incident, if any.

        This is the incident's main SpellIndex anchor, not a derived search over
        every impacted root.
        """
        
        with self._lock:
            return self._spell_index_id

    @property
    def root_ids(self) -> List[str]:
        """
        Return a snapshot of impacted root spell ids.

        Contract:
        - Returns a new list so callers cannot mutate incident-owned state.
        """
        
        with self._lock:
            return list(self._root_ids)

    @property
    def summary(self) -> str:
        """
        Return the short human/AI-readable summary for the incident.
        """
        
        with self._lock:
            return self._summary

    @property
    def details(self) -> Dict[str, IncidentDetail]:
        """
        Return a snapshot of the structured diagnostic payload.

        Contract:
        - Returns a new dict, with new nested lists and dicts
          (`IncidentRecord.value_details` copies every level), so callers
          cannot mutate incident-owned state.
        """

        with self._lock:
            return IncidentRecord.value_details(self._details)

    @property
    def spellbook_id(self) -> str:
        """
        Return the id of the Book the incident is pinned to: the Book that owns its lineage.
        """
        with self._lock:
            return self._spellbook_id

    @property
    def conduit_ids(self) -> Tuple[str, ...]:
        """
        Return a snapshot of the conduits the incident names, in first-occurrence order.
        """
        with self._lock:
            return tuple(self._conduit_ids)

    @property
    def change_id(self) -> Optional[str]:
        """
        Return the id of the change that surfaced the incident (a transaction request id), or None.
        """
        with self._lock:
            return self._change_id

    @property
    def found_by(self) -> Optional[str]:
        """
        Return the check that found the incident (`"meld"`, `"validate_resolution"`), or None.
        """
        with self._lock:
            return self._found_by

    @property
    def root_cause_code(self) -> Optional[str]:
        """
        Return the failure's code, or None for an incident that names no failure (`validation_required`).
        """
        with self._lock:
            return self._root_cause_code

    @property
    def root_cause_details(self) -> Optional[str]:
        """
        Return the failure's text, or None with the code.
        """
        with self._lock:
            return self._root_cause_details

    @property
    def root_incident_id(self) -> Optional[str]:
        """
        Return, for a dependent, the id of the root incident it resolves with; None for any other incident.
        """
        with self._lock:
            return self._root_incident_id

    @property
    def dependent_incident_ids(self) -> Tuple[str, ...]:
        """
        Return a snapshot of the dependents a root opened, in opening order.

        Contract:
        - Resolved dependents stay listed; a dependent that converted into a
          root of its own is removed.
        """
        with self._lock:
            return tuple(self._dependent_incident_ids)

    @property
    def occurrence_count(self) -> int:
        """
        Return how many detections the incident absorbed: 1 when opened, + 1 per refresh or conversion.
        """
        with self._lock:
            return self._occurrence_count

    @property
    def opened_at(self) -> float:
        """
        Return the wall-clock seconds (`time.time()`) of the first detection.
        """
        with self._lock:
            return self._opened_at

    @property
    def last_seen_at(self) -> float:
        """
        Return the wall-clock seconds of the latest detection; never before `opened_at`.
        """
        with self._lock:
            return self._last_seen_at

    @property
    def resolved_at(self) -> Optional[float]:
        """
        Return the wall-clock seconds when melder resolved the incident, or None while unresolved.
        """
        with self._lock:
            return self._resolved_at

    @property
    def resolved_by(self) -> Optional[str]:
        """
        Return why the incident resolved (`"validated"`, `"removed"`, `"root_resolved"`), or None while unresolved.
        """
        with self._lock:
            return self._resolved_by

    def acknowledge(self) -> None:
        """
        Mark the incident as acknowledged.

        Contract:
        - Transitions the record to `IncidentStatus.acknowledged`; idempotent,
          and free to follow `open` or `suppressed`.
        - Records triage/visibility only; it does not imply the underlying
          condition has been resolved or suppressed. It changes no reason,
          verdict or flag, and no IncidentManager index: the incident stays
          unresolved and keeps its key.

        Returns:
            None.

        Raises:
            RuntimeError: If the incident is resolved (a label would reopen
                what only melder resolves), or has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._refuse_if_resolved_locked("acknowledge")
            self._status = IncidentStatus.acknowledged

    def resolve(self, *, resolved_at: float, resolved_by: str) -> None:
        """
        Mark the incident as resolved, recording when and why. For the IncidentManager only.

        Contract:
        - Transitions the record to `IncidentStatus.resolved` and records
          `resolved_at` and `resolved_by`.
        - Final: on an incident already resolved it changes nothing - the
          first resolution stands - and afterwards labels raise and the
          manager-only methods refuse it.
        - Only melder resolves incidents: the IncidentManager calls this when
          the RiskManager announces the lineage settled in the incident's Book
          or gone from it, and for a dependent when its root resolves.

        Args:
            resolved_at: Wall-clock seconds of the resolution.
            resolved_by: Why it resolved: `"validated"`, `"removed"` or
                `"root_resolved"`.

        Returns:
            None.

        Raises:
            ValueError: If `resolved_by` is empty.
            RuntimeError: If the incident has been cleaned.
        """
        if not resolved_by:
            raise ValueError("resolved_by cannot be empty: a resolution names why it happened")
        self.check_cleaned()
        with self._lock:
            if self._status is IncidentStatus.resolved:
                return
            self._status = IncidentStatus.resolved
            self._resolved_at = resolved_at
            self._resolved_by = resolved_by

    def suppress(self) -> None:
        """
        Mark the incident as suppressed.

        Contract:
        - Transitions the record to `IncidentStatus.suppressed`; idempotent,
          and free to follow `open` or `acknowledged`.
        - Uses the "accepted / intentionally muted" lifecycle state rather than
          claiming the underlying condition disappeared. It changes no reason,
          verdict or flag, and no IncidentManager index.

        Returns:
            None.

        Raises:
            RuntimeError: If the incident is resolved, or has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._refuse_if_resolved_locked("suppress")
            self._status = IncidentStatus.suppressed

    def _refresh(
        self,
        *,
        seen_at: float,
        summary: Optional[str] = None,
        root_cause_code: Optional[str] = None,
        root_cause_details: Optional[str] = None,
        root_ids: Optional[Iterable[str]] = None,
        conduit_ids: Iterable[str] = (),
        change_id: Optional[str] = None,
        found_by: Optional[str] = None,
    ) -> None:
        """
        Internal

        Record a re-detection of the same problem on the same key. For the IncidentManager only.

        Contract:
        - `occurrence_count` + 1; `last_seen_at` becomes `seen_at` unless it
          is already later (it never moves backwards).
        - Each given value replaces the held one; None keeps it. The root
          cause is replaced only when `root_cause_code` is given, together with
          `root_cause_details`. The manager decides the change-id rule: it
          passes a change id only when the latest one should win
          (`validation_required`) or the held one is empty (`spell_broken`).
        - `conduit_ids` are added in first-occurrence order, duplicates
          skipped.
        - The kind, the label and the links are kept.

        Args:
            seen_at: Wall-clock seconds of the re-detection.
            summary: A new summary, or None.
            root_cause_code: A new root-cause code, or None.
            root_cause_details: The new root cause's text (with the code).
            root_ids: New root spell ids replacing the held ones, or None.
            conduit_ids: Conduits to add.
            change_id: A change id replacing the held one, or None.
            found_by: A check replacing the held one, or None.

        Returns:
            None.

        Raises:
            RuntimeError: If the incident is resolved or has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._refuse_if_resolved_locked("refresh")
            self._occurrence_count += 1
            self._last_seen_at = max(self._last_seen_at, seen_at)
            if summary is not None:
                self._summary = summary
            if root_cause_code is not None:
                self._root_cause_code = root_cause_code
                self._root_cause_details = root_cause_details
            if root_ids is not None:
                self._root_ids = list(root_ids)
            self._merge_ids(self._conduit_ids, conduit_ids)
            if change_id is not None:
                self._change_id = change_id
            if found_by is not None:
                self._found_by = found_by

    def _convert(
        self,
        *,
        kind: str,
        severity: IncidentSeverity,
        summary: str,
        root_cause_code: Optional[str],
        root_cause_details: Optional[str],
        root_ids: Iterable[str],
        conduit_ids: Iterable[str],
        change_id: Optional[str],
        found_by: Optional[str],
        seen_at: float,
        root_incident_id: Optional[str] = None,
    ) -> None:
        """
        Internal

        Turn the incident into another kind in place, keeping its id. For the IncidentManager only.

        Purpose:
            A failed full check turns a `validation_required` or
            `impacted_by_dependency` incident into the `spell_broken` root of
            its key (Invariant 4): the same incident, so its id, its change id
            and its label follow it. A check that fails only for a class it is
            built on turns a `validation_required` or `spell_broken` incident
            into an `impacted_by_dependency` one under that class's root (#529).

        Contract:
        - kind, severity, summary, root cause and root ids take the given
          values; conduit ids are added; a given change id or check replaces
          the held one and None keeps it.
        - The root link takes `root_incident_id`: None for a root of its own,
          which a converted dependent becomes. Both sides of a link to another
          incident are the manager's step (`_add_dependent`,
          `_remove_dependent` on the roots).
        - `occurrence_count` + 1; `last_seen_at` as in `_refresh`.

        Args:
            kind: The new kind.
            severity: The new severity.
            summary: The new summary.
            root_cause_code: The failure's code.
            root_cause_details: The failure's text.
            root_ids: The spell ids the incident now names.
            conduit_ids: Conduits to add.
            change_id: The change that surfaced the failure, or None to keep the held one.
            found_by: The check that found it, or None to keep the held one.
            seen_at: Wall-clock seconds of the detection.
            root_incident_id: The root this incident now points to, or None.

        Returns:
            None.

        Raises:
            RuntimeError: If the incident is resolved or has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._refuse_if_resolved_locked("convert")
            self._kind = kind
            self._severity = severity
            self._summary = summary
            self._root_cause_code = root_cause_code
            self._root_cause_details = root_cause_details
            self._root_ids = list(root_ids)
            self._merge_ids(self._conduit_ids, conduit_ids)
            if change_id is not None:
                self._change_id = change_id
            if found_by is not None:
                self._found_by = found_by
            self._root_incident_id = root_incident_id
            self._occurrence_count += 1
            self._last_seen_at = max(self._last_seen_at, seen_at)

    def _relink(
        self,
        *,
        root_incident_id: str,
        summary: str,
        root_cause_code: Optional[str],
        root_cause_details: Optional[str],
    ) -> None:
        """
        Internal

        Move a dependent under another root, when its root turned out to fail for that one itself. For the
        IncidentManager only.

        Contract:
        - The link, the summary and the root cause take the new root's; the kind, the label and the counts are kept.
        - Both roots' lists are the manager's step.

        Args:
            root_incident_id: The new root's id.
            summary: The line naming the new root.
            root_cause_code: The new root's failure code.
            root_cause_details: The new root's failure text.

        Returns:
            None.

        Raises:
            RuntimeError: If the incident is resolved or has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._refuse_if_resolved_locked("move")
            self._root_incident_id = root_incident_id
            self._summary = summary
            self._root_cause_code = root_cause_code
            self._root_cause_details = root_cause_details

    def _add_dependent(self, incident_id: str) -> None:
        """
        Internal

        List one dependent incident on this root. For the IncidentManager only.

        Contract:
        - Appends in opening order; an id already listed is not added twice.

        Args:
            incident_id: The dependent's id.

        Returns:
            None.

        Raises:
            RuntimeError: If the incident is resolved (resolved incidents are
                never linked) or has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self._refuse_if_resolved_locked("link a dependent to")
            if incident_id not in self._dependent_incident_ids:
                self._dependent_incident_ids.append(incident_id)

    def _remove_dependent(self, incident_id: str) -> None:
        """
        Internal

        Drop one dependent from this root's list, when that dependent converted into a root of its own.
        For the IncidentManager only.

        Contract:
        - An id not listed is ignored.

        Args:
            incident_id: The former dependent's id.

        Returns:
            None.

        Raises:
            RuntimeError: If the incident has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            if incident_id in self._dependent_incident_ids:
                self._dependent_incident_ids.remove(incident_id)

    def to_record(self) -> IncidentRecord:
        """
        Return a detached, read-only record of the incident.

        Purpose:
            The only form in which an incident leaves melder: agents receive
            records (`IncidentManager.list_records`, a Nexus room's
            `devops_list_incidents`), never the live `Incident`.

        Contract:
        - Built under the incident lock, so it never shows a partially applied
          transition.
        - Every field is copied; severity and status become the enums' plain
          values; details are copied again through
          `IncidentRecord.value_details`.
        - A later refresh, conversion, label or resolution does not reach it.

        Returns:
            IncidentRecord: The record.

        Raises:
            RuntimeError: If the incident names no lineage (only one built
                outside the IncidentManager can), or has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            if self._spell_index_id is None:
                raise RuntimeError(
                    f"Incident {self._id} names no lineage (spell_index_id is None), so it has no record: every "
                    "incident the IncidentManager records names one."
                )
            return IncidentRecord(
                incident_id=self._id,
                kind=self._kind,
                severity=self._severity.value,
                status=self._status.value,
                summary=self._summary,
                spellbook_id=self._spellbook_id,
                spell_index_id=self._spell_index_id,
                root_ids=tuple(self._root_ids),
                conduit_ids=tuple(self._conduit_ids),
                change_id=self._change_id,
                found_by=self._found_by,
                root_cause_code=self._root_cause_code,
                root_cause_details=self._root_cause_details,
                root_incident_id=self._root_incident_id,
                dependent_incident_ids=tuple(self._dependent_incident_ids),
                occurrence_count=self._occurrence_count,
                opened_at=self._opened_at,
                last_seen_at=self._last_seen_at,
                resolved_at=self._resolved_at,
                resolved_by=self._resolved_by,
                details=IncidentRecord.value_details(self._details),
            )

    def _refuse_if_resolved_locked(self, action: str) -> None:
        """
        Internal

        Refuse an act on a resolved incident.

        Caller contract:
            `self._lock` must already be held.

        Args:
            action: The refused act, for the message.

        Raises:
            RuntimeError: If the incident is resolved.
        """
        if self._status is IncidentStatus.resolved:
            raise RuntimeError(
                f"Cannot {action} incident {self._id}: it was resolved ({self._resolved_by}). Only melder resolves "
                "an incident and a resolution is final; a new failure of its lineage opens a new incident."
            )

    @staticmethod
    def _merge_ids(held: List[str], added: Iterable[str]) -> None:
        """
        Internal

        Append the ids of `added` that `held` does not list yet, in order.

        Args:
            held: The incident-owned list to extend.
            added: The ids to add.

        Returns:
            None.
        """
        for identifier in added:
            if identifier not in held:
                held.append(identifier)
