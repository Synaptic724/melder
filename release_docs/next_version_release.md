# Melder 0.2.8334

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

## A failed ownership transfer says what its rollback could not undo

When `Conduit.transfer_spell_ownership` failed part-way, it undid itself step by step, but an undo step that failed
in turn was dropped without a trace: the caller saw only the transfer's original error, the frame's
`ownership_transfer_failed` incident only that error's text, and nothing was logged (GitHub issue #209, C11). The undo
of the index's parked versions stopped at the first one it could not move back, so a parked version could stay in the
target Spellbook, where neither Spellbook could activate it, and when the target was later torn down it cleaned the
index the source still used.

The rollback still runs every undo step, but it keeps their failures. When it is incomplete - an undo step failed, or
the target Spellbook still owns one of the index's versions - the error the transfer raises, the same exception of
the same type, carries a note naming the failed steps, the versions left behind and, for a parked one, the repair:
retire it through the target conduit by the spell_id the report lists, `target.cleanup_spell(spell_id=...)`. The same
text is logged at ERROR, and the incident lists the failures in `details["rollback_failures"]` and the versions in
`details["left_in_target"]` - at critical severity when a version stayed behind, with the repair in
`details["repair"]`. A parked version that cannot be moved back no longer keeps the others in the target.

A rollback that undoes everything looks as it did, except that the incident's details always carry the two lists,
empty. Internally, the undo step that restored the index's validity from before the transfer had failed on every
failed transfer that got past the ownership flip, because it addressed the lineage state the flip had replaced; it now
leaves that state alone. The index ends gated either way, as before.

## `cleanup_spell` takes a spell_id too

`Conduit.cleanup_spell` names the version to retire by its Spell object, `spell=`, or now by its spell_id,
`spell_id=` - exactly one of the two, as `notch_spell`, `add_to_spell_index` and `remove_from_spell_index` already
take them. A spell_id is the one `bind` or `bind_inactive` returned, or one a failed transfer's incident lists; it
names the version the conduit's Spellbook owns under it, active or parked.

```python
root.cleanup_spell(spell_id=spell_id)
```

Calls with `spell=` behave as before. A spell_id string given as `spell` used to fail deep inside with a bare
`AttributeError`; it now raises `TypeError` naming `spell_id=`. A call with neither raises `ValueError` (it raised
`TypeError` for the missing argument), and so does a spell_id the conduit's Spellbook does not own, naming it. Every
refusal reads and changes nothing.

## A borrower melds the version its lender notched to

When a lender notched to a version it had staged after conjure and not yet melded, a borrower of that index - through
an index link, or a version grant of the parked version - could not meld it: every meld form raised
`RuntimeError: Cannot build CreationContext before spell_codegen_creation exists. ...`, until the lender melded the
version itself (GitHub issue #209, C9). The notch compiles such a version only through its structural phases; the rest
runs at its first meld, through the meld-time validation gate, and the borrower's meld skipped that gate: its Book was
never told that the version now active there had not been compiled for it.

Now the borrower's first meld of that version compiles it through the gate and builds it, as the lender's first meld
does; the meld after it is warm. Nothing changes for a lender, for a borrower that receives a version for the first
time, or for a version its borrower has already built.

## A notch that fails its check stands, and the call says how to go back

**Breaking change:** a notch to a version that fails its structural check is no longer refused (GitHub issue #209,
C15). `Conduit.notch_spell` checks the version it makes active as part of the notch, once it is active - now every
time, whatever the version remembers from an earlier check, since a remembered result goes out of date when a provider
is bound or removed in between. Until 0.2.8333 only a version that was never compiled was checked, and one that failed
the check was refused with nothing moved. Now nothing is undone: the version
stays active and broken - for the Spellbook that notched and for every borrower, which follow it as for any notch -
and its melds raise `SpellbookValidationError`, as do the melds of its consumers, in that Spellbook or a borrower,
until it is fixed or replaced. The notch completes, and then the call raises `SpellbookValidationError`: its first
line reads "notch_spell: '<name>' (spell_id <new id>) is now the active version of the index but failed its
structural check, so it stays active and broken; notch back to '<name>' (spell_id <old id>) to restore the version it
replaced.", and the validation report follows. To go back, notch back: that restores the version it replaced, as
any notch back does, and its consumers rebuild with it at their next meld.

```python
try:
    root.notch_spell(spell_index=index, spell_id=new_id)
except SpellbookValidationError:
    root.notch_spell(spell_index=index, spell_id=old_id)  # the version it replaced, active again
```

`notch_spell` takes a new keyword argument, `validate=True`. Pass `validate=False` to notch without checking: the
version becomes active unchecked, the call raises nothing even for a broken version, and its first meld - or
`conduit.validate_resolution()`, which checks every active version afresh - runs the check. That suits several
notches in a row validated once at the end, or activating a version you know is broken in order to fix it. A
`validate` that is not a bool raises `TypeError`.

```python
root.notch_spell(spell_index=index, spell_id=new_id, validate=False)  # switch only
root.validate_resolution()  # check what is active now
```

To upgrade, code that relied on the refusal to keep the old version active notches back itself when the call raises,
as above. A notch back to a version compiled before is now checked too, which costs one structural check. Unchanged:
a meld issued on another thread while the notch runs waits for it, as before; a notch to the index's active version
checks nothing; a notch whose borrowers cannot be moved is still undone as a whole and raises that error; and the
refusals of a version that is not parked in the index or of an address another spell holds still move nothing.

## Packaging and documentation

The docstring of `Conduit.cleanup` describes the teardown's close and its one-second wait, and the new internal
methods `CreationGate.close_terminally` and `CreationGateController.close_for_teardown` document theirs. The
docstrings of the transfer helper `TransferOfOwnership` - its `execute`, its rollback and the undo steps - say what a
failed rollback reports, and the docstring of `Conduit.cleanup_spell` says it takes the Spell object or its spell_id
and names each refusal. The docstring of `Conduit.notch_spell` says a version that fails its check stays active and
broken and how to go back, and so does the expert guide on governed change. The source and test maps, their indexes
and the source graph describe these changes (GitHub issue #209, C9, C10, C11 and C15).

Agent documentation metadata and the whole-repository LLM bundles are rebuilt for 0.2.8334.
