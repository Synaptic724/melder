"""
Component: a RiskManager error during a late bind reaches the bind's caller (0.2.8344, GitHub #209, patch
risk_manager_lookup_and_dead_guards_2026_12_20).

Until 0.2.8344 the Book's RiskManager helpers logged a RiskManager failure at ERROR and went on, behind a lookup
(`Spellbook._get_risk_manager`) that returned None on any error. They now read the frame's RiskManager through
`_get_required_devops_manager` and let its errors through. A late bind registers its spell with the RiskManager after
the spell is published, so a failure there raises out of the bind with the spell bound - as after any failure past the
publish - and the bind window ends as an aborted window does.

The world is one dynamic frame with caching off; the failure is the RiskManager's own `register_spell` raising for one
spell, patched on the class for this test only.
"""
from typing import Iterator

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.bind.bind import Bind
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus


class Seed:
    """Bound before conjure, so the Book has something to conjure."""


class Alpha:
    """The late bind whose RiskManager registration fails."""


def _reset_world() -> None:
    """Fresh utility, Nexus and Aether singletons, rebound on Spellbook and Conduit."""
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Isolate each test behind fresh singletons."""
    _reset_world()
    yield
    _reset_world()


def test_a_late_binds_risk_manager_registration_error_reaches_its_caller_with_the_spell_bound(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Regression (0.2.8344): the frame's RiskManager fails to register a late-bound spell, and the bind raises that error.

    Contract:
        - `book.bind(Alpha)` after conjure raises the RiskManager's RuntimeError unchanged; until 0.2.8344 the Book
          logged it and the bind returned Alpha's spell id.
        - Alpha stays registered: the failure comes after its publish, and nothing a bind registered is undone.
        - The bind window ended: no record of it is left.
    """
    frame = "risk_manager_errors_surface"
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    book.bind(spell=Seed, existence=Existence.many)
    root = book.conjure(dynamic=True, name=f"{frame}-root")
    alpha_id = Bind.spell_id_inspector(Alpha)
    original_register_spell = RiskManager.register_spell

    def failing_register_spell(self: RiskManager, conduit_id: str, spell: Spell) -> None:
        """
        Fail Alpha's registration and register every other spell as the RiskManager does.

        Args:
            conduit_id: The conduit whose bucket the spell joins.
            spell: The spell to register.

        Raises:
            RuntimeError: For Alpha.
        """
        if spell.spell_id == alpha_id:
            raise RuntimeError("the RiskManager could not register Alpha")
        original_register_spell(self, conduit_id, spell)

    monkeypatch.setattr(RiskManager, "register_spell", failing_register_spell)

    with pytest.raises(RuntimeError, match="^the RiskManager could not register Alpha$"):
        book.bind(spell=Alpha, existence=Existence.many)

    assert book.find_spell_by_spell_id(alpha_id) is not None
    assert book._bind_windows == {}
    monkeypatch.undo()
    root.cleanup()
