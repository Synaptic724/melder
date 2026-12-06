from enum import Enum, StrEnum
from typing import Optional, Union
from melder.utilities.helpers.general_helpers import EnumHelpers

class ConduitState(StrEnum):
    """
    Lifecycle classification for a conduit instance.

    Values exactly match member names. Historical numeric values 1-4 remain
    readable by direct enum construction, including in older pickle payloads.

    This enum is the compact runtime label used to distinguish whether a
    conduit is a normal/root-visible conduit, a lesser lineage child, or an
    already-cleaned conduit that should no longer participate in runtime work.

    Contract:
        - `normal` means a full conduit that can be registered into the wider
          frame/runtime surfaces.
        - `lesser` means a lineage child conduit that inherits state from a
          parent/root conduit until it is upgraded.
        - `pooled_lesser` means an idle lesser shell retained for reuse and
          not currently attached to an active parent lineage.
        - `CLEANED` means teardown has completed and the conduit should be
          treated as unusable.

    Threading:
        Enum members are immutable and safe to read from any thread. `resolve`
        is a pure static normalizer holding no state.

    Registration:
        MELDER KERNEL, readable by value. Users observe conduit state; only binding
        the enum CLASS itself is refused.

    Subsystem Context:
        The lifecycle vocabulary for `Conduit`, sitting alongside the ward
        vocabularies (`Policies`, `Permissions`) that govern contracting rather
        than lifecycle. `resolve(...)` accepts either a string or an enum member
        so external and recorded inputs normalize through one path and a bad
        value raises instead of silently defaulting.

    System Context:
        These four values are a state MACHINE, not a set of labels, and the
        transitions are one-way. `lesser` may be promoted to `normal` through
        `Conduit.upgrade_to_normal(...)` (dynamic mode only); `pooled_lesser` is
        the idle shell the `ConduitPool` retains for reuse, deliberately
        detached from any active parent lineage so a reused shell cannot inherit
        stale ancestry; and `CLEANED` is terminal - nothing transitions out of
        it, which is what makes post-cleanup use a contract violation rather
        than a recoverable state.
        The `normal` / `lesser` distinction is what the rest of the runtime
        branches on: only a normal conduit registers into frame-level surfaces
        and owns the Spellbook lifecycle, so a lesser conduit's teardown can
        never unregister state the root still depends on.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Lifecycle classification for a conduit instance. Melder kernel
        machinery: read it to understand the runtime, do not drive it directly.
    """
    normal = "normal"
    lesser = "lesser"
    pooled_lesser = "pooled_lesser"
    CLEANED = "CLEANED"

    @classmethod
    def _missing_(cls, value: object) -> Optional[ConduitState]:
        """
        Resolve a historical numeric conduit state to its original member.

        Current names use ordinary enum lookup. Values equal to the old
        integers remain readable; unknown or unhashable inputs return None
        so enum construction raises its normal ValueError. The separate
        resolve() API still accepts names or same-family members only.
        """
        legacy_values: dict[object, ConduitState] = {
            1: cls.normal,
            2: cls.lesser,
            3: cls.pooled_lesser,
            4: cls.CLEANED,
        }
        try:
            return legacy_values.get(value)
        except TypeError:
            return None

    def __str__(self) -> str:
        """
        Return the stable lowercase state name used in logs and diagnostics.
        """
        return self.name.lower()

    @staticmethod
    def resolve(value: Optional[Union[str, Enum]]) -> "ConduitState":
        """
        Normalize external conduit-state input into a `ConduitState` value.

        Args:
            value:
                Either a case-insensitive member name (`"normal"`, `"lesser"`, etc.), an
                enum member, or `None`.

        Returns:
            ConduitState:
                Resolved conduit state.

        Raises:
            ValueError:
                If the string or enum value does not map to a valid conduit
                state.
        """
        if value is None:
            raise ValueError("value cannot be None")

        resolved_state: ConduitState = EnumHelpers.convert_enum_and_check(
            value=value,
            enum=ConduitState,
        )
        return resolved_state
