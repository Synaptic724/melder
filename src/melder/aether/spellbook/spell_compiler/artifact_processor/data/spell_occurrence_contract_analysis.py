from typing import Any, Dict, List, Tuple

from melder.utilities.general_base.cleanable import Cleanable

OccurrenceKey = Tuple[str, int]


class SpellOccurrenceContractAnalysis(Cleanable):
    """
    Processor-owned occurrence contract-routing artifact.

    Purpose:
        Hold SpellContract-derived payload routing and completeness truth
        derived from analyzer-owned occurrence graph data.
    """

    __slots__ = Cleanable.__slots__ + [
        "contract_overrides_by_occurrence",
        "contract_overrides_by_spell_id",
        "contract_override_refs_by_occurrence",
        "contract_dependencies_complete",
        "contract_override_occurrence_count",
        "contract_override_spell_count",
        "contract_payload_count",
    ]

    def __init__(
            self,
            *,
            contract_overrides_by_occurrence: Dict[OccurrenceKey, Dict[str, Any]],
            contract_overrides_by_spell_id: Dict[str, List[Tuple[OccurrenceKey, Dict[str, Any]]]],
            contract_dependencies_complete: bool,
            contract_override_refs_by_occurrence: Dict[OccurrenceKey, Dict[str, Any]],
    ) -> None:
        """
        Build one occurrence-contract artifact.

        Contract:
            Stores the three inputs by reference and derives three counts:
            `contract_override_occurrence_count` (override occurrences),
            `contract_override_spell_count` (spells carrying overrides), and
            `contract_payload_count` (total override payload entries).

        Args:
            contract_overrides_by_occurrence:
                Override payloads keyed by (spell_id, occurrence) key.
            contract_overrides_by_spell_id:
                Per-spell list of (occurrence key, override payload) pairs.
            contract_dependencies_complete:
                True when every contract dependency resolved during analysis.
            contract_override_refs_by_occurrence:
                Per occurrence, the value-only reference for every payload entry
                (same keys as the payload; `__args__` maps to a tuple of refs), built
                by `CodegenSignature.build_contract_override_ref`. The phase-11 rows
                carry these instead of the payload values (2026-09-26, instead of plain
                ones since 0.2.8361).

        Returns:
            None.
        """
        super().__init__()
        self.contract_overrides_by_occurrence = contract_overrides_by_occurrence
        self.contract_overrides_by_spell_id = contract_overrides_by_spell_id
        self.contract_override_refs_by_occurrence = contract_override_refs_by_occurrence
        self.contract_dependencies_complete = contract_dependencies_complete
        self.contract_override_occurrence_count = len(contract_overrides_by_occurrence)
        self.contract_override_spell_count = len(contract_overrides_by_spell_id)
        self.contract_payload_count = sum(
            len(payload)
            for payload in contract_overrides_by_occurrence.values()
        )

    def cleanup(self) -> None:
        """
        Deterministically release owned contract-analysis data.
        """
        if self._cleaned:
            return
        self._cleaned = True
        self.contract_overrides_by_occurrence.clear()
        self.contract_overrides_by_spell_id.clear()
        self.contract_override_refs_by_occurrence.clear()
        del self.contract_overrides_by_occurrence
        del self.contract_overrides_by_spell_id
        del self.contract_override_refs_by_occurrence
        del self.contract_dependencies_complete
        del self.contract_override_occurrence_count
        del self.contract_override_spell_count
        del self.contract_payload_count
