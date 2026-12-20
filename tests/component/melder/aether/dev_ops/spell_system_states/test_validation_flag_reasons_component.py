"""Component coverage: the Book's validation flag follows the RiskManager's reasons (#372, 0.2.8335).

Real Spellbook, Conduit, SpellSystemStates and RiskManager wiring in a dynamic frame, no external IO. A notch marks
the promoted version `gated` at the spell and the root level; the two levels are separate reasons, so a spell-level
`valid` alone no longer lowers the flag (case c of the flag-paths map), and the version's direct meld, whose target
pass publishes both levels, settles the lineage and announces it `validated`. A RiskManager error during a check is
no longer swallowed by the verdict publishers or by Phase 6's recorder: `validate_resolution()` raises it.
"""

from collections.abc import Iterator
from typing import List, Optional, Tuple

import pytest

from melder import Aether, Conduit
from melder.aether.aetheric_frame.dev_ops.risk_manager.risk_manager import RiskManager
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook


class Widget:
    """The first version of the widget lineage."""

    def __init__(self) -> None:
        """Mark the widget built."""
        self.version: int = 1


class WidgetV2:
    """The second, resolvable version of the same lineage."""

    def __init__(self) -> None:
        """Mark the second version built."""
        self.version: int = 2


class _Heard:
    """Lineage-settled listener recording every announcement in order."""

    def __init__(self) -> None:
        """Start with no announcements."""
        self.calls: List[Tuple[Optional[str], str, str]] = []

    def __call__(self, spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None:
        """Record one announcement."""
        self.calls.append((spellbook_id, lineage_id, outcome))


@pytest.fixture(autouse=True)
def reset_melder() -> Iterator[None]:
    """Fresh cold Aether before and after every case."""
    Aether._reset_singleton_for_tests()
    world = Aether()
    Spellbook._aether = world
    Conduit._aether = world
    try:
        yield
    finally:
        Aether._reset_singleton_for_tests()
        world = Aether()
        Spellbook._aether = world
        Conduit._aether = world


def _dynamic_book(frame: str) -> Spellbook:
    """A Book on a fresh dynamic frame with caching off."""
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(
        system_state="dynamic",
        disposal=None,
        disposal_method_names=None,
        system_caching_enabled=False,
    )
    return book


def _notched_root(frame: str) -> Tuple[Spellbook, Conduit, str, str]:
    """
    Conjure a root over Widget, meld it, then notch the lineage to WidgetV2.

    Returns:
        Tuple[Spellbook, Conduit, str, str]: the Book, its root conduit, the lineage id and WidgetV2's spell id.
    """
    book = _dynamic_book(frame)
    widget_id = book.bind(spell=Widget, spellframe="widgets", binding_name="widget", existence="many")
    root = book.conjure(name=f"{frame}-root", dynamic=True)
    assert root.meld(spell_id=widget_id).version == 1
    assert book._spellbook_validation_required is False
    index = book.find_spell_by_spell_id(widget_id).spell_index
    v2_id = root.bind_inactive(spell=WidgetV2, spell_index=index, spellframe="widgets", binding_name="widget",
                               existence="many")
    return book, root, index.id, v2_id


def test_component_a_notched_versions_direct_meld_publishes_its_root_level_verdict_and_settles_the_lineage() -> None:
    """The notch raises the flag; the version's direct meld lowers it and announces the lineage `validated`."""
    book, root, lineage_id, v2_id = _notched_root("reasons-notch-meld")
    risk_manager: RiskManager = book._get_required_devops_manager().risk_manager
    heard = _Heard()
    risk_manager.add_lineage_settled_listener(heard)
    try:
        root.notch_spell(spell_index=book.find_spell_by_spell_id(v2_id).spell_index,
                         spell=book._inactive_spells[v2_id])
        assert book._spellbook_validation_required is True
        assert risk_manager.lineage_has_open_reason(book.id, lineage_id) is True

        assert root.meld(spellframe="widgets", binding_name="widget").version == 2

        assert book._spellbook_validation_required is False
        assert risk_manager.lineage_has_open_reason(book.id, lineage_id) is False
        assert heard.calls[-1] == (book.id, lineage_id, RiskManager.LINEAGE_SETTLED_VALIDATED)
        resolution = book._spell_system_states.get_conduit_resolution_state(root.id)
        assert resolution.get_root_validity(v2_id) is SpellValidity.valid
    finally:
        root.cleanup()


def test_component_a_gated_root_level_verdict_keeps_the_flag_up_after_a_spell_level_valid() -> None:
    """Case c: after a notch, a spell-level `valid` for the version leaves its gated root-level verdict open."""
    book, root, lineage_id, v2_id = _notched_root("reasons-case-c")
    risk_manager: RiskManager = book._get_required_devops_manager().risk_manager
    states = book._spell_system_states
    try:
        root.notch_spell(spell_index=book.find_spell_by_spell_id(v2_id).spell_index,
                         spell=book._inactive_spells[v2_id])
        assert book._spellbook_validation_required is True

        # A consumer's target pass stamps every node of its closure at the spell level only.
        states.set_conduit_spell_validity(root.id, v2_id, SpellValidity.valid)

        assert book._spellbook_validation_required is True
        assert risk_manager.lineage_has_open_reason(book.id, lineage_id) is True

        states.set_conduit_root_validity(root.id, v2_id, SpellValidity.valid)

        assert book._spellbook_validation_required is False
        assert risk_manager.lineage_has_open_reason(book.id, lineage_id) is False
    finally:
        root.cleanup()


def _causes(error: BaseException) -> List[BaseException]:
    """The error and every exception it was raised from or during, outermost first."""
    chain: List[BaseException] = []
    current: Optional[BaseException] = error
    while current is not None and current not in chain:
        chain.append(current)
        current = current.__cause__ if current.__cause__ is not None else current.__context__
    return chain


def test_component_validate_resolution_raises_a_risk_manager_error_instead_of_returning(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The publisher and Phase 6's recorder let the RiskManager's error through to `validate_resolution()`."""
    book = _dynamic_book("reasons-validate-resolution")
    widget_id = book.bind(spell=Widget, spellframe="widgets", binding_name="widget", existence="many")
    root = book.conjure(name="reasons-validate-resolution-root", dynamic=True)
    try:
        assert root.meld(spell_id=widget_id).version == 1
        book._spell_system_states.set_conduit_spell_validity(root.id, widget_id, SpellValidity.gated)
        assert book._spellbook_validation_required is True

        def failing_callback(
                manager: RiskManager,
                conduit_id: str,
                spell_id: str,
                validity: Optional[SpellValidity],
        ) -> None:
            """Fail every spell-level resolution event."""
            raise RuntimeError("risk callback failed")

        with monkeypatch.context() as patch:
            patch.setattr(RiskManager, "on_resolution_validity_change", failing_callback)
            with pytest.raises(Exception) as caught:
                root.validate_resolution()

        messages = [str(error) for error in _causes(caught.value)]
        assert any("risk callback failed" in message for message in messages)
    finally:
        root.cleanup()
