"""
Integration: a spell's compile data freed by its Book while a borrower's compile reads it (GitHub #624).

A borrower's compile reads the requirements of the spells it borrows. The Book that owns such a spell frees them when
its own compile ends, under its own run lock, so nothing kept the two apart: the borrower read data that was freed
under it, and its meld failed with "'NoneType' object has no attribute 'parameters'". The read holds the spell's own
data lock now, which the release takes too.

Each test counts the reads of the borrowed spell's requirements that one operation makes, then runs it again once per
read, with the release forced in right after that read.
"""
import threading
from collections.abc import Iterator
from typing import Callable, Optional

import pytest

from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_1 import CompilerPhase1
from melder.aether.spellbook.spell_compiler.spell_compiler_artifact import SpellCompilerArtifact
from tests._threads_beside_changes_support import Threads, reset_aether
from tests.integration.melder.conduit.test_conduit_integration_notch_revalidation import ImplA, _lend, _Lent

REQUIREMENTS = SpellCompilerArtifact._requirements


@pytest.fixture(autouse=True)
def fresh_aether() -> Iterator[None]:
    """Give each test an Aether of its own, and leave a fresh one behind."""
    reset_aether()
    yield
    reset_aether()


def lent_with_requirements(frame: str, consumer_existence: Existence) -> _Lent:
    """
    Lend `ImplA` to a consumer, and build the requirements of the lent spell, as its Book's checks do.

    Args:
        frame: The world's frame name.
        consumer_existence: How long the consumer lives, which picks the plan its meld builds.

    Returns:
        _Lent: The lender and the borrower, not melded yet.
    """
    world = _lend(frame, ImplA, consumer_existence=consumer_existence)
    provider: Spell = world.lender.get_spell_by_spell_id(world.provider_id)
    CompilerPhase1().run(provider, provider._compiler_artifact)
    return world


class ReleaseDuringRead:
    """Watch the reads of one spell's requirements, and free them on a thread of its own right after one of them."""

    def __init__(
            self, monkeypatch: pytest.MonkeyPatch, threads: Threads, world: _Lent, read: int,
    ) -> None:
        """
        Watch the lender's spell.

        Args:
            monkeypatch: Replaces the artifact's requirements attribute with one that reports reads.
            threads: Run and end the release.
            world: The lender and the borrower.
            read: Which read the release goes into, counted from 1; 0 to only count.
        """
        self.reads: int = 0
        self.still_waiting: Optional[bool] = None
        watched = world.lender.get_spell_by_spell_id(world.provider_id)._compiler_artifact
        def requirements_read(artifact: SpellCompilerArtifact) -> object:
            """Hand out the requirements, with the release run right after the chosen read."""
            value = REQUIREMENTS.__get__(artifact)
            if artifact is watched and value is not None and threading.current_thread().name != "the release":
                self.reads += 1
                if self.reads == read:
                    release: threading.Thread = threads.start(artifact.cleanup_phase_artifacts, "the release")
                    release.join(0.5)
                    self.still_waiting = release.is_alive()
            return value

        monkeypatch.setattr(
            SpellCompilerArtifact, "_requirements",
            property(requirements_read, REQUIREMENTS.__set__, REQUIREMENTS.__delete__),
        )


def run_beside_every_read(
        monkeypatch: pytest.MonkeyPatch, name: str, consumer_existence: Existence, operation: Callable[[_Lent], None],
) -> None:
    """
    Run an operation once per read it makes of the lent spell's requirements, with a release forced into that read.

    Args:
        monkeypatch: Replaces the requirements' `parameters` property.
        name: The test's name, for the frames.
        consumer_existence: How long the consumer lives.
        operation: What to run and check.
    """
    with Threads() as threads:
        world = lent_with_requirements(f"{name}-count", consumer_existence)
        counted = ReleaseDuringRead(monkeypatch, threads, world, 0)
        operation(world)
    assert counted.reads > 0

    waited = []
    for read in range(1, counted.reads + 1):
        reset_aether()
        world = lent_with_requirements(f"{name}-{read}", consumer_existence)
        with Threads() as threads:
            release = ReleaseDuringRead(monkeypatch, threads, world, read)
            operation(world)
        waited.append(release.still_waiting)
    assert True in waited, "no read held the release off"


def meld_the_consumer(world: _Lent) -> None:
    """Meld the borrower's consumer, which compiles it, and check what it built."""
    assert world.meld_ping() == "A"


def check_the_borrower(world: _Lent) -> None:
    """Check the borrower's spells, borrowed ones included, then meld its consumer."""
    world.borrower.validate_resolution()
    assert world.meld_ping() == "A"


@pytest.mark.parametrize("consumer_existence", [Existence.many, Existence.unique], ids=["many", "unique"])
def test_a_borrowers_meld_beside_a_release_of_the_lenders_data_builds(
        monkeypatch: pytest.MonkeyPatch, consumer_existence: Existence,
) -> None:
    """The meld builds, whichever of its compile's reads of the lent spell the release comes after."""
    run_beside_every_read(monkeypatch, f"meld-{consumer_existence.name}", consumer_existence, meld_the_consumer)


def test_a_borrowers_check_beside_a_release_of_the_lenders_data_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    """The check passes, whichever of its reads of the lent spell the release comes after."""
    run_beside_every_read(monkeypatch, "check", Existence.many, check_the_borrower)
