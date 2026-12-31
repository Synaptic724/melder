"""
Stand-ins for the frame descriptor and the compiled access surface, for command-system tests that build a room by hand.

A room asks about one conduit or spell at a time (GitHub #594). These answer such a question the way the real objects
do, from the plain maps and lists that a test sets, so a test that changes them is answered by what it set.
"""
from typing import Any, Dict, Optional, Tuple


class FrameDescriptorDouble:
    """
    Stands in for a frame descriptor: the record maps, and the one-record lookups beside them.

    A spell record is found by what it holds, as the real indexes find it, whatever key the test filed it under. Every
    record has `cleaned`, as a published record does.
    """

    def __init__(self, *, frame_overview: Optional[Any] = None, frame_handle: Optional[Any] = None) -> None:
        """
        Start with no conduit and no spell records.

        Args:
            frame_overview: The frame overview a test wants, or None.
            frame_handle: The live frame a test wants, or None.

        Returns:
            None.
        """
        self.frame_overview: Optional[Any] = frame_overview
        self.frame_handle: Optional[Any] = frame_handle
        self.conduit_records_by_id: Dict[str, Any] = {}
        self.spell_records_by_key: Dict[Any, Any] = {}

    def find_conduit_record(self, conduit_id: str) -> Optional[Any]:
        """
        Return the record of one conduit.

        Args:
            conduit_id: The conduit id.

        Returns:
            Optional[Any]: The record, or None.
        """
        return self.conduit_records_by_id.get(conduit_id)

    def find_spell_record(self, record_key: Tuple[str, str]) -> Optional[Any]:
        """
        Return the record of one `(spellbook_id, spell_id)`.

        Args:
            record_key: The key.

        Returns:
            Optional[Any]: The record, or None.
        """
        return next(
            (
                record for record in self.spell_records_by_key.values()
                if (record.origin_spellbook_id, record.spell_id) == record_key
            ),
            None,
        )

    def spell_records_with_spell_id(self, spell_id: str) -> Tuple[Any, ...]:
        """
        Return every record of one spell id.

        Args:
            spell_id: The spell id.

        Returns:
            Tuple[Any, ...]: The records.
        """
        return tuple(record for record in self.spell_records_by_key.values() if record.spell_id == spell_id)

    def spell_records_with_index_id(self, spell_index_id: str) -> Tuple[Any, ...]:
        """
        Return every record of one spell index.

        Args:
            spell_index_id: The spell index id.

        Returns:
            Tuple[Any, ...]: The records.
        """
        return tuple(
            record for record in self.spell_records_by_key.values() if record.spell_index_id == spell_index_id
        )


def answer_one_record_checks(surface: Any) -> Any:
    """
    Give a surface stand-in the two one-record checks, answered from the enabled lists that the test sets.

    Args:
        surface: A stand-in with `enabled_conduit_ids` and `enabled_spell_index_ids`.

    Returns:
        Any: The same stand-in.
    """
    surface.allows_command_conduit = lambda conduit_id: conduit_id in surface.enabled_conduit_ids
    surface.allows_command_spell_index = lambda spell_index_id: spell_index_id in surface.enabled_spell_index_ids
    return surface
