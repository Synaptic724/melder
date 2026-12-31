"""
Component tests: a conduit's bind window ended by an untyped `end_transaction()` ends as `end_transaction("bind")`
ends it (patch incidents_and_change_records_2026_12_15, component_patch_conduit_runtime.md section C; Settled Choice 7;
story #372, melder 0.2.8335).

WHY THIS EXISTS. On 0.2.8334 an untyped end of a post-conjure bind window ended the mediator's innermost frame and
skipped the Book's window end (the probe of 2026-12-15, `probe_untyped_bind_end`): the late-bound spell was never
compiled, its late-bind mark stayed published, so every other thread's meld of it was refused as "being late-bound by
another thread", and the Book's flag stayed up. Since 0.2.8335 the conduit routes an untyped end whose innermost
session is the Book's bind session to the Book's typed bind end: the window compiles its late binds, a broken one
raises its SpellbookValidationError (and stays bound and broken), and the marks are gone.

THE WORLD. One dynamic Book, caching off, conjured with Seed. Each test opens `root.begin_transaction("bind")`,
late-binds one spell - Alpha (sound) or Selfish (depends on itself, so its structural check fails) - and ends the
window with `root.end_transaction()`. The last test reads the incident and the window reason the Book's late-bind
producer records, so it needs that part of the change.
"""
import threading
from collections.abc import Iterator
from typing import ClassVar, Dict, List

import pytest

from melder.aether.aether import Aether
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_request.transaction_request import (
    ChangeTransactionType,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.spellbook_validation_error import SpellbookValidationError


class Seed:
    """Bound before conjure."""


class Alpha:
    """A sound late bind."""


class Selfish:
    """A late bind whose structural check fails: it depends on itself."""

    def __init__(self, other: Selfish) -> None:
        """
        Args:
            other: Another Selfish - never resolvable.
        """
        self.other = other


class BindWorld:
    """
    The conjured Book of these tests and the reads they make.

    Contract:
        - `late_bind(cls)` opens the root's bind window, binds `cls` and returns its spell id, leaving the window open.
        - `bind_session_open()` says whether the Book's bind session is still on this thread.
        - `meld_elsewhere(spell_id)` melds on another thread and returns what it built or raised.
    """

    JOIN_TIMEOUT_SECONDS: ClassVar[float] = 30.0

    def __init__(self, frame_name: str) -> None:
        """
        Args:
            frame_name: The frame of this test.
        """
        book = Spellbook(aetheric_frame=frame_name, configuration=SpellbookConfiguration(frame_name).with_defaults())
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
        )
        book.bind(spell=Seed, existence=Existence.many)
        self.book = book
        self.root: Conduit = book.conjure(dynamic=True, name=f"{frame_name}-root")

    def late_bind(self, cls: type) -> str:
        """
        Returns:
            str: The spell id of `cls`, bound inside a bind window opened through the root conduit.
        """
        self.root.begin_transaction("bind")
        return self.book.bind(spell=cls, existence=Existence.many)

    def bind_session_open(self) -> bool:
        """
        Returns:
            bool: Whether the Book's bind session is still on this thread.
        """
        mediator = self.book._get_required_transaction_mediator()
        return mediator.get_session_for_identity(
            identity=self.book._transaction_identity, transaction_type=ChangeTransactionType.BIND,
        ) is not None

    def meld_elsewhere(self, spell_id: str) -> Dict[str, object]:
        """
        Meld on a fresh thread.

        Returns:
            Dict[str, object]: {"built": object} or {"error": exception}; empty if the thread did not finish.
        """
        outcome: Dict[str, object] = {}

        def _run() -> None:
            """The other thread's meld."""
            try:
                outcome["built"] = self.root.meld(spell_id=spell_id)
            except (MeldExecutionError, SpellbookValidationError) as error:
                outcome["error"] = error

        worker = threading.Thread(target=_run, name="meld-elsewhere", daemon=True)
        worker.start()
        worker.join(self.JOIN_TIMEOUT_SECONDS)
        return outcome


@pytest.fixture(autouse=True)
def reset_aether_for_untyped_bind_end() -> Iterator[None]:
    """
    Give each test a clean Aether singleton and frame registry, before and after.

    Returns:
        Iterator[None]: The generator pytest drives.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture()
def world(request: pytest.FixtureRequest) -> Iterator[BindWorld]:
    """
    Yields:
        BindWorld: The world on a frame named after the test; its root conduit is cleaned after.
    """
    built = BindWorld(request.node.name[:40])
    yield built
    built.root.cleanup()


def test_an_untyped_end_compiles_a_sound_late_bind_and_clears_its_marks(world: BindWorld) -> None:
    """
    The sound late bind is compiled at the untyped end (its Phase-4 result exists, its lineage is valid), the bind
    session is gone, no late-bind mark is left, and another thread's meld builds it - on 0.2.8334 that meld was
    refused as late-bound and the spell was never compiled.
    """
    alpha_id = world.late_bind(Alpha)

    world.root.end_transaction()

    alpha = world.book.find_spell_by_spell_id(alpha_id)
    assert alpha.validation_result_phase4 is not None
    assert alpha.system_state.validity is SpellValidity.valid
    assert world.bind_session_open() is False
    assert dict(world.book._spell_system_states.late_bind_thread_ids) == {}
    assert isinstance(world.meld_elsewhere(alpha_id).get("built"), Alpha)


def test_an_untyped_end_raises_for_a_broken_late_bind_which_stays_bound_and_broken(world: BindWorld) -> None:
    """
    A broken late bind ended untyped raises its SpellbookValidationError naming it, as the typed end does; the spell
    stays bound and broken, the session and the marks are gone, and another thread's meld meets the validation error,
    not the late-bind refusal.
    """
    selfish_id = world.late_bind(Selfish)

    with pytest.raises(SpellbookValidationError) as raised:
        world.root.end_transaction()

    assert [spell.spell_id for spell in raised.value.broken_spells] == [selfish_id]
    selfish = world.book.find_spell_by_spell_id(selfish_id)
    assert selfish is not None and selfish.is_broken is True
    assert world.bind_session_open() is False
    assert dict(world.book._spell_system_states.late_bind_thread_ids) == {}
    elsewhere = world.meld_elsewhere(selfish_id)
    assert isinstance(elsewhere.get("error"), SpellbookValidationError), elsewhere


def test_an_untyped_end_of_a_broken_late_bind_opens_its_incident_and_closes_its_window_reason(
        world: BindWorld,
) -> None:
    """
    End to end with the Book's late-bind producer (needs that part of the change): the broken late bind opens its
    `spell_broken` incident, whose change id is the window's, and the window's own reason is closed.
    """
    selfish_id = world.late_bind(Selfish)

    with pytest.raises(SpellbookValidationError):
        world.root.end_transaction()

    lineage = world.book.find_spell_by_spell_id(selfish_id).spell_index.id
    records = [record for record in world.root._list_incidents(None) if record.spell_index_id == lineage]
    kinds: List[str] = [record.kind for record in records]
    assert kinds == ["spell_broken"]
    assert records[0].change_id is not None and records[0].found_by is None
    risk_manager = world.book._aetheric_frame.dev_ops_manager.risk_manager
    assert risk_manager._conduit_states[world.root._id].open_windows == set()
