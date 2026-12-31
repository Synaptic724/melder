"""
Unit tests: research refuses a bad parent and a bad join at the call that makes the mistake (GitHub #402, melder
0.2.8367).

Until 0.2.8366, `stage_ancestry` took any parent, and `join` closed the lane "default" for good. From then on, each new
entry failed, and each entry is somebody's bind.
"""
from typing import Iterator
from unittest.mock import MagicMock

import pytest

from melder.mutation_research.mutation_research import MutationResearch
from melder.mutation_research.research_set.research_set import ResearchSet


@pytest.fixture
def research() -> Iterator[MutationResearch]:
    """
    Make a research root on a stand-in for the Aether, and end it after the test.

    Yields:
        MutationResearch: The root. Its default set has the versions "a" and "b".
    """
    MutationResearch._reset_singleton_for_tests()
    aether = MagicMock()
    aether.cleaned = False
    aether._crystallizer.cleaned = False
    aether._crystallizer.activated = False
    root = MutationResearch(aether=aether)
    for spell_id in ("a", "b"):
        root.record_world_entry(spell_id)
    yield root
    MutationResearch._reset_singleton_for_tests()


def parents_of(research: MutationResearch, spell_id: str) -> list:
    """
    Return the parents that a version was recorded with.

    Args:
        research: The root.
        spell_id: The version.

    Returns:
        list: Their ids.
    """
    return research.research_set().default_lane.get_node(spell_id).parent_spell_ids


def test_staging_a_parent_that_nobody_has_declared_is_refused(research: MutationResearch) -> None:
    """The error names it and says how to declare it, and the next entry has no parent."""
    with pytest.raises(ValueError, match="'unknown' is not resident .* record_world_entry"):
        research.stage_ancestry(["a", "unknown"])

    assert research.staged_ancestry is None
    assert research.record_world_entry("c") is True
    assert parents_of(research, "c") == []


def test_staging_a_composition_as_a_parent_is_refused(research: MutationResearch) -> None:
    """Only a version of a spell can be a parent, and not a group of them."""
    group = research.research_set().register_group(["a", "b"])

    with pytest.raises(ValueError, match="is a composition"):
        research.stage_ancestry([group.group_id])

    assert research.staged_ancestry is None


def test_a_refused_staging_keeps_what_was_staged_before(research: MutationResearch) -> None:
    """The mistake costs nothing that was right."""
    research.stage_ancestry(["a"])

    with pytest.raises(ValueError, match="'unknown' is not resident"):
        research.stage_ancestry(["unknown"])

    assert research.staged_ancestry == ["a"]
    research.record_world_entry("c")
    assert parents_of(research, "c") == ["a"]


@pytest.mark.parametrize(("base", "donor", "missing"), [("unknown", "a", "unknown"), ("a", "unknown", "unknown")])
def test_a_candidate_with_an_undeclared_parent_is_refused_before_it_is_made(
        research: MutationResearch, base: str, donor: str, missing: str,
) -> None:
    """`stage_ancestry=True` asks for both first, so no source is read."""
    crystals = research._aether._crystallizer.get_spell_crystal

    with pytest.raises(ValueError, match=f"'{missing}' is not resident"):
        research.synthesize_candidate(base, donor, take_functions=["run"], stage_ancestry=True)

    crystals.assert_not_called()
    assert research.staged_ancestry is None


@pytest.mark.parametrize("force", [False, True])
def test_the_default_lane_never_joins_another_one(research: MutationResearch, force: bool) -> None:
    """The error says which way it goes, and entries go on into "default"."""
    records = research.research_set()
    records.create_lane("side")

    with pytest.raises(RuntimeError, match="never joins another one. Join 'side' into it instead"):
        records.join(ResearchSet.DEFAULT_LANE_NAME, into="side", force=force)

    assert research.record_world_entry("c") is True
    assert records.default_lane.get_node("c") is not None
    assert "side" in records.lane_names()


def test_another_lane_can_join_the_default_one(research: MutationResearch) -> None:
    """That's the way round that the error names. The two have nothing in common here, so it takes `force`."""
    records = research.research_set()
    records.create_lane("side")

    records.join("side", into=ResearchSet.DEFAULT_LANE_NAME, force=True)

    assert research.record_world_entry("c") is True
