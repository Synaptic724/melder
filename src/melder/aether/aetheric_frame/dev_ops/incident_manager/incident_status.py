from enum import StrEnum
from typing import Optional

class IncidentStatus(StrEnum):
    """
    Lifecycle status for an `Incident`.

    Contract:
    - Since 0.2.8335 (patch incidents_and_change_records_2026_12_15) two kinds of
      value share this enum. `resolved` is melder's own outcome, set only by the
      IncidentManager: the incident's spell has nothing left to check in its Book
      (`resolved_by` "validated"), its lineage left the Book or the frame
      ("removed"), or its root incident resolved ("root_resolved"). `open`,
      `acknowledged` and `suppressed` are labels an agent moves between on an
      unresolved incident; a label changes no reason, verdict or flag, and a
      resolved incident refuses one. Until 0.2.8335 every value described an
      operational review lifecycle, not the runtime condition.
    - String values exactly match member names; historical numeric values 1-4
      remain readable by value, including in older pickle payloads.
    - Status transitions are driven by `Incident` methods: `acknowledge()` and
      `suppress()` (the labels), and `resolve()`, which only the IncidentManager
      calls.

    States:
    - `open`: Recorded and not labelled.
    - `acknowledged`: Labelled as seen; still unresolved.
    - `resolved`: Final - melder found nothing left to check for it, or its
      lineage left (see Contract); until 0.2.8335, marked as addressed.
    - `suppressed`: Labelled as intentionally muted or accepted; still
      unresolved, so its spell's open reason still holds its Book's flag up.

    Threading:
        Immutable enum members; safe to read from any thread.

    Registration:
        MELDER KERNEL - guarded, readable by value. Incident vocabulary.

    Subsystem Context:
        The lifecycle axis of an `Incident`, paired with `IncidentSeverity`
        (the urgency axis). Transitions are driven by `Incident` methods -
        `acknowledge()`, `resolve()`, `suppress()` - never by direct writes;
        `resolve()` only by the IncidentManager (since 0.2.8335).

    System Context:
        The first contract line draws a distinction that is easy to lose.
        Until 0.2.8335 status tracked the OPERATIONAL REVIEW lifecycle, not the
        underlying runtime condition: an incident marked `resolved` meant
        somebody addressed it, without asserting that the runtime state which
        caused it had changed. Since 0.2.8335 melder opens and resolves the
        incidents of a dynamic frame itself, so `resolved` does assert that: a
        check passed, or the spell left. The labels keep the old honesty: a
        triage action records a disposition and never resolves, so it cannot
        silently imply a runtime claim nobody verified.
        `suppressed` exists as a first-class outcome for the same honesty
        reason - "intentionally muted or accepted" is a real and common
        disposition, and without it operators would resolve incidents they had
        merely decided to live with, destroying the distinction between fixed
        and tolerated.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Lifecycle status for an `Incident`. Melder kernel machinery: read it
        to understand the runtime, do not drive it directly.
    """
    open = "open"
    acknowledged = "acknowledged"
    resolved = "resolved"
    suppressed = "suppressed"

    @classmethod
    def _missing_(cls, value: object) -> Optional[IncidentStatus]:
        """
        Resolve a historical numeric status to its original member.

        Exact current strings use ordinary enum lookup. Values equal to the
        four old integer values retain by-value and old-pickle readability.
        Unknown or unhashable inputs return None for normal ValueError.
        """
        legacy_values: dict[object, IncidentStatus] = {
            1: cls.open,
            2: cls.acknowledged,
            3: cls.resolved,
            4: cls.suppressed,
        }
        try:
            return legacy_values.get(value)
        except TypeError:
            return None
