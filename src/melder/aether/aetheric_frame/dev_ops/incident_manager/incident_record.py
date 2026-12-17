from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Iterable, List, Mapping, Optional, Tuple, Union


# The value shapes an incident's `details` may hold: plain values and lists, tuples and str-keyed dicts of them,
# nested to any depth. A PEP 695 alias, so the recursion needs no quoted self-reference; mypy 2.4.1 accepts it.
type IncidentDetail = Union[
    str, int, float, bool, None, List[IncidentDetail], Tuple[IncidentDetail, ...], Dict[str, IncidentDetail]
]


@dataclass(frozen=True, slots=True)
class IncidentRecord:
    """
    Detached, read-only, value-only record of one incident: what an agent receives for it.

    Purpose:
        Give agents a snapshot of an incident they can keep, compare and pass around without holding the live
        `Incident` the IncidentManager owns. Melder opens and resolves incidents; agents read them through records
        (a Nexus room's `devops_list_incidents`), so a record carries every field an agent needs to understand one
        problem: what broke, where, what surfaced it, how often it was seen, and how and when it ended.

    Contract:
        - Frozen and slotted: assigning a field raises `dataclasses.FrozenInstanceError`.
        - Value-only: every field is a str, int, float, None or a tuple of str; `details` holds only the
          `IncidentDetail` shapes, converted by `value_details`. A record holds no object and no resource.
        - Detached: `Incident.to_record()` builds it under the incident's lock and copies `details`; a later refresh,
          conversion, label or resolution of the incident never reaches a record already taken. Melder never reads a
          record back.
        - `details` is declared `field(compare=False, hash=False)`: two records compare and hash by their other
          fields, and a record hashes even though its `details` dict cannot.

    Fields:
        incident_id: The frame-local incident id (`inc-N`), stable for the incident's life.
        kind: `spell_broken` (a spell whose own check failed), `impacted_by_dependency` (broken only because a spell
            it depends on is), `validation_required` (made active and owing its full check), or one of the ownership
            transfer's per-event kinds (`ownership_transfer_failed`, `ownership_transfer_needs_revalidation`).
        severity: The `IncidentSeverity` value as a plain str (`"error"`, `"warning"`, ...). The enum is a StrEnum,
            so `record.severity == IncidentSeverity.error` also holds.
        status: The `IncidentStatus` value as a plain str: `"open"`, `"acknowledged"`, `"suppressed"` or
            `"resolved"`.
        summary: One human/agent-readable line naming the problem.
        spellbook_id: The Book the incident is pinned to - the Book that owns the lineage.
        spell_index_id: The lineage (SpellIndex id) the incident is about.
        root_ids: The spell ids the incident names (the broken version for the keyed kinds); empty for a dependent.
        conduit_ids: The conduits involved (the root conduit of a late bind, the meld's conduit, the transfer's two).
        change_id: The change that surfaced the incident (a transaction request id), or None when a check found it.
        found_by: The check that found the incident (`"meld"`, `"validate_resolution"`), or None.
        root_cause_code: The failure's code; None only for `validation_required`, which names no failure.
        root_cause_details: The failure's text; None only for `validation_required`.
        root_incident_id: For `impacted_by_dependency`, the root incident it resolves with; otherwise None.
        dependent_incident_ids: For a `spell_broken` root, the dependents it opened (resolved ones included, minus
            any that converted into roots of their own); otherwise empty.
        occurrence_count: How many detections the incident absorbed (1 when opened, + 1 per refresh or conversion).
        opened_at: Wall-clock seconds (`time.time()`) when it opened.
        last_seen_at: Wall-clock seconds of its latest detection; never before `opened_at`.
        resolved_at: Wall-clock seconds when melder resolved it, or None while unresolved.
        resolved_by: Why it resolved - `"validated"` (nothing left to check in its Book), `"removed"` (its lineage
            left the Book or the frame) or `"root_resolved"` (a dependent resolved with its root) - or None.
        details: Structured diagnostic payload for tooling (the transfer's preflight metadata, for example), as
            plain values.

    Threading:
        Immutable after construction; safe to share and read from any thread without a lock.

    Lifecycle / Cleanup:
        Holds no resource and needs no cleanup. It outlives the incident it describes: the IncidentManager may drop
        and clean a resolved incident (retention) while an agent still holds its record.

    Registration:
        MELDER KERNEL - guarded. Built by `Incident.to_record()`; agents receive records, they never construct them.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. A read-only snapshot of one incident from a room's devops_list_incidents: read
        kind, status and summary for what is wrong, root_cause_code/root_cause_details for why,
        change_id or found_by for what surfaced it, and root_incident_id to find the spell a
        dependent waits on. Melder opens and resolves incidents; fixing the spell is how one ends.
    """
    incident_id: str
    kind: str
    severity: str
    status: str
    summary: str
    spellbook_id: str
    spell_index_id: str
    root_ids: Tuple[str, ...]
    conduit_ids: Tuple[str, ...]
    change_id: Optional[str]
    found_by: Optional[str]
    root_cause_code: Optional[str]
    root_cause_details: Optional[str]
    root_incident_id: Optional[str]
    dependent_incident_ids: Tuple[str, ...]
    occurrence_count: int
    opened_at: float
    last_seen_at: float
    resolved_at: Optional[float]
    resolved_by: Optional[str]
    details: Dict[str, IncidentDetail] = field(compare=False, hash=False)

    @staticmethod
    def value_details(details: Mapping[str, object]) -> Dict[str, IncidentDetail]:
        """
        Convert a producer's details into plain values, refusing anything that is not one.

        Purpose:
            The single gate that keeps incident details value-only. `Incident` stores its details through it, so a
            bad value fails at the producer's call, and `Incident.to_record()` copies them through it again, so no
            record shares a container with the incident.

        Contract:
            - Pure and deterministic: reads `details`, never mutates it, and returns a new dict that shares no
              container with it.
            - An `Enum` member becomes its `.value`, converted in turn - checked first, because a StrEnum member is
              also a str (the transfer's `Existence` member becomes `"unique"`, a plain str).
            - A bool, int, float or str is kept as that exact base type; None is kept.
            - A list becomes a new list, a tuple a new tuple, a dict a new dict, each with its contents converted.
            - Anything else - an object, a set, bytes - and a dict key that is not a str, raise TypeError naming the
              key path (for example `details['borrowers'][0]['conduit']`).

        Args:
            details: The producer's payload, keyed by str.

        Returns:
            Dict[str, IncidentDetail]: The converted payload.

        Raises:
            TypeError: When a key is not a str or a value is not one of the `IncidentDetail` shapes.
        """
        return IncidentRecord._value_dict(details.items(), "details")

    @staticmethod
    def _value_dict(items: Iterable[Tuple[object, object]], path: str) -> Dict[str, IncidentDetail]:
        """
        Internal

        Convert one mapping level of a details payload (`value_details`'s recursion over dicts).

        Args:
            items: The mapping's (key, value) pairs; its keys must be str.
            path: The key path of the mapping, for error messages.

        Returns:
            Dict[str, IncidentDetail]: A new dict of converted values.

        Raises:
            TypeError: For a key that is not a str, or a value `_value_of` refuses.
        """
        converted: Dict[str, IncidentDetail] = {}
        for key, value in items:
            if not isinstance(key, str):
                raise TypeError(
                    f"Incident details must be keyed by str: {path} has the key {key!r} of type "
                    f"{type(key).__name__}. Use a str key."
                )
            converted[key] = IncidentRecord._value_of(value, f"{path}[{key!r}]")
        return converted

    @staticmethod
    def _value_of(value: object, path: str) -> IncidentDetail:
        """
        Internal

        Convert one value of a details payload (`value_details`'s recursion).

        Args:
            value: The value to convert.
            path: The key path of the value, for error messages.

        Returns:
            IncidentDetail: The converted value.

        Raises:
            TypeError: When the value, or a value nested in it, is not one of the `IncidentDetail` shapes.
        """
        if isinstance(value, Enum):
            return IncidentRecord._value_of(value.value, path)
        if value is None or isinstance(value, bool):
            return value
        if isinstance(value, int):
            return int(value)
        if isinstance(value, float):
            return float(value)
        if isinstance(value, str):
            return str(value)
        if isinstance(value, list):
            return [IncidentRecord._value_of(item, f"{path}[{index}]") for index, item in enumerate(value)]
        if isinstance(value, tuple):
            return tuple(IncidentRecord._value_of(item, f"{path}[{index}]") for index, item in enumerate(value))
        if isinstance(value, dict):
            return IncidentRecord._value_dict(value.items(), path)
        raise TypeError(
            f"Incident details hold values only: {path} is a {type(value).__name__}. Pass a str, int, float, bool, "
            "None, an Enum member, or a list, tuple or str-keyed dict of those."
        )
