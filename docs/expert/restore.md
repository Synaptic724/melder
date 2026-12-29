# Restore and cold boot

Prerequisite: [persistence and custody](persistence.md). Keep the record operations
separate from rebuilding a runtime:

1. `create_checkpoint` records the checkpoint in the in-process ledger.
2. `flush_checkpoint` seals it to the local cache.
3. `reload_cached_checkpoint` brings cached record data back into the ledger.
4. `load_checkpoint` attempts to rebuild the selected world through its public operations.

## Inspect the report

A restore report carries status, built counts, shortfalls, and identity translation.
Runtime identities are rebuilt; the translation information connects recorded and
new identities. The separate research-record JSON lesson preserves the identity
of the record it hydrates. Those are different contracts.

Preflight can refuse a load before anything is built, for example when a module can't
be imported any more. The error names every reason.

A load needs one checkpoint, because each one holds the whole recorded world. Only
those that an older Melder has saved, up to 0.2.8355, hold what had changed, and load
together with the ones before them. For these, reload the whole profile with
`reload_profile_from_cache(...)`, or let `CrystallizerBootstrap` do it.

## Start again after a restart

`CrystallizerBootstrap` runs these steps in their order. It loads the newest checkpoint
of a profile, from the disk or from your own store, and the program then records into
that profile:

```python
report = md.CrystallizerBootstrap().with_profile("shop").bootstrap()
```

- Name a profile when other programs save on the same computer. Without a name it's
  `default`, which all of them share. A start that meets the world of another program is
  refused when that program's classes aren't there.
- It reads one checkpoint, the newest of the profile, and after the start only that one
  is in memory. To go back to an older one, read it with `reload_cached_checkpoint(id)`,
  and then load it.
- A damaged file stops the start, and the error names it. Put a copy of it back, or
  delete it. The next start then takes the checkpoint before it.
- [Where Melder stores things](../reference/storage.md) names the folders, and how to
  move them.

## Restore named lesser structure

Run [Named scopes in Nexus and restore](../examples/expert/38-named-scopes-in-nexus-and-restore.md)
for a successful replay with assertions. It records a named job beneath an unnamed
parent, tears down the live roots and restores from the retained in-memory checkpoint.
This is different from a process restart, which also needs the flush/reload steps above.

Dynamic named scopes carry their name, parent and root relationships. Required
unnamed ancestry is saved as supporting values inside named records. Restoring
rebuilds one shared Book/root and its children in parent order with fresh IDs;
unnamed support stays outside Cloud discovery. Scope names do not restore the
mutable contents of previously created objects. A later `meld` creates fresh state.

Released names disappear from later checkpoints while earlier sealed checkpoints
retain their earlier structure. Formations rooted at a named lesser include its
required ancestry and selected subtree. The record format is **6.0.0**: Melder reads
the formats from 5.0 on, and an older Melder can't load what this version saves.

Quiesce ordinary lesser/SpellSpace creation, cleanup and lineage changes during
live restore. Transaction load authority does not drain those pool cycles.

## Load one saved piece

`save_formation` keeps one conduit with its Spellbook, or a whole frame, under a name that you choose.
`restore_formation` loads that piece again, and leaves the rest of the world alone:

- A saved conduit loads into a live frame, beside what is already there. When its name is taken there, the load
  raises before it builds anything. With `skip_existing=True`, the conduit is built without a name instead.
- A saved frame loads only where no frame of its name exists. Otherwise the load raises before it builds anything, and
  the live frame stays as it is. Load it before anything creates that frame, for example right after a restart. A
  frame stays after its last conduit has ended, so when nothing runs in it any more, clean it up with
  `Aether().find_frame("ops").cleanup()`, and then load again.

## Follow both demonstrations

Expert 24 keeps the recorder alive and retires the original root before rebuilding it. Expert 27
flushes, tears down the root, creates a new runtime, and reads the cache again.
The latter reports a refusal when you run it as a script: its class lives in the script
itself, and that can't be imported again.
A script finishing successfully therefore does not, on its own, prove a complete
world was restored. Read the reported status, built resources, and shortfalls.

`CrystallizerBootstrap` packages the restart sequence into a one-shot operation:
activate, attach configured storage, reload, verify, load, report. Its empty-history
case differs from a damaged checkpoint, which stops the start. Use the pod-boot lesson for its complete setup.
