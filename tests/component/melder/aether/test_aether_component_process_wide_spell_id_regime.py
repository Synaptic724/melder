"""
Component tests for the process-wide spell_id regime.

`spell_id` is a SHA256 over the bind-time fingerprint and does NOT include the
aetheric frame, so the same target bound with the same parameters mints the SAME
id in every frame. Owner ruling 2026-08-02: one spell_id means one spell,
process-wide. `AetherConfiguration.process_wide_unique_spell_ids` defaults True;
setting it False restores per-frame scoping (the multi-tenant shape).

Under the process-wide regime every frame shares the Aether's spell-id registry,
and every Spellbook claims its spell_ids there as it binds (0.2.8327, GitHub #361),
so the second Book binding the same class is refused at its bind, in any frame and
before either conjures; under per-frame spell ids each frame owns its registry.
Until 0.2.8327 the refusal came at the second Book's conjure, through a
cross-frame sweep and a conjure preflight, and racing conjures could both pass.
These tests cover both regimes, a single-frame world, and concurrency.

The configuration is installed by assigning `aether._configuration` directly
rather than through `configure()`/`activate()`. That is deliberate: it exercises
the exact read path `_process_wide_unique_spell_ids()` uses without coupling
these tests to the configure/activate signature, which is a separate surface.
"""

import threading
from typing import Any, List, Optional

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError


class RegimeTenantCache:
    """Bound identically in several frames to force identical spell_ids."""
    pass


@pytest.fixture(autouse=True)
def reset_aether_singleton_for_regime() -> None:
    """
    Purpose:
        Give each test a clean Aether singleton and frame registry.
    Returns:
        None.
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


def _book(frame_name: str) -> Spellbook:
    """
    Purpose:
        Build a Spellbook on a named frame.
    Args:
        frame_name: Frame to bind into.
    Returns:
        Spellbook: A configured Spellbook.
    """
    spellbook = Spellbook(aetheric_frame=frame_name)
    spellbook.get_configuration().set_property(
        "phase_scheduler_workers_per_spellbook", 1
    )
    return spellbook


def _install_regime(enabled: bool) -> None:
    """
    Purpose:
        Install an AetherConfiguration carrying the requested regime.
    Contract:
        - Assigns `Aether._configuration` BEFORE any frame exists. The regime
          itself lives as a plain bool on Aether; the collapse at first frame
          birth reads this configuration and seals that bool. Installing after a
          frame exists would be ignored by design - which is the point of the
          seal, and why every caller here installs first and builds after.
    Args:
        enabled: True for process-wide uniqueness, False for per-frame.
    Returns:
        None.
    """
    configuration = AetherConfiguration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(enabled)
    Spellbook._aether._configuration = configuration


def test_component_regime_default_is_process_wide_without_configuration() -> None:
    """
    Purpose:
        Prove an UNCONFIGURED Aether defaults to process-wide uniqueness.
    Contract:
        - Frames are lazy, so a frame can be born before any configuration is
          installed; the default must still be the documented one.
        - Two frames binding the same class must therefore collide, at the
          second bind, before either Book conjures (GitHub #361).
    Returns:
        None.
    Raises:
        AssertionError: If the second bind is permitted.
    """
    aether = Spellbook._aether
    assert aether._configuration is None, (
        "precondition: nothing configured and - because frames are lazy - no "
        "frame born yet, so the collapse has not run"
    )
    assert aether._process_wide_unique_spell_ids is True, (
        "the bool must already carry the documented default from __init__, "
        "before any configuration or frame exists"
    )

    book_a = _book("regime-default-a")
    book_b = _book("regime-default-b")
    book_a.bind(spell=RegimeTenantCache, existence="unique")
    with pytest.raises(SpellIdCollisionError):
        book_b.bind(spell=RegimeTenantCache, existence="unique")


def test_component_regime_on_refuses_same_class_across_frames() -> None:
    """
    Purpose:
        Prove the ON regime enforces uniqueness ACROSS frames, not just within.
    Returns:
        None.
    Raises:
        AssertionError: If two frames may hold the same spell_id.
    """
    _install_regime(True)

    book_a = _book("regime-on-a")
    book_b = _book("regime-on-b")
    book_a.bind(spell=RegimeTenantCache, existence="unique")
    with pytest.raises(SpellIdCollisionError):
        book_b.bind(spell=RegimeTenantCache, existence="unique")
    book_a.conjure(name="regime-on-conduit-a")
    with pytest.raises(SpellIdCollisionError):
        book_b.bind(spell=RegimeTenantCache, existence="unique")


def test_component_regime_off_restores_per_frame_isolation() -> None:
    """
    Purpose:
        Prove the OFF regime restores the multi-tenant shape: identical
        fingerprints in two frames, two independent singletons.
    Contract:
        - This is the negative control for the whole feature. If it fails, the
          off-switch does not work and multi-tenancy has been removed outright
          rather than made opt-out.
    Returns:
        None.
    Raises:
        AssertionError: If either conjure is refused or the instances are shared.
    """
    _install_regime(False)

    book_a = _book("regime-off-a")
    book_b = _book("regime-off-b")
    book_a.bind(spell=RegimeTenantCache, existence="unique")
    book_b.bind(spell=RegimeTenantCache, existence="unique")

    conduit_a = book_a.conjure(name="regime-off-conduit-a")
    conduit_b = book_b.conjure(name="regime-off-conduit-b")

    cache_a: Any = conduit_a.meld(spell=RegimeTenantCache)
    cache_b: Any = conduit_b.meld(spell=RegimeTenantCache)
    assert cache_a is not cache_b, "per-frame isolation must survive the off switch"


def test_component_single_frame_is_unaffected_by_the_regime() -> None:
    """
    Purpose:
        Prove a single-frame world binds, conjures and melds as before under
        the process-wide regime.
    Contract:
        - The one frame borrows the Aether's shared spell-id registry; the
          duplicate check is one dict lookup whatever the frame count.
    Returns:
        None.
    Raises:
        AssertionError: If a single-frame world cannot conjure and meld.
    """
    _install_regime(True)

    book = _book("regime-single")
    book.bind(spell=RegimeTenantCache, existence="unique")
    conduit = book.conjure(name="regime-single-conduit")

    assert conduit.meld(spell=RegimeTenantCache) is not None
    assert len(Spellbook._aether._aetheric_frames) == 1, (
        "this test is only meaningful while exactly one frame exists"
    )


def test_component_concurrent_binds_across_frames_admit_exactly_one() -> None:
    """
    Purpose:
        Probe the regime under concurrency: several threads, each with its own Spellbook on its own frame, all
        binding the SAME class at once. Exactly one bind is admitted.

    Contract:
        - Every Book claims the spell_id in the Aether's shared registry as it binds, in one atomic step, so of the
          racing binds exactly one registers it and every other is refused with SpellIdCollisionError, before any
          Book conjures (0.2.8327, GitHub #361).
        - Until 0.2.8327 the binds all passed and the threads raced their conjures through a preflight that read
          the frame set under the Spellbook lock while the write landed later under the frame lock, so every
          conjure could pass; this test was a strict xfail pinning that race
          (STORY-2026-08-02-aether-unified-spell-id-set).
    Returns:
        None.
    Raises:
        AssertionError: If more or fewer than one bind is admitted, or a bind fails another way.
    """
    _install_regime(True)

    thread_count = 8
    books: List[Spellbook] = [_book(f"regime-race-{index}") for index in range(thread_count)]
    admitted: List[int] = []
    refused: List[int] = []
    unexpected: List[str] = []
    lock = threading.Lock()
    start = threading.Barrier(thread_count)

    def _attempt(index: int) -> None:
        """
        Bind the shared class in one book once every thread is ready, recording the outcome.

        Args:
            index: The book to bind in.
        """
        start.wait()
        try:
            books[index].bind(spell=RegimeTenantCache, existence="unique")
        except SpellIdCollisionError:
            with lock:
                refused.append(index)
            return
        except Exception as exc:
            # Broad catch is deliberate and NOT swallowing: anything that is not
            # the collision refusal is recorded and asserted on below, so an
            # unrelated failure surfaces as a named test failure rather than
            # being miscounted as a refusal.
            with lock:
                unexpected.append(f"{index}: {type(exc).__name__}: {exc}")
            return
        with lock:
            admitted.append(index)

    threads = [
        threading.Thread(target=_attempt, args=(i,), name=f"regime-race-{i}")
        for i in range(thread_count)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert not unexpected, f"bind raised something other than the collision refusal: {unexpected}"
    assert len(admitted) == 1, f"{len(admitted)} binds were admitted; exactly one may hold a spell_id process-wide"
    assert len(refused) == thread_count - 1
