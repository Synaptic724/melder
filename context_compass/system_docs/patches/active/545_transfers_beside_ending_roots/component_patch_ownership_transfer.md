<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Ownership Transfer beside ending roots, and a failed transfer with dependencies

- **From:** commit 13f755cbd (Melder 0.2.8368). Not built.
- **Built from:** the plan in part 2 of #545 (for #513, #514, #540, #545, #546), approved by the owner on 2026-12-29.

## Purpose and boundary
Unchanged. What borrowers get after a transfer, also with `force_unshare=False`, and a dependency whose own move fails,
stay as they are.

## Behavior (`src_components.md`: "Ownership Transfer", "Flow: Transfer Spell Ownership", "ConduitWard Contract Graph",
"SpellSystemStates Registry", "Aether Conduit Lookups"; `src_architecture.md`: "Sequence: Transfer Spell Ownership",
"Failed transfer", "Cross-object locks", "Spell-map walks")
- new (#545): a transfer passes over roots that end meanwhile. The borrowers are read from a copy of the owner's
  contracts taken in one step; `Contract._shares_unless_cleaned` answers False for an ended contract; each contract is
  unshared on its own; an ended root holds nothing; a way back toward an ending root does nothing and is no failed undo
  step; `ConduitWard._emit_contract_record` writes nothing for an ended contract, and emits without its lock;
  `mark_conduit_dirty` looks a state up and marks it under one hold of the registry's lock.
- `Aether.list_root_conduit_ids` and `list_root_conduit_names` take `tuple(list(...))`, one step; `tuple(d.keys())`
  alone isn't one.
- new (#546): who is concerned is looked up before the dependencies move (`_find_concerned_conduits`), which can fail;
  `_gate_transfer_impacts` takes that answer and only sets the marks, stays last, and clears what a meld at the new
  owner left that came before a dependency.
- to correct as it is: during a transfer the spell is disabled only until the flip, which registers it anew; from then
  on it is gated, so a meld at the new owner runs.

## State, lifecycle, ordering
No new owner or lock.

## Validation
The plan's cases, and the two untried ways a transfer can fail (#514).

## Unknowns
1. The names of the new methods can change while melder_1 builds.
