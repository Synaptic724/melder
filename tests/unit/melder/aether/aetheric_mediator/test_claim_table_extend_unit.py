"""
Unit tests for `ClaimTable.try_extend` (GitHub #382, 0.2.8341).

A call that joins an open session has its own plan claimed into that session's identity, never waiting: a scope the
identity already holds in a covering mode is skipped, a scope nobody else holds is granted, and another holder's
conflicting claim - or a stronger mode on a scope the identity holds weaker, an upgrade - refuses the whole extension
with nothing recorded. It is the plane's form of the frame-level mediator's `extend_embargoes`.
"""
from typing import Dict, List, Tuple

from melder.aether.aetheric_mediator.claim_mode import ClaimMode
from melder.aether.aetheric_mediator.claim_table import ClaimBlock, ClaimTable
from melder.aether.aetheric_mediator.identity import Identity
from melder.aether.aetheric_mediator.scope_keys import ScopeKey


def _who(identity_id: str) -> Identity:
    """
    Build a crystallizer-family identity.

    Args:
        identity_id: The identity's id within its kind.

    Returns:
        Identity: The claimant.
    """
    return Identity(kind="crystallizer", identity_id=identity_id)


def _modes(table: ClaimTable, scope_key: str) -> List[str]:
    """
    Return the wire modes recorded on one scope, in grant order.

    Args:
        table: The claim table.
        scope_key: The scope to read.

    Returns:
        List[str]: One mode per claim on the scope; empty when nobody holds it.
    """
    scopes: Dict[str, List[List[str]]] = table.describe()["scopes"]
    return [mode for _, mode in scopes.get(scope_key, [])]


def _scopes(blocks: Tuple[ClaimBlock, ...]) -> List[str]:
    """
    Return the blocked scope keys, cleaning each block after it is read.

    Args:
        blocks: The blocks `try_extend` returned.

    Returns:
        List[str]: The scope key of each block, in order.
    """
    keys = [block.scope_key for block in blocks]
    for block in blocks:
        block.cleanup()
    return keys


def test_try_extend_grants_a_free_scope_beside_a_covering_claim_the_holder_already_has() -> None:
    """
    Contract: with `world` held EXCLUSIVE, a plan of `world` INTENT plus `frame:a` EXCLUSIVE is covered on `world`
    (skipped, the EXCLUSIVE claim kept) and grants `frame:a`, which nobody holds.
    """
    table = ClaimTable()
    loader = _who("load")
    assert table.try_acquire(loader, {ScopeKey.world(): ClaimMode.EXCLUSIVE}) == ()

    blocks = table.try_extend(
        loader, {ScopeKey.world(): ClaimMode.INTENT, ScopeKey.frame("a"): ClaimMode.EXCLUSIVE},
    )

    assert blocks == ()
    assert _modes(table, ScopeKey.world()) == ["x"]
    assert _modes(table, ScopeKey.frame("a")) == ["x"]
    table.cleanup()


def test_try_extend_skips_a_scope_the_holder_already_holds_in_the_same_mode() -> None:
    """Contract: a scope held in the requested mode is covered: no second claim, nothing changed."""
    table = ClaimTable()
    worker = _who("worker")
    assert table.try_acquire(worker, {ScopeKey.world(): ClaimMode.INTENT}) == ()

    assert table.try_extend(worker, {ScopeKey.world(): ClaimMode.INTENT}) == ()

    assert _modes(table, ScopeKey.world()) == ["ix"]
    table.cleanup()


def test_try_extend_refuses_a_scope_another_holder_holds_and_grants_nothing() -> None:
    """
    Contract: all or nothing - when one requested scope is held incompatibly by another identity, the blocks name it
    and no requested scope is granted, the free one included.
    """
    table = ClaimTable()
    loader = _who("load")
    other = _who("other")
    assert table.try_acquire(loader, {ScopeKey.world(): ClaimMode.INTENT}) == ()
    assert table.try_acquire(other, {ScopeKey.frame("b"): ClaimMode.EXCLUSIVE}) == ()

    blocks = table.try_extend(
        loader, {ScopeKey.frame("a"): ClaimMode.EXCLUSIVE, ScopeKey.frame("b"): ClaimMode.EXCLUSIVE},
    )

    assert _scopes(blocks) == [ScopeKey.frame("b")]
    assert _modes(table, ScopeKey.frame("a")) == []
    assert _modes(table, ScopeKey.frame("b")) == ["x"]
    table.cleanup()


def test_try_extend_refuses_an_upgrade_of_the_holders_own_weaker_claim() -> None:
    """
    Contract: upgrades are not supported - EXCLUSIVE asked on a scope the holder holds as INTENT returns one block
    naming the holder's own INTENT claim, and the claim stays INTENT.
    """
    table = ClaimTable()
    loader = _who("load")
    assert table.try_acquire(loader, {ScopeKey.world(): ClaimMode.INTENT}) == ()

    blocks = table.try_extend(loader, {ScopeKey.world(): ClaimMode.EXCLUSIVE})

    assert len(blocks) == 1
    block: ClaimBlock = blocks[0]
    assert (block.held_mode, block.requested_mode) == (ClaimMode.INTENT, ClaimMode.EXCLUSIVE)
    assert _scopes(blocks) == [ScopeKey.world()]
    assert _modes(table, ScopeKey.world()) == ["ix"]
    table.cleanup()


def test_try_extend_grants_a_mode_compatible_with_another_holders_claim() -> None:
    """Contract: another identity's compatible claim does not block - INTENT beside INTENT is granted."""
    table = ClaimTable()
    loader = _who("load")
    other = _who("other")
    assert table.try_acquire(other, {ScopeKey.world(): ClaimMode.INTENT}) == ()

    assert table.try_extend(loader, {ScopeKey.world(): ClaimMode.INTENT}) == ()

    assert _modes(table, ScopeKey.world()) == ["ix", "ix"]
    table.cleanup()


def test_try_extend_of_an_empty_plan_grants_nothing_and_refuses_nothing() -> None:
    """Contract: an empty plan is a successful no-op."""
    table = ClaimTable()
    assert table.try_extend(_who("load"), {}) == ()
    assert table.describe()["scope_count"] == 0
    table.cleanup()
