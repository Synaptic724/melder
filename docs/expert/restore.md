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

Only a dynamic world is recorded. Your program builds an automatic one anew at every
start, so a checkpoint doesn't hold it, and a load says "complete" and builds nothing.

Preflight can refuse a load before anything is built, for example when a module can't
be imported any more. The error names every reason.

A load needs one checkpoint, because each one holds the whole recorded world. Only
those that an older Melder has saved, up to 0.2.8355, hold what had changed, and load
together with the ones before them. For these, reload the whole profile with
`reload_profile_from_cache(...)`, or let `CrystallizerBootstrap` do it.

## A saved world belongs to its Python version

Load a saved world with the Python series that saved it, such as 3.14. Any release of that series does. A load or a
graft of a save made under another series, such as 3.15, is refused before anything is built, and the error names both
versions. A spell ID includes the series, so every ID would change, and a saved research history would still name the
old ones. An upgrader for saved worlds may come later. Until then, keep the old Python, or record the world again in a
new profile.

A save from an older Melder doesn't say which Python made it. It loads as before, and the report says so.

## What a save leaves to you, and what a load runs

- A saved Nexus token has no value in the record. The record says that one was set, so set it again after a load.
- When a load builds a module from source that was kept in the save, the module runs only when something imports it.
- Kept source runs only when it matches the hash saved beside it. A text that doesn't match is left out and named in the
  load report. That catches damage, not who wrote a save: treat a saved world as you treat code.

## A load never builds over something that is there

Before a load builds anything, it looks for everything that it would bring. When something
of it is taken, the load raises a `RuntimeError`, and your running program stays as it is.
That goes for a checkpoint and for one saved piece:

| What the load brings | It is taken when |
| --- | --- |
| A frame | A frame of its name exists, also an empty one |
| A conduit, a named lesser scope or a cluster | The frame that it goes into has one of that name |
| A class or a function | It is bound already, anywhere in the program. Or another spell has its place in that frame |
| A module that an agent has written | A module of its name is loaded with other code |
| Nexus or MutationResearch | The checkpoint holds one, and yours is active |

So load before the program builds anything, as `CrystallizerBootstrap` does at a start. The
error names everything that is in the way, and how to clear it. To load a world back in the
program that has just ended it:

```python
root.permanent_cleanup()
md.Aether().find_frame("ops").cleanup()   # a frame outlives its last conduit
md.Nexus().deactivate()                    # only when it was saved with the world
md.MutationResearch().deactivate()         # the same
report = recorder.load_checkpoint(checkpoint_id)
```

- The load then replaces the settings of that Nexus, and the settings and the research sets
  of that MutationResearch.
- Where spell IDs count for each frame (`with_process_wide_unique_spell_ids(False)`), a class
  that is bound in another frame isn't in the way.
- The settings of the Aether itself stay yours, and the report says so.

A load can still fail halfway, for example when a class has changed since the save and the
saved wiring doesn't fit it any more. Then it takes back everything that it has built. Nexus
and MutationResearch are off again, with what they held before. So the program can repair the
cause and load again, or build its world anew. Only the saved settings of the Aether stay, when
the program had given it none. Its own replace them.

## A class that you have hot-swapped

A load builds a class of your program from its file, and a file holds one version of a name. You may have edited a
class, reloaded it and staged the new version with `bind_inactive`. The checkpoint then holds two versions of that class,
and the load can build one: the one that the file holds now. When the file holds neither, it builds the selected one
from what the file holds.

The load report names what it left out:

| Reason in the report | What happened |
| --- | --- |
| `version_left_out_file_holds_one` | This version wasn't built. The entry names its module and class |
| `selected_version_left_out_file_version_selected` | The selected version was left out, so the version from the file is selected |
| `loan_of_left_out_version` | A loan of the left-out version was dropped, because another Spellbook holds the version that was built |

- A loan of a left-out version otherwise goes to the version that was built.
- This also goes for two separate bindings of one class with different code: they come back as one.
- A saved piece that holds such versions is loaded the same way.
- Versions that an agent has written as modules, and versions under class names of their own, all come back.
- The kept source of a left-out version isn't used to build it beside your module.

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
- Your program can be a single file, with its classes in the file that you start. It's known
  by the name of that file. So `shop.py` gets back what it has saved, also after you've
  changed the file or moved it, and so do its worker processes (`multiprocessing`). A
  program with another file name is refused, even when its classes have the same names, and
  the error names both. That goes for your own program too, once you rename its file.
- Every class that was saved from that file has to be there. So load after the classes are
  defined. When you've deleted or renamed one, the start is refused, and the error names it.
  Name a new profile then, and the program builds its world anew.
- A package that you start with `python -m` goes by the name of its folder. Its worker
  processes don't run its `__main__.py`, so keep the classes that they need in another
  module.
- A console or a notebook has no file, so there only the names of the classes count.
- Two programs whose files have the same name, such as two `main.py`, need a profile each.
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
required ancestry and selected subtree. The record format is **6.6.0**: Melder reads
the formats from 5.0 on, and an older Melder can't load what this version saves.

Quiesce ordinary lesser/SpellSpace creation, cleanup and lineage changes during
live restore. Transaction load authority does not drain those pool cycles.

## Load one saved piece

`save_formation` keeps one conduit with its Spellbook, or a whole frame, under a name that you choose.
`restore_formation` loads that piece again, and leaves the rest of the world alone:

- A saved conduit loads into a live frame, beside what is already there. When its name is taken there, the load is
  refused. With `skip_existing=True`, the conduit is built without a name instead. That is for names only: a class
  that is bound already refuses the load all the same.
- A saved frame loads only where no frame of its name exists. With `target_frame_name`, it goes under another name.
- A saved piece never brings a Nexus or a MutationResearch, so it loads while yours are active.

## Follow both demonstrations

Expert 24 keeps the recorder alive, meets the refusal, and ends the original root and its frame before
rebuilding them. Expert 27 flushes, tears down the root, creates a new runtime, and reads the cache again.
Both run as scripts, with their classes in the one file.
A script finishing successfully does not, on its own, prove a complete
world was restored. Read the reported status, built resources, and shortfalls.

`CrystallizerBootstrap` packages the restart sequence into a one-shot operation:
activate, attach configured storage, reload, verify, load, report. Its empty-history
case differs from a damaged checkpoint, which stops the start. Use the pod-boot lesson for its complete setup.
