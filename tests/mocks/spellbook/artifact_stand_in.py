"""A stand-in for a spell's compiler artifact, for tests that hand the compiler fake spells."""
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any


class ArtifactStandIn:
    """
    Hands out a fake spell's requirements as `SpellCompilerArtifact.reading_requirements` hands out a real spell's.

    Contract:
        - Reads the fake spell's `requirements` at the time of the read, as `Spell.requirements` reads the artifact.
        - Holds no lock: nothing frees a fake's requirements.
    """

    def __init__(self, spell: Any) -> None:
        """
        Stand in for one fake spell's artifact.

        Args:
            spell: The fake spell, which has a `requirements` attribute.
        """
        self._spell = spell

    @contextmanager
    def reading_requirements(self) -> Iterator[Any]:
        """
        Hand out the fake spell's requirements for one read.

        Returns:
            Iterator[Any]: The span of the read, with the requirements.
        """
        yield self._spell.requirements
