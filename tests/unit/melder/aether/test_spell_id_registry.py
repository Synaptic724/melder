"""
Unit tests: `SpellIdRegistry`, the one owner of spell-id ownership (0.2.8327, GitHub #361, patch
spell_id_registry_2026_12_09).

The registry maps a spell_id to the Book that owns it. `claim` records an owner in one atomic call and otherwise
names the holder; `release` and `move` change only the holder's own entry; `owner_of` answers in one lookup. The
owners here are plain objects: the registry stores and compares owners by identity and calls nothing on them.
"""
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

import pytest

from melder.aether.aetheric_frame.spell_id_registry import SpellIdRegistry


class _Owner:
    """A stand-in for a Spellbook: compared by identity only."""


def test_claim_records_a_new_owner_and_names_the_holder_afterwards() -> None:
    """The first claim registers and returns None; later claims return the holder, the holder itself included."""
    registry = SpellIdRegistry()
    first, second = _Owner(), _Owner()
    assert registry.claim("id-1", first) is None
    assert registry.owner_of("id-1") is first
    assert registry.claim("id-1", second) is first
    assert registry.claim("id-1", first) is first
    assert registry.owner_of("missing") is None


def test_release_removes_only_the_holders_own_entry_and_is_idempotent() -> None:
    """Another owner's release leaves the entry; the holder's removes it; a second release does nothing."""
    registry = SpellIdRegistry()
    holder, other = _Owner(), _Owner()
    registry.claim("id-1", holder)
    registry.release("id-1", other)
    assert registry.owner_of("id-1") is holder
    registry.release("id-1", holder)
    registry.release("id-1", holder)
    assert registry.owner_of("id-1") is None
    assert registry.claim("id-1", other) is None


def test_move_hands_the_entry_from_the_holder_to_another_owner() -> None:
    """A move from the holder re-points the entry; a move from anyone else raises and changes nothing."""
    registry = SpellIdRegistry()
    source, target, stranger = _Owner(), _Owner(), _Owner()
    registry.claim("id-1", source)
    with pytest.raises(RuntimeError, match="id-1"):
        registry.move("id-1", stranger, target)
    assert registry.owner_of("id-1") is source
    registry.move("id-1", source, target)
    assert registry.owner_of("id-1") is target
    assert registry.claim("id-1", source) is target


def test_cleanup_empties_the_registry_makes_release_a_no_op_and_refuses_claims() -> None:
    """After cleanup nothing is registered, a release is quietly ignored and a claim raises the cleaned error."""
    registry = SpellIdRegistry()
    owner = _Owner()
    registry.claim("id-1", owner)
    registry.cleanup()
    registry.cleanup()
    registry.release("id-1", owner)
    assert registry.owner_of("id-1") is None
    with pytest.raises(RuntimeError):
        registry.claim("id-2", owner)


def test_sixteen_threads_claiming_one_spell_id_leave_exactly_one_owner() -> None:
    """Sixteen owners claim one id at once, 200 times: each time exactly one claim registers and all name it."""
    for round_number in range(200):
        registry = SpellIdRegistry()
        owners = [_Owner() for _ in range(16)]
        barrier = threading.Barrier(len(owners))
        spell_id = f"id-{round_number}"

        def claim(owner: _Owner) -> Optional[_Owner]:
            """
            Wait for every thread, then claim the id.

            Args:
                owner: The owner claiming.

            Returns:
                Optional[_Owner]: What `claim` returned.
            """
            barrier.wait(timeout=30)
            return registry.claim(spell_id, owner)

        with ThreadPoolExecutor(max_workers=len(owners)) as pool:
            results: List[Optional[_Owner]] = list(pool.map(claim, owners))
        winners = [owner for owner, result in zip(owners, results) if result is None]
        assert len(winners) == 1
        assert all(result is winners[0] for result in results if result is not None)
        assert registry.owner_of(spell_id) is winners[0]
