"""
SpellSystemStates' public reads of its lineages and topologies (0.2.8345, GitHub #209).

`SpellSystemAdjacencyBuilder` used to take the registry's private lock and read its private state map and each
`SpellSystemState`'s private fields, and `SpellOccurrenceGraphAnalyzerStrategy` read the private topology map with no
lock. Both now read through `adjacency_rows()` and `local_topologies_by_spell_id()`, each taken under the registry
lock and returning copies the caller may change.
"""

from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest

from melder.aether.aetheric_frame.dev_ops.devops_information_registry import DevopsInformationRegistry
from melder.aether.aetheric_frame.dev_ops.spell_system_states.spell_system_states import SpellSystemStates
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import SpellLocalTopology


@pytest.fixture
def information_registry() -> Iterator[DevopsInformationRegistry]:
    """A live DevOps information registry, cleaned after the test."""
    registry = DevopsInformationRegistry("public-reads-frame")
    yield registry
    registry.cleanup()


@pytest.fixture
def states(information_registry: DevopsInformationRegistry) -> Iterator[SpellSystemStates]:
    """A SpellSystemStates registry over a mocked frame, cleaned after the test unless the test already did."""
    frame = MagicMock()
    frame.name = "public-reads-frame"
    registry = SpellSystemStates(frame, information_registry)
    yield registry
    if not registry.cleaned:
        registry.cleanup()


def _index(index_id: str, spell_id: str) -> SpellIndex:
    """A SpellIndex stand-in that selects `spell_id`."""
    return MagicMock(spec=SpellIndex, id=index_id, selected_spell_id=spell_id)


def test_adjacency_rows_list_each_lineages_spell_id_dependencies_and_topology(states: SpellSystemStates) -> None:
    """One row per registered lineage: its spell id, its direct dependencies and its topology, None where absent."""
    provider, consumer = _index("idx-provider", "spell-provider"), _index("idx-consumer", "spell-consumer")
    states.register_index(provider)
    states.register_index(consumer)
    states.update_dependencies(consumer, ["spell-provider"])
    topology = SpellLocalTopology("spell-consumer", [])
    states.register_local_topology(consumer, topology)

    rows = {spell_id: (dependencies, found) for spell_id, dependencies, found in states.adjacency_rows()}

    assert rows == {
        "spell-provider": (set(), None),
        "spell-consumer": ({"spell-provider"}, topology),
    }


def test_adjacency_rows_hand_out_copies_of_the_dependencies(states: SpellSystemStates) -> None:
    """Changing a row's dependency set leaves the lineage's own dependencies as they were."""
    provider, consumer = _index("idx-provider", "spell-provider"), _index("idx-consumer", "spell-consumer")
    states.register_index(provider)
    states.register_index(consumer)
    states.update_dependencies(consumer, ["spell-provider"])

    for spell_id, dependencies, _ in states.adjacency_rows():
        dependencies.add("spell-intruder")

    assert states.get_by_index_id("idx-consumer").direct_dependencies == {"spell-provider"}


def test_local_topologies_by_spell_id_is_a_copy_of_the_map(states: SpellSystemStates) -> None:
    """The read returns every registered topology by spell id, and clearing it leaves the registry's map whole."""
    consumer = _index("idx-consumer", "spell-consumer")
    states.register_index(consumer)
    topology = SpellLocalTopology("spell-consumer", [])
    states.register_local_topology(consumer, topology)

    snapshot = states.local_topologies_by_spell_id()
    assert snapshot == {"spell-consumer": topology}
    snapshot.clear()

    assert states.get_local_topology_by_id("spell-consumer") is topology


def test_public_reads_raise_after_cleanup(states: SpellSystemStates) -> None:
    """Both reads refuse a cleaned registry with RuntimeError."""
    states.cleanup()

    with pytest.raises(RuntimeError):
        states.adjacency_rows()
    with pytest.raises(RuntimeError):
        states.local_topologies_by_spell_id()
