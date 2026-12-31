"""Unit coverage for the registry's read-only downstream reads (#372, 0.2.8335).

`dependents_of` answers the walk `mark_dependents_for_revalidation` takes - the reverse dependency edges
(`direct_dependents`) and the SpellContract consumers, in every Book, of the binding key of each index reached - and
marks nothing: the incident producers name a broken spell's dependents from it. `owner_spellbook_id` reads the owner
Book `register_index` recorded for an index. Both read under the registry lock and raise once it is cleaned.
"""

import time
from collections.abc import Iterator
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.devops_information_registry import DevopsInformationRegistry
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state import SpellState
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_state_change_reason import (
    SpellStateChangeReason,
)
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_state import SpellSystemState
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_validity import SpellValidity
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.spell_compiler.dag.socket_kind import SocketKind
from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import (
    SpellLocalTopology,
    SpellSocketDescriptor,
)

StateSnapshot = Tuple[SpellValidity, Optional[SpellStateChangeReason], bool, frozenset]


class _CallSpy:
    """
    Risk-manager double recording every call the registry makes to it.

    Purpose:
        Prove that a read publishes nothing: no structural, resolution, root-level or retirement callback runs while
        `dependents_of` or `owner_spellbook_id` answers.
    """

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.calls: List[Tuple[str, Tuple[object, ...]]] = []

    def on_structural_validity_change(self, lineage_id: str, validity: Optional[SpellValidity]) -> None:
        """Record a structural publication."""
        self.calls.append(("structural", (lineage_id, validity)))

    def on_resolution_validity_change(self, conduit_id: str, spell_id: str, validity: Optional[SpellValidity]) -> None:
        """Record a spell-level resolution publication."""
        self.calls.append(("resolution", (conduit_id, spell_id, validity)))

    def on_root_resolution_validity_change(
            self,
            conduit_id: str,
            root_id: str,
            validity: Optional[SpellValidity],
    ) -> None:
        """Record a root-level resolution publication."""
        self.calls.append(("root_resolution", (conduit_id, root_id, validity)))

    def on_resolution_verdicts_retired(self, lineage_id: str) -> None:
        """Record a verdict retirement."""
        self.calls.append(("retired", (lineage_id,)))


@pytest.fixture
def information_registry() -> Iterator[DevopsInformationRegistry]:
    """A live DevOps information registry, cleaned after the test."""
    registry = DevopsInformationRegistry("dependents-of-frame")
    yield registry
    registry.cleanup()


@pytest.fixture
def states(information_registry: DevopsInformationRegistry) -> Iterator[SpellSystemStates]:
    """A SpellSystemStates registry over a mocked frame, cleaned after the test."""
    frame = MagicMock()
    frame.name = "dependents-of-frame"
    registry = SpellSystemStates(frame, information_registry)
    yield registry
    if not registry._cleaned:
        registry.cleanup()


def _contract_topology(version_id: str, keys: Sequence[Tuple[str, str]]) -> SpellLocalTopology:
    """A local topology with one SPELL_CONTRACT socket per key, as Phase 3 records a consumer's contracts."""
    return SpellLocalTopology(
        spell_id=version_id,
        sockets=tuple(
            SpellSocketDescriptor(
                spell_id=version_id,
                param_name=f"contract_{position}",
                position=position,
                socket_kind=SocketKind.SPELL_CONTRACT,
                is_collection=False,
                is_optional=False,
                target_spell_ids=(),
                contract_key=key,
            )
            for position, key in enumerate(keys)
        ),
    )


def _lineage(
        states: SpellSystemStates,
        version_id: str,
        book_id: str,
        *,
        key: Optional[Tuple[str, str]] = None,
        depends_on: Iterable[SpellIndex] = (),
        consumes: Sequence[Tuple[str, str]] = (),
) -> SpellIndex:
    """Register one lineage as bind and Phase 3 would - owner Book, binding key, edges, contracts - and validate it."""
    index = SpellIndex(version_id)
    states.register_index(index, owner_spellbook_id=book_id, binding_key=key)
    dependencies = [dependency.selected_spell_id for dependency in depends_on]
    if dependencies:
        states.update_dependencies(index, dependencies)
    if consumes:
        states.register_local_topology(index, _contract_topology(version_id, consumes))
    state = states.get_by_index_id(index.id)
    assert state is not None
    state.clear_dirty(time.time())
    return index


def _snapshot(states: SpellSystemStates, indexes: Iterable[SpellIndex]) -> Dict[str, StateSnapshot]:
    """Every field a mark would change, per lineage: validity, change reason, transitive dirt and flags."""
    snapshot: Dict[str, StateSnapshot] = {}
    for index in indexes:
        state: Optional[SpellSystemState] = states.get_by_index_id(index.id)
        assert state is not None
        snapshot[index.id] = (state.validity, state.change_reason, state.transitively_dirty, frozenset(state.flags))
    return snapshot


KEY_D = ("idep", "dep")
KEY_P = ("iservice", "svc")


def test_dependents_of_follows_edges_and_contract_consumers_across_books(states: SpellSystemStates) -> None:
    """D's edge dependent, a consumer of D's key in another Book and that consumer's own dependent are all named."""
    d = _lineage(states, "d-v1", "lender", key=KEY_D)
    p = _lineage(states, "p-v1", "lender", key=KEY_P, depends_on=[d])
    consumer = _lineage(states, "c-v1", "borrower", key=("consumer", "c"), consumes=[KEY_D])
    user = _lineage(states, "u-v1", "borrower", key=("user", "u"), depends_on=[consumer])
    _lineage(states, "x-v1", "lender", key=("x", "x"))

    assert states.dependents_of([d.id]) == {p.id, consumer.id, user.id}


def test_dependents_of_excludes_every_seed(states: SpellSystemStates) -> None:
    """Q -> P -> D: seeding D and P names only Q, though P is downstream of D."""
    d = _lineage(states, "d-v1", "book-1", key=KEY_D)
    p = _lineage(states, "p-v1", "book-1", key=KEY_P, depends_on=[d])
    q = _lineage(states, "q-v1", "book-1", key=("q", "q"), depends_on=[p])

    assert states.dependents_of([d.id, p.id]) == {q.id}


def test_dependents_of_leaves_out_an_index_with_no_registered_state(states: SpellSystemStates) -> None:
    """A reverse edge naming no registered lineage is passed over, as the marking walk passes it over."""
    d = _lineage(states, "d-v1", "book-1", key=KEY_D)
    p = _lineage(states, "p-v1", "book-1", key=KEY_P, depends_on=[d])
    d_state = states.get_by_index_id(d.id)
    assert d_state is not None
    d_state.add_dependent("ghost-lineage")

    assert states.dependents_of([d.id]) == {p.id}


def test_dependents_of_terminates_on_a_contract_cycle_across_books(states: SpellSystemStates) -> None:
    """A consumes B's key and B consumes A's: each is named once from the other, never itself."""
    key_a, key_b = ("a", "a"), ("b", "b")
    a = _lineage(states, "a-v1", "book-1", key=key_a, consumes=[key_b])
    b = _lineage(states, "b-v1", "book-2", key=key_b, consumes=[key_a])

    assert states.dependents_of([a.id]) == {b.id}
    assert states.dependents_of([b.id]) == {a.id}


def test_dependents_of_marks_nothing_and_publishes_nothing(states: SpellSystemStates) -> None:
    """Validity, reasons and flags are unchanged - every lineage stays `valid` - and no RiskManager callback runs."""
    d = _lineage(states, "d-v1", "lender", key=KEY_D)
    p = _lineage(states, "p-v1", "lender", key=KEY_P, depends_on=[d])
    consumer = _lineage(states, "c-v1", "borrower", key=("consumer", "c"), consumes=[KEY_P])
    spy = _CallSpy()
    states.set_risk_manager(spy)
    before = _snapshot(states, [d, p, consumer])

    named = states.dependents_of([d.id])

    assert named == {p.id, consumer.id}
    assert _snapshot(states, [d, p, consumer]) == before
    for index in (d, p, consumer):
        state = states.get_by_index_id(index.id)
        assert state is not None
        assert state.validity is SpellValidity.valid
    assert spy.calls == []
    for index in (p, consumer):
        state = states.get_by_index_id(index.id)
        assert state is not None
        assert not state.has_flag(SpellState.impacted_by_dependency)
        assert not state.has_flag(SpellState.contract_unvalidated)


def test_dependents_of_names_what_the_marking_walk_marks(states: SpellSystemStates) -> None:
    """The read and the mark share one walk: the names are the marks, seeds excluded."""
    d = _lineage(states, "d-v1", "lender", key=KEY_D)
    p = _lineage(states, "p-v1", "lender", key=KEY_P, depends_on=[d])
    consumer = _lineage(states, "c-v1", "borrower", key=("consumer", "c"), consumes=[KEY_P])
    _lineage(states, "u-v1", "borrower", key=("user", "u"), depends_on=[consumer])
    both = _lineage(states, "b-v1", "other", key=("both", "b"), depends_on=[d], consumes=[KEY_D])

    named = states.dependents_of([d.id])
    marked = states.mark_dependents_for_revalidation([d.id])

    assert named == marked
    assert both.id in named and p.id in named


@pytest.mark.parametrize("seeds", [[], ["", None], set()], ids=["empty", "blank-and-none", "empty-set"])
def test_dependents_of_with_no_seed_is_empty(states: SpellSystemStates, seeds: Iterable[Optional[str]]) -> None:
    """No usable seed, no walk."""
    d = _lineage(states, "d-v1", "book-1", key=KEY_D)
    _lineage(states, "p-v1", "book-1", key=KEY_P, depends_on=[d])

    assert states.dependents_of(seeds) == set()


def test_owner_spellbook_id_answers_the_recorded_owner(states: SpellSystemStates) -> None:
    """The owner `register_index` recorded; a registration naming another owner moves it; None keeps it."""
    index = SpellIndex("owned-v1")
    states.register_index(index, owner_spellbook_id="book-1")
    assert states.owner_spellbook_id(index.id) == "book-1"

    states.register_index(index, owner_spellbook_id="book-2")
    assert states.owner_spellbook_id(index.id) == "book-2"

    states.register_index(index)
    assert states.owner_spellbook_id(index.id) == "book-2"


def test_owner_spellbook_id_is_none_after_unregister_and_for_an_unknown_or_empty_id(
        states: SpellSystemStates,
) -> None:
    """No owner is recorded for a removed, an unknown or an empty id."""
    index = SpellIndex("owned-v1")
    states.register_index(index, owner_spellbook_id="book-1")
    unowned = SpellIndex("unowned-v1")
    states.register_index(unowned)

    states.unregister_index(index)

    assert states.owner_spellbook_id(index.id) is None
    assert states.owner_spellbook_id(unowned.id) is None
    assert states.owner_spellbook_id("lineage-unknown") is None
    assert states.owner_spellbook_id("") is None


def test_both_reads_raise_after_cleanup(states: SpellSystemStates) -> None:
    """A cleaned registry refuses both reads through `check_cleaned()`."""
    index = SpellIndex("owned-v1")
    states.register_index(index, owner_spellbook_id="book-1")
    states.cleanup()

    with pytest.raises(RuntimeError, match="has already been cleaned"):
        states.dependents_of([index.id])
    with pytest.raises(RuntimeError, match="has already been cleaned"):
        states.owner_spellbook_id(index.id)
