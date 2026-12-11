"""Probe user module: application classes whose spell_ids the union sweep may or may not move."""
from typing import Optional

from melder import Conduit, ProtocolCrafter, SpellMap
from melder.utilities.general_base.cleanable import Cleanable


class SubclassOfChangedProtocolCrafter(ProtocolCrafter):
    """Subclasses a Melder class whose module the sweep respelled."""


class SubclassOfChangedSpellMap(SpellMap):
    """Subclasses a DI descriptor whose module the sweep respelled."""


class SubclassOfUnchangedCleanable(Cleanable):
    """Subclasses a Melder base the sweep did not touch."""

    def cleanup(self) -> None:
        """Nothing to release."""


class HoldsMelderClassAsValue:
    """Keeps a Melder class as a class-level value."""

    kind = Conduit

    def label(self, value: Optional[int]) -> str:
        """Label a value."""
        return str(value)


class PlainApplicationClass:
    """No Melder class anywhere."""

    def label(self, value: Optional[int]) -> str:
        """Label a value."""
        return str(value)
