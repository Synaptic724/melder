# Melder 0.2.8331

**Unreleased**

## A root's teardown waits for the melds inside it and releases its indexes' gates

Tearing down a root conduit in a dynamic frame left a creation gate behind for every spell index its Spellbook held:
the gates stayed registered with the frame until the frame itself was torn down, so a long-lived frame whose roots
came and went kept one gate per index of every root it had torn down (GitHub issue #209, C10). The teardown also
cleaned the root's own gate at once, with melds possibly still running inside it.

A root's teardown now starts by closing every gate it owns - its own, its lesser conduits' and its Spellbook's index
gates - and gives the melds already inside up to one second to finish. A meld that arrives after that through one of
its lesser conduits, or through another Spellbook that borrows one of its indexes, raises
`RuntimeError("CreationGate is closed.")` at once; a meld through the root itself was already refused. Later in the
teardown, each index's gate is unregistered and cleaned with its index, as `cleanup_spell` already did for a single
spell.

A meld still inside after one second is logged as a warning and the teardown goes on; that meld then fails when it
leaves, as a meld racing a teardown always has. A teardown started from inside a meld of the same root waits that
second on itself before it goes on. A teardown with nothing in flight does not wait, and automatic frames, which have
no gates, are unchanged.

## Packaging and documentation

The docstring of `Conduit.cleanup` describes the teardown's close and its one-second wait, and the new internal
methods `CreationGate.close_terminally` and `CreationGateController.close_for_teardown` document theirs. The source
and test maps, their indexes and the source graph describe the change (GitHub issue #209, C10).

Agent documentation metadata and the whole-repository LLM bundles are rebuilt for 0.2.8331.
