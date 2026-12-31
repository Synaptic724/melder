# Melder 0.2.8430

**Unreleased**

## A saved world says which Python made it

Every checkpoint, formation record and index graft record now carries a manifest: the Python and Melder versions that
made it, the record format and the day. A load or a graft of a save made under another Python feature version, such as
a 3.14 save on 3.15, is refused before anything is built, and the error names both. Any release of the same series
loads. A save from before loads as it did, and the report says that it names no Python (GitHub issue #625).

- **What changes:** a program that moves to a new Python feature version and loads its save at start now gets that
  error. Run the old Python, or record the world again in a new profile.

## A load runs only the kept modules that your program would run

When a load builds your modules from kept source because their files are gone, it no longer runs all of them. Each
runs when something imports it, as in your program: the bound class's module and what that imports at the top during
the load, and a module imported inside a function when the function first runs (GitHub issue #539). Kept modules that
import each other, which didn't load before, load now. The load report says
`user_module_kept_ready_from_retained_source` where it said `user_module_rebuilt_synthetic_from_retained_source`.

- **What changes:** a late import's side effects no longer happen during the load, and a kept module that fails to run
  is reported by the import that needs it.

## Saved source runs only when it matches its recorded hash

A load and a graft compare saved source with the hash saved beside it, and leave out a text that doesn't match
(`kept_source_not_run_hash_mismatch`). A saved record is code: keep it as safe as your code.

## A saved world holds no Nexus token

A record says that a creation token or a Rift access token was set, and holds no token. After a load, supply it again:
`deactivate()` the Nexus, `configure()` it with the token and `activate()` it. Until then the requirement refuses
every call, and the report says `nexus_token_must_be_supplied_again`.

## A saved world that hot-swapped a class from a file loads again

A load builds a class of your program from its file, and a file holds one version of a name. A world saved after a
class was edited, reloaded and staged with `bind_inactive` therefore didn't load: the older version came back as the
newer class, was refused as a duplicate, and the whole load was torn down. Now the version that the file holds is
built, and each other one is left out and named in the load report (`version_left_out_file_holds_one`). When the
selected version is one left out, the version from the file is selected
(`selected_version_left_out_file_version_selected`), and a loan of a left-out version goes to it. A graft of such an
index does the same (GitHub issue #621).

- **What changes:** a load that failed now completes, without the versions that it can't build. Versions made as
  synthetic modules, and versions under class names of their own, load as before.
- **Not brought back:** the kept source of a left-out version isn't used to build it beside your module.

## A conjured Spellbook holds no worker threads

A conjure ran its steps on the Spellbook's worker threads, five by default, and kept them until its root conduit was
cleaned up. On Windows, each thread of free-threaded Python commits about 32 MB of memory as it starts, so every live
Spellbook held about 160 MB. Now a conjure ends its threads when it finishes, a load does the same, and every check
after conjure (a meld that has to resolve, `validate_resolution()`) runs on the thread that asked (GitHub issue #622).
Late binds and warm melds are unchanged.

- **What changes:** `phase_scheduler_barrier_timeout_milliseconds` can't cut off a check on your own thread; it is
  looked at between the check's steps.

## A required Nexus token that was never set no longer lets everybody in

With `with_creation_token_required(True)` and no `with_creation_token(...)`, `create_rift()` without a token made a
room, although the requirement without a value was meant to close creation. The same held for
`with_rift_access_token_required(True)` with `get_rift()` and `get_rift_by_name()`. Now such a requirement refuses
every call, and the error says how to set the token. **Breaking change:** a setup that relied on it must set the token.

## Code in a room imports only what the rules name

A `precision` layer over `safe` turned imports on, and allowing one root that a profile didn't list, such as `os` on
`hybrid`, opened every root that wasn't refused. Now a layer only narrows the profile under it, and the roots that you
allow are exactly what code may import: an empty result means nothing. **Breaking change:** once you allow a root, the
profile's own list no longer applies, so name every root the code needs, such as `math` and `json`.

## `research_module` lists the names a module exports

A module dossier's `export_surface` (`MutationResearch.module_view`, the rooms' `research_module`) listed the two keys
of the stored record, `all_declared` and `public_names`, instead of names. It now lists the module's `__all__` when it
declares names there, else its public names: its own top-level classes, functions and assignments without a leading
underscore (GitHub issue #586).

```python
commands.research_module(spell_id, module_name)["export_surface"]  # e.g. ['Store', 'make_store']
```

## A room's research stays in its worlds, and record checks in your source folders

The research commands of a capability or codegen room answer only for versions that a world the room is linked to
holds, active or parked. Naming any other version raises `ValueError`, lists leave it out, and the codegen room's
lane, group, ancestry, preview and synthesis commands take only such versions.

- **Breaking change:** a room can't read a version that no linked world holds, one that was cleaned up included. Link
  the room to the world that holds a version to read it.

Checking or loading a saved record no longer opens whatever paths the record names:

- **Drift checks** (`analyze_formation`, `analyze_checkpoint`, a load's preflight, `analyze_impact` and the rooms'
  drift reads) open a file only under the program's `user_source_root_paths`, or the working directory when none is
  set. Any other path, a network share included, is reported and not opened; the drift view counts it as
  `not_checked`.
- **Breaking change:** restore and graft don't contact a network share outside those roots, and don't run the saved
  copy of a module recorded there; the report says so. If your project lives on a share, add it to
  `user_source_root_paths`.

## A cluster carries every change, and shares by index or by spell id

A cluster now shares by SpellIndex unless you ask for spell ids, so members follow the versions of what's shared with
them (GitHub issue #599). Until now a spell shared by hand stopped working for the members when its owner switched
to a new version.

```python
cloud.create_cluster("team")                          # members follow every new version
cloud.create_cluster("pinned", share_by="spell_ids")  # members keep the version they got
```

- **What a cluster shares by itself** (its members' `unique_per_conduit_cluster` spells, or everything) carries every
  change in either setting: a new version, a later bind, a block, a transfer. Until now a later bind or version of a
  cluster spell reached the members only after a refresh. A later bind is also listed by `get_shared_spells()`, and
  saved, at once (GitHub issue #619).
- **A spell shared by hand** (`add_and_share_spell`) follows its index too, for members there and for later joiners.
- **A class shared without its parts** reaches the members that are there, alone. Until now they got nothing (GitHub
  issue #610).
- **Breaking change: stopping a share takes all of it back.** `remove_and_strip_spell` used to leave each member a
  plain borrow of the spell; a member that still needs it borrows it itself now.
- **Save and load** keep the cluster's setting and what was shared by hand. The record is 6.5.0; a saved cluster
  without the setting shares by index, and an older version loads the shares as it did before.

## A transfer keeps a borrowed index, and saves the links it makes

- **A borrowed index with no version lent** (all blocked, say) stayed with the old owner after a transfer, and the
  borrower never got the new owner's next version. It moves now (GitHub issue #607).
- **A link that a transfer makes is saved**, so a load has it again (GitHub issue #582).
- **What a cluster lent moves with the spell.** A member of a cluster that shares everything could keep a
  transferred spell after leaving, as a loan of its own.

## A conduit can be in several clusters, and your links stay

A conduit can join more than one cluster, at most one of them with a leader; the others work as overlays that share
their spells (GitHub issue #598). Until now a second join raised `ValueError`.

```python
cloud.add_conduit_to_cluster(agent, "team")    # "team" has a leader
cloud.add_conduit_to_cluster(agent, "tools")   # an overlay
cloud.add_conduit_to_cluster(agent, "crew")    # ValueError when "crew" has a leader too: leave "team" first
```

- **One leader per conduit.** A join into a cluster with a leader is refused to a conduit that is in another one with a
  leader, and an election is refused while a member is in another one. Both name the cluster to leave.
- **Leaving an overlay** takes back what it lent, and leaves what the cluster with the leader has stored.
- **Breaking change: a link that you made with `link()` stays until `sever_link()`.** A give-back, a released root, a
  leave or a deletion no longer cut it, even when it's empty, so `block_all` needs `sever_link()` first.
- **A link that only a borrow or a cluster made** is cut once nothing is on it and no cluster has both its ends, now
  also when borrow all ends, an index is unlinked or a version is cleaned up.
- **A give-back no longer takes a borrowed index with it** (GitHub issue #601). When no version of the index could be
  lent, the link counted as empty and was cut, and the borrower never got the next one.
- **A borrowed index keeps its version** when a cluster takes back its own loan of it, or a root that pulled it is
  released (GitHub issue #605). Until now a meld by the index id then raised `KeyError`. Only what the link itself
  hands over stays: a `read` version that an index lists under a `create` link goes with the borrow that brought it
  (GitHub issue #609).
- **Unlinking an index takes only what the index brought.** A version that you borrowed by hand, before or after
  the index, that a dependency needs or that a cluster shares stays, and ends its own way. Until now the unlink
  took it too (GitHub issue #606).
- **A transfer that keeps loans keeps why you borrowed.** A version that you borrowed by hand, or that a pulled
  class needs, beside its index link, is still borrowed for that reason from the new owner, so unlinking the index
  there leaves it (GitHub issue #612).

## A room is live, and needs no refresh

A room worked out what it showed once, when it linked a world: a spell bound afterwards wasn't listed, a scope that the
room opened was refused, and after a spell ended its listings raised `ValueError: Missing SpellRecord ...`. Now every
room, static rooms too, shows what is there when it's asked, under the same rules (GitHub issue #594). A rule that
names one spell opens only the spell it matched when it was set. `count_spell_records` and `count_conduit_records`
count what the room shows. **Breaking change:** they used to count everything published.
`refresh_runtime_projections()` still works, and isn't needed.

## Melder stores in your own folders, and no longer inside the package

**Breaking change:** checkpoints and formations that an older version has saved lie inside the installed package, in
`<site-packages>/melder/__melder_cache__/__crystallizer_cache__/<profile>/`. They stay there, and Melder doesn't find
them any more. To go on using them, copy the folder of the profile into the new data folder, before you delete that
environment. A container that mounted a writable folder at `melder/__melder_cache__` sets `MELDER_HOME` instead.

Until now, everything that Melder stores lay inside the installed package. A read-only `site-packages` refused every
checkpoint, and a new environment lost them all (GitHub issue #488). Now there are two folders:

| System | What Melder can make again | What you save |
| --- | --- | --- |
| Linux | `$XDG_CACHE_HOME/melder`, or `~/.cache/melder` | `$XDG_DATA_HOME/melder`, or `~/.local/share/melder` |
| macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
| Windows | `%LOCALAPPDATA%\melder\Cache` | `%LOCALAPPDATA%\melder\Data` |

- **To move both,** set the variable `MELDER_HOME` to an absolute path. Or name it in the program, before its first
  world: `AetherConfiguration.with_melder_home(path)`. `Aether().storage_folders` shows where everything lies.
- **The caches** are kept for each version of Melder and each environment. A new version deletes those of older ones
  when it first runs. You may delete them yourself at any time.
- **What you save** is found from every environment and by every version that reads its format. No new version deletes
  it.
- **All programs of a user share the profiles now,** `default` among them. A start with `CrystallizerBootstrap` takes
  the newest checkpoint of its profile, whichever program saved it. When it can't build that world, it stops, and says
  to name a profile (`with_profile("shop")`) or to set `MELDER_HOME`.
- **A save that is refused** raises an `OSError` that names the folder. An automatic checkpoint that can't be written
  no longer fails the change that set it off, such as a late bind. It's logged as a warning.
- **`system_cache_root_path`** of a frame names a folder inside Melder's cache folder, and no longer one inside the
  package.
- **Removed:** `AethericFrameConfiguration.resolve_system_cache_root_path()` and `resolve_conjure_cache_root_path()`.
  They worked out the old folder.

## A program can restart as often as it likes

- **A program that saved, restarted and saved again couldn't start a third time.** `CrystallizerBootstrap` said that
  its checkpoints were broken, because it counted those of both runs as one chain. A load could also mix the worlds of
  two programs that save under one profile. Now a load takes one checkpoint, and that holds one whole world (GitHub
  issue #510). `verify_checkpoint_chain` names the newest checkpoint of the profile in `last_checkpoint_id`.
- **A restart with a database could load an old world,** and said "complete". That happened when the database kept
  more checkpoints than the local folder. It loads the newest one now (GitHub issue #511).
- **A restart under a named profile failed** as soon as something was saved under it. Now `with_profile("shop")`
  works, and what the program saves afterward goes into the same profile.

A checkpoint's number now counts within the run that saved it, from 1.

## A program in one file can start again from what it saved

A program with its classes in the file that you start could save its world, and never load it (GitHub issue #515):

```
python shop.py      builds its world, and saves it
python shop.py      RuntimeError: ... root module '__main__' is not importable in this environment
```

Python calls the started file `__main__`, whatever its name is, and the check before each load couldn't look that up.
Now the check goes by the name of the file. The world of `shop.py` loads when a program called `shop` runs and has the
classes. That also goes for a saved piece (`restore_formation`), and for the worker processes that the program starts
with `multiprocessing`. The file may have changed or moved. In a console or a notebook there is no file, so only the
names of the classes count.

**What is refused now,** where a program in one file could already load, because it was started with `python -m`:

- A start under another file name, also after you've renamed your own.
- A start without one of the saved classes. Until now, the rest was loaded, and only the report named the missing one.
  Start under a new profile when you've deleted or renamed a class.
- A start of another program that shares the profile. It could get the first one's world, empty or filled with its own
  classes of the same names. Now the error names both programs, and says to give each a profile of its own.

What a worker process has saved with an older version stays refused. The next save puts that right.

## Each checkpoint holds the whole world

**Breaking change:** an older Melder can't load what this version saves. Its error says to upgrade. What an older version
has saved still loads.

Until now, a checkpoint held only what had changed since the one before it, and a start needed all of them. When one was
missing, the start was refused, and nothing that was saved could be loaded (GitHub issue #512). One went missing when

- a program had run for more than an hour before it saved. Melder makes a checkpoint every hour by itself, and with the
  default settings it doesn't write it,
- a program saved more often in one run than `max_persistence_crystals` says, 100 by default,
- it made several checkpoints, and wrote only the last one,
- or somebody deleted one old file, or one upload to a database failed.

Now each checkpoint holds the whole recorded world, and a load needs no other one. What you may notice:

- **A start reads one checkpoint,** the newest, from the folder or from your database, and sends nothing back to the
  database. After the start, only that one is in memory. To go back to an older one, read it with
  `reload_cached_checkpoint(id)`, and then load it. When an older version has saved the newest one, the start reads all
  of them, as before.
- **The files are called `<id>.json.gz`,** and are packed with gzip. A file takes roughly half a kilobyte for each spell.
  So 100 checkpoints of 1,000 spells take about 50 MB, where they took about 6 MB. `max_persistence_crystals` sets how
  many are kept.
- **A save takes longer:** 8 ms for 300 spells and 22 ms for 1,000, on one computer. One that held a single change took
  1 ms. A bind, a conjure and a meld take as long as before.
- **The record no longer grows with every change** for as long as the program runs. It holds what is there now.
- **`flush_checkpoint()` without an ID** writes and sends only what isn't stored yet, and what failed before. Until now,
  it wrote and sent every checkpoint again. A database that you attach later gets everything that is in memory, once.
- **Your store or upload handler gets the whole world each time,** as plain values that aren't packed: about 2 MB for 300
  spells, and 6 MB for 1,000. `apply_external_retention(...)` trims what your database keeps.
- **`describe_checkpoint(id)`** has a new key, `whole`, and no longer has `sequence_range` and `journal_entry_count`.
  `verify_checkpoint_chain()` answers "intact" for a checkpoint that holds the whole world.
- **The report of a load** no longer names a shortfall (`journal_entry_without_captured_payload`) for a spell or a scope
  that had only ended together with its Spellbook.
- **New:** `Crystallizer.reload_newest_checkpoint(profile_name)` reads what a start reads.
- **A damaged checkpoint file** raises an error that names the file, and says what to do.

The record format goes from 5.1.0 to 6.0.0, and a checkpoint no longer has the keys `sequence_range` and
`journal_segment`. Formations and index grafts carry the new number, too. So an older Melder refuses them as well,
although they look the same as before.

## The saved build plans have a limit

Nothing ever deleted a saved build plan. A program that builds a world for each customer had a folder that grew for
ever. Now a folder keeps 100 plans, and the one that was saved longest ago goes first (GitHub issue #509). The plans
of all worlds lie in one folder, and a world can have any name: a character that a file name may not have no longer
stops its plan from being saved.

## A saved build plan follows what a constructor asks for

Melder saves the build plans of a program, so that its next start is faster. A plan was used again as long as the
classes and their binds were the same. But a class can ask for something else without a change in its own code (GitHub
issue #464):

```python
# config.py said SqlStorage until yesterday
from storages import FileStorage as Storage

# report.py is unchanged
class Report:
    def __init__(self, storage: Storage) -> None: ...
```

The next start went on with the plan from before, and `Report` got a `SqlStorage` without an error. Now a Spellbook
makes all its plans anew when a parameter in one of its constructors asks for something else:

- another class or Protocol, a list instead of one object, or something that is no longer optional,
- a `SpellMap` or a `SpellContract` that names another spell, frame or binding name,
- an `override` in one of them that hands over another number or text, or fills another parameter.

**What to watch for:** an `override` with a number or a text that differs at every start, such as a time or a free port,
makes the plans anew at every start. Until now, such a program silently got the value of its first start. A list or an
object of your own doesn't do that. A saved plan only holds where the values of an `override` are, and each start reads
them there.

Two mistakes that a first start refuses can still go unnoticed on a later one. A `SpellMap` names another ready object,
but still the binding name of the old one. Or two consumers give one shared object equal lists, and later different
ones. A start without saved plans finds both.

## A damaged build plan no longer stops a program

A file with saved build plans that was damaged inside could make `conjure()` raise, or only the first meld (GitHub
issue #484). Of 120 files with one changed bit, 48 did. Now each file ends with a checksum. When a file doesn't match
it, Melder logs one warning and makes the plans anew, as for a file that can't be read at all.

## `import melder` closes the files that it reads

The import left the bundles of Melder's own built files open, and Python said so in a `ResourceWarning` (GitHub issue
#506).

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

The rollback also gives the borrowers back what the transfer had taken from them (GitHub issue #475). Until 0.2.8354 a
borrower lost the spell for good when a transfer failed late: its share was offered again before the spell had its old
owner, which is refused, and its link was gone, because a link ends with its last share. Now the spell goes back first,
then the link is made again from the side that had made it, and the spell is shared with the permission that the
borrower had. The borrower melds the same object as before.

The incident `ownership_transfer_failed` is recorded in the Spellbook that owns the spell after the rollback. It used
to go to the target's, where nothing was owed, and closed at once. After a complete rollback it closes with the next
check that passes. After an incomplete one it stays open until the spell leaves its Spellbook, because a check that
passes gives nobody back what is missing. A borrower that has ended in the meantime is owed nothing. It used to count
as one that is, so the incident could never close (GitHub issue #545).

A transfer that takes its dependencies along with `include_dependencies=True` left them with the new owner when it
failed at its last step, and nothing said so. Now they go back, too (GitHub issue #546).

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

## Cleaning up one spell no longer breaks the others

`cleanup_spell` on the first spell a Spellbook had bound - even one nothing else used - also destroyed compiled state
that other spells of that Spellbook still needed (GitHub issue #384). Nothing failed at once; it showed when one of them
had to be checked again, after a notch for example: every meld of it raised
`RuntimeError: RootResolutionBlueprint has already been cleaned.` until `validate_resolution()` ran. When the spell
cleaned up was a consumer's only provider, the consumer's first meld raised that error, and its second built an object
of the class that had just been removed.

A spell's cleanup now ends that spell's own state and nothing else, whatever order the spells were bound in. The others
rebuild after a notch as they always should have, and a consumer whose only provider was cleaned up raises
`UnresolvedInputError`, naming the input it is missing. Nothing changes for a Spellbook whose spells are never cleaned
up one at a time.

## Cleaning up a spell no longer disturbs other threads

In a dynamic frame, threads that each bound, melded and cleaned up a spell of their own could disturb each other
(GitHub issue #391). While one thread called `cleanup_spell`, a bind or a first meld on another thread, which had
nothing to do with that spell, now and then failed with
`AttributeError: 'Spell' object has no attribute 'spell_index'` or `RuntimeError: Spell has already been cleaned.` Or it
went through with a wrong plan. Then every later meld of that class refused an override name that its constructor takes
through `**kwargs`, with `No sockets found for override path`. `validate_resolution()` could fail in the same way.

`cleanup_spell` now lets the checks that are already running in the frame end before it takes its spell apart. Only the
thread that calls it waits. Binds, melds and checks go on, and it doesn't wait for one that begins later. The wait is
usually a fraction of a millisecond. Beside a `validate_resolution()` it lasts until that has ended, which took about a
second in a Spellbook with 3,000 spells. After ten seconds the cleanup goes on anyway and logs a warning. A cleanup from
inside a constructor or a hook doesn't wait for its own thread.

Two answers on other threads are right now as well. `inspect_spell` could return None for a spell of another Spellbook
that was there, and a meld that lacked an input could raise an `AttributeError` in place of `UnresolvedInputError`.
Nothing has to change in your code.

## Melds, changes and ending conduits no longer trip over each other

Several faults showed only when threads met at the wrong moment. Nothing has to change in your code, except where it
relied on one of the three things under "What is different now".

- **A constructor that melds** through its conduit could stand still for 30 seconds while another thread called
  `notch_spell`, and then the notch failed. Each waited for the other. Now the constructor's meld goes on, and the notch
  follows (GitHub issue #473).
- **A notch beside a borrower whose root ends** could fail. Worse, it could leave the creation gates of other conduits
  closed, and every later meld through those hung (GitHub issue #479).
- **A meld in a spell space** beside a notch could fail, and sometimes the notch did. Now a notch waits for it, as it
  waits for a meld through a conduit (GitHub issue #481).
- **`cleanup_spell`, a bind or a check** could fail while a linked root ended on another thread. The end of a root now
  lets the checks that are already running finish. They share the one second that it gives to running melds (GitHub
  issue #415).
- **A transfer beside a root that ends** on another thread could fail with an internal error, such as
  `RuntimeError: dictionary changed size during iteration`. Or another borrower kept its share with the old owner,
  without a word, and its melds failed later. Now a transfer passes over the roots that end meanwhile.
  `Aether().list_root_conduit_ids()` and `list_root_conduit_names()` could raise the same error (GitHub issue #545).
- **Melds by distinct objects,** as in `conduit.meld(spell=Service())`, could fail on several threads with
  `RuntimeError: dictionary changed size during iteration` (GitHub issue #477).
- **An interrupt,** such as Ctrl+C, left the change open in which it came. The next bind joined it, changes on other
  threads waited 30 seconds and were refused, and after a Ctrl+C while a notch waited, its conduits stayed closed for
  good. Now the change ends as after any other error, and the interrupt goes on (GitHub issue #483).
- **A change that failed just after taking its claims,** by an interrupt or a raising audit logger, kept them until the
  process restarted: every later bind in its Book waited 30 seconds and failed. Now the claims are given back, and the
  error reaches you as before (GitHub issue #564).
- **A new version beside an unlink.** `bind_inactive` and `add_to_spell_index` gave the index's borrowers their copy
  after the change had ended, so a borrower could unlink the index in between: the unlink raised
  `RuntimeError: Spell version ... not found`, and the borrower kept the new version. The copies are given inside the
  change now, and the unlink waits for it (GitHub issue #623).
- **A meld beside its lender's compile.** A meld of a class that takes something borrowed could fail with
  `PhaseExecutionError: ... 'NoneType' object has no attribute 'parameters'`, when the lender's Book compiled the
  borrowed class on another thread and then freed its data. A compile now reads that data under the borrowed spell's
  own lock, and the free waits for it. A meld that has its plan is unchanged (GitHub issue #624).

What is different now:

- **A change that waits for its own meld is refused at once.** When a constructor, a factory or a hook calls
  `notch_spell`, `upgrade_to_normal` of the conduit that it's being melded through, or `unelect_leader` of a cluster of
  that conduit, the change would have to wait until this very meld has ended. It raised a `RuntimeError` after 30
  seconds. It raises it at once now, and the text says why. Make such a change after the meld has returned. Binding,
  linking or cleaning up a spell in a constructor works as before.
- **A conduit that ends for good closes the spell spaces that other threads hold.** Their objects are closed when
  `cleanup()` returns, and no longer when the other thread leaves its `with` block. A later `meld` or `purge` in such a
  space raises a `SpellSpaceScopeError` that says so. A lesser conduit that only goes back to its pool leaves them to
  their threads (GitHub issue #474).
- **A meld in a spell space of a dynamic frame takes about 0.1 microseconds longer,** which is what the same meld costs
  through the conduit. Automatic frames pay nothing.

A notch also holds up other threads for a shorter time. It used to look every 100 milliseconds whether the running melds
had ended, and now it looks every millisecond. Beside four threads that meld all the time, it took 102 milliseconds
before, and takes about 2 now.

One case still waits as before: a constructor that binds or links while another thread's notch is waiting for its meld.

## What a conduit builds is closed, and stays its own, when links end and spells move

**Breaking change:** `transfer_spell_ownership` refuses four transfers that it accepted before. Each raises a
`RuntimeError` before anything has changed, and says what to do.

- **When both conduits have built their own object and there is room for only one.** That's a `unique_per_conduit` spell
  that both have melded. Until now, the arriving object took the place of the other one, and nobody closed that. Purge
  one of the two with `purge(spell_id=...)` and transfer again, or pass `move_creations=False`: then the new owner keeps
  its own, and nobody closes the old owner's any more, unless you purge it there first (GitHub issue #458).
- **When a managed spell leaves its objects behind, and one of them is still out.** With `move_creations=False`, the new
  owner starts with a pool of its own. The object could get into that one later, and then a pool with a limit of 1 lent
  out two. Give back what is out and transfer again, or let the pool move along with `move_creations=True` (GitHub issue
  #519).
- **When the target is a child conduit.** Afterward, nobody could meld the spell. Transfer to its root (GitHub issue
  #478).
- **When the target is the owner itself.** That took the spell out of its Spellbook.

What was wrong, and is right now:

- **A borrower's objects are closed when it ends.** An object that takes something through a `SpellContract` was never
  closed, neither at the end of its conduit nor at the end of the frame, and no error said so. A frame ends a borrower
  before its lender now, so each object is closed while what it uses is still open. In a ring of conduits that borrow
  from each other, one has to end after its lender (GitHub issue #403).
- **The end of one link leaves the others alone.** A sever, the end of a lender, or taking back a version that isn't
  active any more also dropped the objects that were built on what *other* lenders lend, and nobody closed those (GitHub
  issue #405).
- **A managed spell that takes something through a `SpellContract` can be leased.** The pull that brought what it needs
  took its pool away: "has no pool to lease from" (GitHub issue #404).
- **A failed pull takes back only what it has added.** A pull with dependencies that failed, and the release of a root
  spell, ended every empty link of the conduit. The failed pull also took away what the same spell had been lent before
  (GitHub issue #414).
- **A transfer leaves the new owner's `many` objects where they are.** They were dropped, also when the transfer failed,
  and never closed (GitHub issue #458). An error while the objects move comes out now, and the transfer is taken back.
- **An object that is a `dict` moves with its spell.** It stayed behind, and the new owner built a second one (GitHub
  issue #468).

What stays: when a link ends and the borrower goes on, what it built on what went is kept and handed out again, by
type or through a `SpellContract` (GitHub issues #603, #604). Nothing new is built from what went. A managed object
that is out at that moment goes back into its pool as usual. If it only comes back after the next pull, the next
lease can get it with what it was built on.

## A bind under a Protocol checks what its parents ask for, too

**Breaking change:** a bind that worked can be refused now. Here `Stream` builds on `Readable`, which asks for `read`:

```python
class Readable(Protocol):
    def read(self) -> str: ...

class Stream(Readable, Protocol):
    def close(self) -> None: ...

class File:
    def close(self) -> None: ...

book.bind(spell=File, spellframe=Stream, existence="unique")
# TypeError: Class 'File' does not structurally implement Protocol 'Stream'. Missing members: read
```

Until now, only what `Stream` itself asks for was checked. So `File` was bound, and the first call of `read` failed far
away from the bind (GitHub issue #461). Give the class what is missing, or bind it under a Protocol that asks for less.

This goes for classes, for objects that exist already, and for versions that `bind_inactive` adds. What isn't checked
for a Protocol's own members isn't checked for its parents either: names that begin with an underscore, data without a
value, and parameters.

## A class from a library counts with its own package

The spell_id of a class is made from its code. For a class from an installed package, it's made from the name and the
version of that package. Sometimes that was the wrong package (GitHub issue #463):

- When several packages share the first part of a name, the first one in the alphabet counted for all of them. A class
  from `google.cloud.storage` counted with the version of `google-api-core`.
- When another package is called like the import, that one counted, such as `attr` for a class from `attrs`.

So an upgrade of the right package didn't change the id, and the saved build plans of the old version could be used.
Now the package counts whose files hold the class. **The ids of such classes change once,** as they do after an upgrade
of their package: their build plans are made anew, and a checkpoint that you saved before still loads.

It's faster, too. Until now, every Spellbook searched all installed packages again, and so did each call of
`inspect_spell`, `registered_spell_id` and `check_if_bound` for a class whose package isn't called like its import. With
72 packages, a program with 20 Spellbooks spent 2.3 seconds on that. Now it's 15 milliseconds (GitHub issue #486).

A program can also upgrade a package while it runs. Once a module of that package is loaded again with
`importlib.reload`, its classes count with the new version, and get ids of their own. So the new class can be bound
beside the old one, or staged with `bind_inactive` and notched to (GitHub issue #526).

**The record of a saved class names the same package now** (GitHub issue #523). With the Crystallizer on, that record
says which installed package a class comes from, and in which version. You find it in a checkpoint, and under
`distribution_provenance` in what `describe()` returns for a saved class. Until now, it named the first package in the
alphabet that shares the first part of the name.

- `all_distributions` has only the right package. Until now, it listed all that share the first part of the name.
- A name can be spelled like the import, such as `pygments` in place of `Pygments`. It's the same package.
- What you saved before still loads, and keeps what it says.

The first bind of such a class is faster, too: with 66 packages installed, it takes about 220 milliseconds less.

**A saved class names the packages that it uses, too** (GitHub issue #530). Your module says `import requests`, and one
of its classes is saved. Now the record says which `requests` the program ran with. Until now, it named only the package
that a class comes from itself, although the text of `site_package_dependency_descent` promised the others. So
`distribution_provenance` has entries where it was empty.

- It names the packages that your modules import, and not what those need themselves.
- When a checkpoint is loaded, nothing compares the versions with what is installed.
- Each imported module adds about 140 bytes to a saved class. The first bind of a program takes about 45 milliseconds
  longer when one of the packages isn't called like its import.

**A broken package no longer stops the bind of another one** (GitHub issue #538). When the files that describe one
installed package were damaged, a bind could fail with `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9`. It
didn't say which package that was, and the class came from another one. Now Melder leaves the broken package out, and
writes one warning into the log that you've given it. That names the package's folder and what is wrong with it.

A class from the broken package can be bound, too. It counts with an unknown version until you've installed the package
again. Then its spell_id changes, as it does after an upgrade.

## A bind loads none of your modules

With the Crystallizer on, a bind writes down which modules a class needs, also those that it only imports in a method,
or under `if TYPE_CHECKING:`. To find them, it asked Python, and Python loaded them. So a bind ran code that your
program hadn't asked for (GitHub issue #537):

```python
class Report:
    def render(self):
        from shop.heavy import draw  # until now, binding Report ran shop/heavy.py

        return draw()
```

- **A bind could end the program,** when that module is a script that calls `sys.exit()`.
- **Two threads could wait for each other,** when one of them was loading that module, and the module binds a class
  itself. After 30 seconds, the import failed.
- **The check before a load** ran the package of every saved class, also when it then refused the load.

Now Melder looks for the file itself, and runs nothing. A save records the same as before, and the spell_ids stay.

**What to watch for:** a module that does something when it's loaded, such as signing itself in as a plugin, isn't
loaded by a bind any more. Import it in your program, as you have to when nothing is recorded.

One thing in the record is right now that was wrong. When a method says `import shop.pdf`, and `shop/pdf/__init__.py`
says `from .page import Page`, the record named `shop.page`, which doesn't exist, and left out `shop.pdf.page`.

## A `SpellContract` that nobody has filled is a missing input

A `SpellContract` leaves a hole on purpose, and another conduit fills it later. As long as nobody had, the class with
the hole and the one right above it were refused, also when the `override` had the value. And every class further up
was built, with the `SpellContract` object itself in place of what was asked for, and no error. A `unique` one kept it
for good, also after the provider had come. A class above a borrowed one with a hole got the same (GitHub issue #532).

Now the hole counts like any other input that nobody provides. Lend the provider, or hand the value over, on any
level:

```python
services.meld(Report, override={"config": config})             # the class with the hole
services.meld(Dashboard, override={"report>config": config})   # one above it, where "**config" works as well
```

A meld that needs it and has neither raises `UnresolvedInputError` before anything is built. The error names the
class, the parameter, the contract and both ways out.

- **It's another error than before:** the class with the hole raised `SpellbookValidationError`.
  `UnresolvedInputError` is a `MeldExecutionError`.
- **The provider has to be in the Spellbook of the class that is melded.** The lender's doesn't count for a borrower's
  class. As soon as the borrower has it, the next meld builds on it, without a `validate_resolution()` in between.
- **After a link is cut,** an object that exists already is handed out at once. Until now, that took a whole check.
- **An open contract doesn't show up as something that owes a check any more.** `conjure(validation_warnings=True)`
  still lists it.
- **When `validate_resolution()` finds a broken class,** everything that is built on it is refused until a check
  passes, and has an incident of its own. Classes further up, and those of a borrower, were still built from the plan
  that they'd had before (GitHub issue #535).
- **A value that a class hands down** with `SpellMap(X, override={...})` or `SpellContract(spell=X, override={...})`
  arrives. When nothing registered provides that input, the meld was refused, as if the value were missing (GitHub
  issue #536).

## A key with a star in an `override` works on every class

```python
conduit.meld(Report, override={"**title": "final"})
```

When `Report` needed nothing from Melder, that raised `TypeError: Report.__init__() got an unexpected keyword argument
'**title'`. With one dependency, it worked. Now `*name` and `**name` mean the same everywhere (GitHub issue #542):

- **A value that nobody provides** can be handed over like that, too. Until now, the class went on saying that it was
  missing.
- **A name that isn't there** raises `MeldExecutionError`, as on every other class. A constructor that takes `**more` used
  to get a value that was called `**name`, without an error.

A meld of such a class with an `override` takes about 0.1 µs longer. Without one, it takes as long as before.

## A class that needs a spell space is refused with the reason, and only while it needs one

A conduit can't build a class that lives as long as a spell space, nor a class that takes such an object. It says that
the spell "must be built from a spellspace".

- **That error only came while nothing else was built on the class.** Otherwise it was
  `'NoneType' object has no attribute '_creations'` (GitHub issue #413).
- **After a change, the conduit went by the last check.** When a `Session` no longer needed a spell space, a `Report`
  that takes it was still refused, until somebody called `validate_resolution()`. The other way around, the `Report` was
  let through, and failed inside. Now a meld runs the check that is owed first (GitHub issue #471).
- **`has_live_creation`, `describe_live_creation_status` and `meld_existing_spell`** run no check, and don't go by one
  that is out of date either.

## A pool keeps its limit after an `override`, and an ended child opens nothing

- **An object that was built with an `override`** doesn't count while it's out. But once it was given back, the pool lent
  out more than its limit for good. Now it can do that one time. When those objects come back, the surplus is closed,
  and the limit holds again (GitHub issue #459).
- **A child conduit that has ended** could still open a child. It got itself from the pool, and then its `cleanup()`
  raised. Now `create_lesser_conduit` and `enter_lesser_conduit` say that this conduit has ended (GitHub issue #480).

## MutationResearch can't stop a bind halfway any more

When MutationResearch refused an entry, the bind stopped in the middle. The Spellbook had the spell, and its world
didn't know it. Every bind after it failed as well, in every Spellbook. After a notch, neither the lender nor the
borrower could meld the spell (GitHub issue #402). Two calls led there. Both are refused now, and say what to do
instead:

- `stage_ancestry([...])`, or `synthesize_candidate(..., stage_ancestry=True)`, with a parent that nobody has
  declared. Declare it first, with `record_world_entry(spell_id)`.
- `join("default", into=...)`. Each new entry goes into the lane "default", so it has to stay open. Join the other
  lane into it.

When research still can't record something, the bind or the notch is finished first, and raises a `RuntimeError` after
that. It names the spell and the reason, and says how to record it later. In a bind window, it comes once, at the end.

## A program can end the Aether and begin again

`Aether().cleanup()` ends every world and the services around them, and the next `Aether()` is a new one. But the class
`Spellbook` went on holding the Aether from the import. So every Spellbook that was built after a cleanup asked a dead
one, and raised `RuntimeError: Aether has already been cleaned.` A saved checkpoint couldn't be loaded into the new
Aether for the same reason, because a load builds Spellbooks (GitHub issue #496).

A Spellbook now takes the Aether that is live when it's built, and keeps that one:

```python
Aether().cleanup()                       # ends every world
book = Spellbook(aetheric_frame="ops")   # belongs to the new Aether, which is empty
```

- In the new Aether, every name and every class is free again.
- A Spellbook from before the cleanup never reaches into the new Aether.
- The caches that Melder keeps for the whole process end with the Aether, too (GitHub issue #492). One of them held up
  to 64 classes of your program, the ones that it uses as a `spellframe`, so they could never be collected. Two hold
  compiled build plans, and the next start in the same process compiles those again. With 120 classes that need each
  other, its first melds took 3.0 seconds, where they took 1.8. With 10 classes, it was 1 or 2 milliseconds more.
- Did your tests set the private `Spellbook._aether` after a reset, to get around this? You can take that line out,
  because it has no effect any more. Reading it from the class doesn't give you the Aether any more either: call
  `Aether()` instead.

## A change of the access rules reaches every room

**Breaking change:** a change that names the world itself raises now. Leave the name out:

```python
rules = Nexus().get_frame_acl_builder("shop")
rules.begin_view_change()                       # the set "default", which every room on "shop" reads
rules.begin_view_change(contract_name="shop")   # KeyError: names the sets that there are
```

The same goes for commands and for codegen. `register_named_frame_acl_configuration` refuses a set with the name of
its own world, because no room would read it. And `rift.get_selected_contract_names(...)` answers "default", where it
answered with the name of the world.

- **The rules of a world could only be changed until its first room opened.** That room made a copy, and every room
  after it read the copy. A later change raised nothing, and counted for nobody: hidden spells went on showing, and
  forbidden imports went on running. Now a change takes hold at once, in every open room and in every new one (GitHub
  issue #423).
- **The 15th change raised a `KeyError`** when the rules had been changed before the first room. There's no such limit
  any more (GitHub issue #424).
- **A change that couldn't refresh an open room** left the rules unusable after `discard_change()`: none of them could
  be changed any more, and no room opened on that world. Now the error says that the new rules count, and the next
  change works (GitHub issue #424).
- **A change no longer fails because a room ends in the same moment** (GitHub issue #495).

## `rift.cleanup()` and `cluster.cleanup()` do the whole job

- **A room that was ended with `rift.cleanup()`** stayed on the lists of Nexus. Its name was taken, `remove_rift`
  refused it, the next change of the access rules raised, and with the settings as they come, no room could open on
  another world. Now it does what `nexus.remove_rift(...)` does (GitHub issue #495). So it waits for the threads that
  are inside, 30 seconds at most unless you've set `projection_refresh_gate_timeout_seconds`, and raises when they
  stay. A world that Nexus made for its rooms ends with its last room.
- **A cluster that was ended with `cluster.cleanup()`** left its members tied to it. Each meld of a
  `unique_per_conduit_cluster` spell raised an internal error, nobody could join the cluster, and its name was taken.
  Now it does what `delete_cluster` does (GitHub issue #494).
- **A `delete_cluster` that was refused,** because a constructor called it in the middle of a meld, lost the cluster:
  nobody could delete it any more. Now a refused call changes nothing (GitHub issue #494).

## What a cluster has lent goes back

**Breaking change:** a conduit that has left a cluster can't go on with what the cluster had lent it, and neither can the
members of a deleted one (GitHub issue #527). What it still needs, it has to pull itself.

```python
cloud.delete_cluster("team")
member.meld(Config)      # KeyError. It went on working when a shared spell needed `Config`
member.meld(Desk)        # the desk it built before; a new one would raise `UnresolvedInputError`
```

- **A deleted cluster took nothing back.** Its members kept what its shared spells need. Now they give it back. What
  a member built already stays handed out, so it can hold an object that the deleted cluster has closed; nothing new
  is built from what went (GitHub issues #603, #604).
- **A leave missed two things:** a version that wasn't active any more, and a dependency that a conduit outside of the
  cluster had lent.
- **The links you made stay** (GitHub issue #598, above). A leave or a deletion takes back what the cluster lent over
  them, and cuts only a link that a borrow or the cluster had made, once nothing is on it.

After a load from a checkpoint, what a cluster had lent still counts as lent by hand, so it stays (GitHub issue #548).

## A cluster can share everything its members have

`create_cluster("team", share_everything=True)` makes a cluster whose members have every spell that each other member
owns, without anybody linking them or writing contracts (GitHub issue #584). The default stays today's cluster.

```python
cloud.create_cluster("team", share_everything=True)
cloud.add_conduit_to_cluster(orders, "team")
cloud.add_conduit_to_cluster(billing, "team")   # each now melds what the other owns, and what it binds later
```

- **A join** links the newcomer with each member, in a direction that both link policies allow, and borrows all by index
  both ways. Late binds, notches, transfers and blocks reach the members as with borrow all. What you linked or borrowed
  by hand stays yours. Two members that can't be linked, such as two `inbound_only` ones, get nothing of each other: the
  join still adds the member, and raises a `RuntimeError` that names them.
- **A leave or a deletion** takes back what the cluster brought and ends the links that it made once nothing else is
  on them. What a member built already stays handed out (GitHub issue #604).
- **A `block_all` conduit may join** such a cluster. It gives only what it whitelisted, and gets what the others give.
- **One spell isn't shared or stripped by itself there:** `add_and_share_spell` and `remove_and_strip_spell` are
  refused, and a spell that the cluster brought can't be given back. Block it on the conduit that owns it instead.
- **Save and load** keep the cluster's kind and the links it made, and a load makes no link that the saved world didn't
  have. The record is 6.4.0; an older version loads such a cluster as a default one.
- The room command `create_cluster` still makes a default cluster.

**Breaking change:** a borrowed spell that gives a class a second provider, for a parameter that names none, now makes
that class's next meld raise `SpellbookValidationError`, naming both (GitHub issue #581). It holds for every borrowed
spell: from a sharing cluster, borrow all or a loan by hand. Until now the class kept working until something else
checked it again. Name the one you want with a `SpellMap`; once the other one is gone, the class works again. A member's
own late bind changes nothing, as before.

## `block_all`, `whitelist_all` and `disable_contract_mutation` do what they say

**Breaking change:** a `block_all` conduit takes part in no contract. It can't be linked to, link or join a cluster, and it can only be set on a conduit that has no link and is in no cluster. Nobody can ask to borrow with `block` any more.

```python
root.set_new_policy("block_all")        # RuntimeError while it has a link, or is in a cluster
other.link(root)                        # RuntimeError: `root` takes part in no contract
borrower.add_spell_to_contract(spell_id=spell_id, conduit=lender, permissions="block")   # RuntimeError
```

- **A `block_all` conduit still linked, was linked to, borrowed and joined clusters.** Only lending was refused (GitHub
  issue #422).
- **`whitelist_all` didn't lend a spell bound with `block`** to a borrower that asked for `create` or `read`. It lent it
  to one that asked for `block`, which any borrower could, under `default` too. Now `whitelist_all` lends every spell
  that isn't blocked for what is asked, and it can be set while there are links (GitHub issues #422 and #569).
- **`disable_contract_mutation` did nothing.** Now your calls that add or remove a contract raise on such a frame. Links
  are still made and cut, clusters still lend and take back, and a conduit that ends still takes its contracts with it
  (GitHub issue #482).
- **A saved world** with a link, loan or cluster membership of a `block_all` conduit, or with a loan asked as `block`,
  still loads. The load leaves each one out and names it in its report.
- `inbound_only` and `outbound_only` say who may start a link, and nothing about what is lent. The guide on policies says
  so now (GitHub issue #426).

## The error after `nexus.cleanup()` says what to do

The Aether makes Nexus, and ends it. When somebody calls `nexus.cleanup()` on its own, no Spellbook can be built any
more, and the next one raises a `ValueError`. That error used to speak of a missing Aether. Now it names the calls that
help: `Aether().cleanup()` to end everything and begin again, and `nexus.deactivate()` to only switch Nexus off (GitHub
issue #504).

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

## A borrower's consumer resolves its granted version again when the lender notches back

A borrower granted one version of a lender's index (`add_spell_to_contract(spell_id=...)`) holds a copy of it that
is active only while that version is the index's active version. When the lender notched away from it, the
borrower's consumer of that version was refused with `UnresolvedInputError` ("nothing registered provides it"), as
it should be; but after the lender notched back, the consumer kept getting that refusal although the borrower held
the version again, while a consumer bound fresh then resolved it. Only cleaning the consumer up and binding it again
brought it back (GitHub issue #209, C14).

Now, when a lender's notch makes a borrower's parked copy active again, the borrower's consumers waiting for it are
told, as they are when a borrower receives a copy for the first time, and the consumer's next meld builds it with
the version. Nothing changes while the version is away, or for a borrower receiving a version for the first time.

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

## A dynamic frame records what is broken, and what still owes its check, as incidents

**Breaking change:** in a dynamic frame, the SpellbookValidationError a meld raises when its check finds a spell broken
now opens with a line naming the incident melder recorded for it - "'Mid' (spell_id <id>) failed its structural check at
this meld; incident inc-3 is open for it on Spellbook <id> (devops_list_incidents in a Nexus capability or codegen
room)." - and the report it always carried follows from the second line on. The exception types are unchanged. Code
that matches the first line of these errors reads the report from the second line on; an automatic frame's errors are
unchanged.

Until 0.2.8334 a Book's validation flag went up when something needed a check, and nothing said why. Now, in a dynamic
frame, melder records an incident in the frame's IncidentManager whenever a check finds a spell broken - a late bind's
check after its window commits, a notch's check, a meld's check, `validate_resolution()`'s structural run - and when a
late bind or a notch makes a version active that passed its structural check but still owes its full check, or
`cleanup_spell` removes a class that another one takes. Agents
read them in a Nexus room - a capability or a codegen room - through the room command `devops_list_incidents`:

```python
command = rift.space.command_system
for record in command.devops_list_incidents(root.id, status="open"):
    print(record.kind, record.spell_index_id, record.summary)
```

`devops_list_incidents(conduit_id, *, status=None, frame_name=None)` returns the incidents of that conduit's
Spellbook as frozen `IncidentRecord` values, open ones first, for a conduit the room may reach; `status` takes
"open", "acknowledged", "suppressed" or "resolved". A harness gets it, like every room command, from
`tool_definitions()` and calls it through `run_command`. The kinds:
- `spell_broken`: a spell whose own check failed, with the root cause (its validation code and message) and the change
  that surfaced it (`change_id`, the request id of the bind window or notch) or the check that found it (`found_by`:
  "meld" or "validate_resolution").
- `impacted_by_dependency`: a spell broken only because a spell it depends on is; it points at that root incident and
  resolves with it. The spell with the fault gets its `spell_broken` incident from its own check, whether a meld or
  `validate_resolution()` finds it, and the error of `validate_resolution()` names that spell and lists the classes
  refused for it in a note (GitHub issue #529). A borrower refused for a part it doesn't hold records nothing on the
  lender's spell.
- `validation_required`: a spell that still owes its full check (every phase, as a meld runs them): a version a notch
  or a late bind made active, or a class that takes one `cleanup_spell` removed, its summary naming the removed one
  (GitHub issue #387). Its next direct meld runs that check, or `devops_validate_pending` (below) runs a batch of them.
  After a cleanup the check passes a class that now only lacks an input, which is legal; what was built before stays
  usable.

Melder opens and resolves incidents itself: an incident resolves when its spell has nothing left to check in its Book
- a meld, `validate_resolution()` or `devops_validate_pending` passed - or when its spell leaves the Book. The incident
of a failed transfer that couldn't undo everything only resolves when its spell leaves the Book.
Acknowledging or suppressing one is a label and changes nothing else. While any incident of a Book is open its
validation flag stays up,
so its melds take the checked path. A broken spell whose fix does not re-check it - disposing one of two competing
providers, for one - keeps its incident open until `validate_resolution()`; the incident's summary says so. The last 256
resolved incidents of a frame are kept; open ones are never dropped. An automatic frame records no incident. A failure
to record an incident never replaces the error of the operation that found the problem: it is added to that error as a
note, or logged at ERROR when the operation raises nothing. A failed ownership transfer's incidents now name the Book
that owns the spell, the transfer's change id and the error as their root cause.

## `devops_validate_pending` runs the full checks notches, late binds and cleanups left owed

A Nexus capability or codegen room's `devops_validate_pending(conduit_id, *, spell_ids=None, frame_name=None)` runs, in
one call, the full check of every version in that conduit's Spellbook that a notch, a late bind or `cleanup_spell`
left owing one - the versions with an unresolved `validation_required` incident - and returns the spell ids that
passed. It suits a batch of notches made with `validate=False`:

```python
for spell_index, version_id in staged_versions:
    root.notch_spell(spell_index=spell_index, spell_id=version_id, validate=False)
passed = command.devops_validate_pending(root.id)  # raises once, after checking them all, if any failed
```

`spell_ids` narrows the batch to the given versions' lineages. A version that fails is recorded as `spell_broken`, and
after checking the rest the call raises one SpellbookValidationError naming every failure, each failure's own error as a
note. Like a meld it waits while a notch holds its window, and it does not hold the room's other commands up while its
checks run. It builds nothing and records no change. In an automatic frame it returns `()`.

The capability and codegen rooms serve both commands - notches happen in both, through a codegen room's code and
through the live conduits a capability room hands out - and the static room has neither. Conduit has neither method:
agents reach both through the room commands.

## Melder keeps a record of every change

Each frame's change control now keeps the last 256 change records: one per change-control transaction that ends - a
bind window, a conjure, a notch, a link, a transfer - with its request id, type, who started it, the Spellbook,
conduits and spell it touched, and whether it committed, was aborted or failed; `cleanup_spell`, which runs no
transaction, records itself (an id starting "op-"). A notch's `change_reason` is kept as the record's `why`. Checks - a
meld, `validate_resolution()`, `devops_validate_pending` - record nothing. An incident's `change_id` is the request id
of the change that surfaced it. Nothing about the changes themselves is different.

## A late bind no longer leaves its window's mark behind

When two threads late-bound into one Spellbook one after the other, the second window could start while the first was
still finishing; the first window's late bind was then never checked by its own call, and its late-bind mark stayed:
every other thread's meld of that spell was refused "is being late-bound by another thread" until the spell was disposed
(GitHub issue #209, C16). Each bind window now keeps its own record of what it bound and holds the Book's validation
flag through its own reason, so a window checks, clears and releases only its own spells, whatever another window does
meanwhile. Nothing changes for one window at a time.

## `end_transaction()` without a type ends a bind window

**Breaking change:** `Spellbook.end_transaction()` and `Conduit.end_transaction()` called with no type, while the
thread's innermost transaction is a bind window, now end that window exactly as `end_transaction("bind")` does: after
conjure its late binds are checked at its end, and a broken one raises SpellbookValidationError (the spell stays bound
and broken). Until 0.2.8334 an untyped end skipped the window's end: its late binds were never checked, their marks
stayed, and other threads' melds of them were refused. An untyped end whose innermost transaction is another one ends
that one, as before.

## A first frame created through Nexus applies the spell-id regime you configured

When Nexus created the process's first frame through its frame manager, the spell-id regime configured on the
Aether beforehand was reported but not applied. With `process_wide_unique_spell_ids=False` configured, every frame
still shared one process-wide spell-id registry, so one class bound in two frames was refused at the second bind with
`SpellIdCollisionError`; `Aether.process_wide_unique_spell_ids` answered True while the configuration said False;
and a later `configure` with per-frame ids was refused as a change of the sealed regime. With nothing configured,
no configuration was installed or frozen (GitHub issue #209, C13).

A first frame now seals the regime whichever way it is created, as a first frame a Spellbook creates always did:
the configured regime applies and the configuration is frozen, and with nothing configured the defaults are
installed and frozen. Nothing changes for later frames or for a first frame created through a Spellbook.

## A checkpoint or formation load holds its claim for the whole load

`Crystallizer.load_checkpoint` and `Crystallizer.restore_formation` now hold the Aetheric Mediator's claim for the
whole load: the whole world for a checkpoint load, the target frame for a formation load (the whole world when no
`target_frame_name` is given). A frame created on another thread while a load runs - `Spellbook(aetheric_frame=...)`
for a new frame, Nexus's frame creation - waits for the load to finish. Until now a load held only the load gate,
which holds back other threads' transactions but not the creation of frames, so a frame created during a load could
decide what the load restored (GitHub issue #209):
- a first frame fixed the spell-id regime before the load could install the one it recorded, so a checkpoint recorded
  with `process_wide_unique_spell_ids=False` that binds one class in two frames failed with "This record binds one
  spell id in two frames", where the same load alone completes;
- a frame Nexus created under a recorded frame's name kept Nexus's posture over the recorded one, and gained Nexus's
  root conduit beside the restored one.

The waiting thread goes on once the load ends. Nexus's create of a frame the load restored raises `ValueError`
("... already exists"), as a strict create of any existing frame does. A frame creation that waits longer than the
plane's limit (30 seconds) raises `RuntimeError` naming the load's claim. Getting a frame that already exists never
waits, and a load that nothing races restores what it always did.

When a saved conduit goes into a live frame with a settled posture other than the one that it was saved with, the load
keeps the live posture, as before, and its report now says so: the shortfall
`live_frame_posture_kept_recorded_posture_skipped` for that frame.

## Auto-pruning weak containers no longer fail, slow down or remove the wrong element

A `WeakConcurrentDict` created with `auto_prune=True` prunes dead entries on reads such as `len()`. If an entry was
removed while the prune walked its entries - by a garbage-collection callback on the same thread, or by a node's
cleanup - the read could raise `RuntimeError: dictionary changed size during iteration`. The prune now walks a copy
of the entries, as the dict's collection callback already did. `clear()` and `batch_update()` raised the same error
on live entries, because each fires the entries' collection callbacks, which remove them from the dict mid-walk;
they walk a copy now too. And a collection that raced the dict's cleanup could leave the dict's lock held for good;
it now always releases it. Clearing, updating or batch-updating an auto-pruning dict also slowed to quadratic time
with its size, because each entry's collection callback searched the whole dict for its own key. The callback now
carries its key, so each removal is one lookup.

`WeakConcurrentList` and `WeakConcurrentSet` had a worse form of the same problem. With `auto_prune=True`, their own
collection callback also ran when a removal fired an element's callbacks, and removed the element a second time:
`del lst[0]` or `lst.remove(a)` on `[a, b, c]` left `[c]`, `del lst[0:2]` on six elements left two, `lst.clear()`
ran only every other element's callbacks and left the rest uncleaned, and a set's `clear()` and `batch_update()`
raised `RuntimeError: Set changed size during iteration`. Each removal now takes the element out before it runs
the element's callbacks, so the element is removed exactly once and every callback runs, on a live element. A
callback that runs during a removal no longer finds its element still in the container. A collection that raced a
list's or set's cleanup could also leave its lock held for good; it now releases it. And `WeakConcurrentSet.pop()`
of an element that was already collected now cleans the node it removes.

## A weak container's failing callback is reported, not swallowed

A callback registered on a weak container's element - through `WeakConcurrentList.append_with_callback`, or on a
`WeakRefNode` with `add_callback` - used to fail silently: every error it raised was swallowed. The callbacks now
all run, and then their errors are raised together as one `ExceptionGroup`. When a container method fires them -
removing, replacing or clearing elements, or cleaning the container up - it finishes its own work first and then
raises: the group of the one element it fired, or one group holding each failing element's group. `pop()` and
`popitem()` raise instead of returning, with the element already removed. When an element is garbage-collected,
no caller exists, so Python reports the group through `sys.unraisablehook`, as it does for any failing weakref
callback. Nothing changes for callbacks that do not raise.

**Breaking change:** code that relied on a failing callback passing unnoticed now receives an `ExceptionGroup`.
Fix the callback, or catch the group with `except*`.

## The lineage registry raises its children's errors instead of swallowing them

A frame's lineage registry (`SpellSystemStates`) used to swallow three kinds of failure: a child's failing cleanup
during its own cleanup, a failed attach of the frame's RiskManager, and a dropped conduit state's failing cleanup.
Each now raises to the caller, so a defect in a child's teardown or attach shows where it happens. Nothing changes
when no child fails.

## A RiskManager failure reaches the caller instead of a log line

A Spellbook tells its frame's RiskManager when it conjures, late-binds, notches, takes or gives back a contracted
copy, disposes a spell and is cleaned up. A RiskManager error during one of those calls used to be logged at ERROR
and skipped, and a failed lookup of the frame's RiskManager skipped the call silently. The error now reaches the
caller. A healthy RiskManager does not raise there; the change matters when it has a defect, which now shows where
it happens. A late bind that fails this way leaves its spell bound, as after any failure past its registration.

## A checkpoint that was just saved stays

The folder for checkpoints keeps as many as `max_persistence_crystals` says, 100 by default. When it was full, the next
save deleted the checkpoint with the lowest number. But every process counts its checkpoints from 1. So a new process
could lose its first checkpoints as soon as it had saved them, and `flush_checkpoint` returned their ids all the same
(GitHub issue #508).

Now the checkpoint that was saved first goes, whichever process saved it. Its file name says when that was, so Melder no
longer opens every file at every save. With 100 checkpoints, finding the oldest one took 14 ms, and takes 0.6 ms now.
And two processes that save at the same time no longer fail with a `FileNotFoundError`, when both want to delete the
same file.

On Windows, a save now waits up to 3 seconds when another program has the file open, such as a second one that saves the
same formation. It gave up after 0.3 seconds, which a busy machine could reach (GitHub issue #540).

## A load never builds over something that is there

**Breaking change:** `Crystallizer.load_checkpoint` and `Crystallizer.restore_formation` look for everything that they
would bring before they build anything. When something of it is there already, they raise `RuntimeError`, name each
thing in the way and how to clear it, and leave what is alive as it is (GitHub issues #416 and #499). In the way are:

- a frame of a saved name, also an empty one. With `target_frame_name`, the target's name has to be free;
- a conduit, a named lesser conduit or a cluster whose name is taken in the frame that it goes into;
- a class or a function that is bound already, anywhere in the program, or whose address another spell has in that
  frame. With `with_process_wide_unique_spell_ids(False)`, only the same frame counts;
- a module that an agent has written, when one of its name is loaded with other code;
- an active Nexus or MutationResearch, when the checkpoint holds one, too.

Until now, a checkpoint built into a live frame of the same name and said "complete". It replaced the settings of an
active Nexus and the research of an active MutationResearch, and used the live code of an agent's module instead of the
saved one. A saved frame was mixed into a live one of its name. And a class that was bound already let the load fail
halfway. What is free loads as before, for example a saved conduit into a live frame.

A start with `CrystallizerBootstrap` in a new process works as before. To upgrade a program that loads later:

- Load before the program builds anything, and before it switches Nexus or MutationResearch on.
- To load a world back in the process that has just ended it, end its frame, too, because a frame stays after its last
  conduit has ended: `Aether().find_frame(name).cleanup()`. When Nexus or MutationResearch was saved with it, switch
  that one off with `Nexus().deactivate()` or `MutationResearch().deactivate()`.
- `restore_formation(..., skip_existing=True)` still builds a saved conduit without its name when that is taken. It is
  for names only, so a class that is bound already refuses the load with it, too.

## A load that fails leaves nothing behind

A load can fail halfway, for example when a class has changed since the save and the saved wiring doesn't fit it any
more. Until now, its frame stayed, empty, and couldn't be configured again. And when the checkpoint held a Nexus or a
MutationResearch, the failed load ended the program's own, and no Spellbook could be built in that process any more:
"There is no live Nexus" (GitHub issue #517).

Now the load takes back everything that it has built, its frames included. Nexus and MutationResearch are off again,
with the settings and the research that they held before. So the program can load again, or build its world anew. Only
the recorded settings of the Aether stay, when the program had given it none. Its own replace them.

## `bind_inactive` refuses what `bind` refuses

**Breaking change:** `bind_inactive` took a number, a text or bytes, and staged it as a version. It now raises the
`TypeError` that `bind` raises. `None` raises `bind`'s `ValueError`; it used to end in an `AttributeError`. Bind a
class, a function or an existing object instead (GitHub issue #472).

In an automatic world, `bind_inactive` still raises a `RuntimeError`, but now it does so before it runs any of your
hooks.

## Two calls of the static room's viewer respect the room

`clone` and `list_spell_source_ids_for_frame` of a static room's viewer ran without the room's hooks, and still
answered while the Rift was being removed. They now run the hooks, and are refused once the Rift is closed, like every
other call of a viewer (GitHub issue #420).

## Errors late in a teardown reach the log

A conduit and a Spellbook each lend their logger to a helper. Both helpers ended it when they were cleaned up, so
whatever failed after that in the same teardown was logged nowhere. Now the conduit and the Spellbook end their logger
themselves, as the last step (GitHub issue #493).

## A transfer moves or ends every borrower's loan

`transfer_spell_ownership(force_unshare=False)` promised to keep the borrowers, and didn't: each of them went on
holding the spell from the old owner, which no longer owned it. They lost it when that conduit ended, and their melds
raised internal errors once the new owner changed or disposed the spell. Now each borrower holds it from the new owner,
with the same permission, whether it had borrowed a version, a parked version or the whole index, and what it has built
stays (GitHub issues #552 and #557).

- A transfer that keeps the loans is now **refused** when the new owner couldn't lend to a borrower (the new owner is
  `block_all`, or the policies refuse the link). The error names each such borrower, and nothing has changed. Transfer
  with `force_unshare=True` to end the loans instead.
- A cluster's loan follows the spell in both modes: the cluster lends it again from the new owner when that one is a
  member, and lists it as who shares it; otherwise its members no longer have it. The report's new
  `cluster_members_without_it` names those that don't. Until now the default left the old owner on the cluster's list
  and took the spell from the members until they joined again (GitHub issue #559).
- The default, `force_unshare=True`, now also ends loans of a whole index and of a parked version. Their borrowers
  kept them until now, and their melds raised an `AttributeError` once the new owner had disposed the spell.
- In both modes the new owner keeps no loan of its own spell.

## Borrowed versions are looked up by their own spell_id

- `get_spell_in_contracts` and `find_contracted_spell` answer exactly the version that you name, parked or active.
  Until now they answered the version that the index had active here for any of its ids, also one you had never
  borrowed, and nothing for a parked loan.
- `get_all_spells_in_contracts` and the listings by conduit give each borrowed version once, parked ones too, with its
  own Spell. One parked loan no longer makes the full list raise, and `validate_contracts_and_define` accepts its link
  (GitHub issue #558). `meld` still refuses a parked version.

## A cluster change beside its deletion is refused

- A join, leave, election, unelection or refresh that meets the deletion of its cluster is refused with a clear error
  and changes nothing; one that started first finishes first, and the deletion waits for it. Until now such a change
  could fail with an internal error and keep its claims, so that every later change of those conduits timed out
  (GitHub issue #549). A conduit that joins once a deletion has begun is refused, where it joined and gave everything
  back.

## A join that is refused leaves the cluster as it was

- A join adds its conduit inside its own change, once that change is admitted. A join that isn't admitted, such as one
  that gives up waiting for a busy member, leaves the cluster as it was. Until now the conduit stayed a member with
  nothing shared, and could not join again before it left (GitHub issue #611).
- A join beside the election or unelection of a leader waits for it. Until now either could fail with
  "Set changed size during iteration" and leave the cluster half set up (GitHub issue #591).
- A conduit that is cleaned up while its join waits is refused and never listed. Until now its id could stay a member,
  and later elections failed.

## A load gives back loans as they were lent

- After a load, what a cluster had lent, and what came with a pulled root, is taken back as before the save. Until now
  a load made every loan one made by hand, so leaving the cluster, deleting it or taking the root back left them
  (GitHub issue #548).

## A spell id always fits the thing it stands for

**Breaking change:** a few spell ids change once. That goes for a thing whose data holds itself, is nested more than
about 250 deep or is longer than a million characters, and for a class whose objects were copied or pickled before it
was bound. A saved world loads as before, because the loader translates its ids, and saved build plans are made anew
once. A saved research history keeps the old ids, and an id that you wrote down yourself for such a thing doesn't fit
it any more. Of 4,758 classes from nine packages and Python's library, none got another id; 6 of 4,500 functions did.

A spell's id is made from the code of what you bind and, for an object, from its data. Four things were wrong with how
it was worked out (GitHub issues #409, #411, #554 and #555):

- **A bind could take seconds, or not end.** An object was read again for every way that led to it. Nine objects that
  all know each other took 3.3 s, and each further one made that about eight times as long. Now each thing is read
  once, and they take under a millisecond.
- **Deep data was dropped.** Past about 250 objects in a row, the id was made from the type alone, so two different
  objects got one id and the second bind was refused.
- **Two different circles could get one id,** such as a door that opens and closes and one that stays closed. Circles
  now count by what each thing holds and how they hang together.
- **Copying or pickling an object changed its class's id,** so `check_if_bound` said no about the very class that was
  bound.

Working out an id takes a few microseconds longer, about 8 µs for a class, which a bind doesn't show. Objects of which
very many look alike take longer: a ring of 10,000 of them about a second. A Spellbook now forgets the code it has
read once it's conjured, and at the end of each later bind window.

## A cached function is its own spell

A function decorated with `functools.cache` or `functools.lru_cache` had the spell id of every other cached function, so
a second one couldn't be bound (GitHub issue #561):

```python
@functools.cache
def get_settings(): ...

@functools.cache
def get_database(): ...

book.bind(spell=get_settings, existence=Existence.unique)
book.bind(spell=get_database, existence=Existence.unique)   # was refused as already registered
```

Its id is now made from the function it wraps and the cache's `maxsize` and `typed`, and an edit inside a cached method
moves its class's id.

The same goes for the functions that `functools.partialmethod`, `functools.singledispatchmethod`,
`types.DynamicClassAttribute` and `enum.property` keep: an edit inside one didn't move the class's id, so the edited
class was refused as already registered. Now it does.

**Breaking change:** cached functions, and classes and objects that hold a cached function or one of these four, get
another spell id once. So do the classes of Python's `enum` module, if you bind them themselves. Every other id stays. A
saved world with such a class loads as before, because the loader translates its id.

## An inherited constructor's annotations are read where it is written

A class that inherited its constructor had the names in that constructor's annotations looked up in its own module and
body (GitHub issue #390). With `from __future__ import annotations` in the base's module, `conjure` could refuse the
class, or another object arrived without an error:

```python
# base_strings.py
from __future__ import annotations
from typing import Any

class TextBase:
    def __init__(self, **kwargs: Any) -> None: ...

# user_module.py, which doesn't import Any
from base_strings import TextBase

class FromText(TextBase): ...   # conjure refused this class
```

The names are now looked up in the module and the body of the class that holds the constructor, also for `__new__` and
for a metaclass's `__call__`, which weren't looked up before. A subclass that gave such a name another meaning, with
`from engines import Motor as Engine` for one, now gets the base's `Engine`. A dataclass's inherited fields are read
the same way, where each field is declared (GitHub issue #573). Spell ids don't change.

## A class annotation takes the class it names (GitHub issue #408)

**Breaking change:** a class of the same name no longer stands in for the class that a parameter names.

```python
class Work:
    class Pool: ...

class Garden:
    class Pool: ...

class Store:
    def __init__(self, *, pool: Work.Pool): ...
```

With only `Garden.Pool` bound, `Store` used to be given a `Garden.Pool`, without an error. Now the meld raises
`UnresolvedInputError`, which names both classes. `meld(Work.Pool)`, `purge` and `has_live_creation` find nothing
for it, and a `list[Work.Pool]` holds only `Work.Pool`s. A function that has a class's name no longer counts as that
class. Two Protocols of one name are told apart the same way, so `meld(spellframe=...)` with one of them finds only
what is bound under that one; the name as text, `meld(spellframe="Greeter")`, finds what is there as before.

What still counts as the class that a parameter names:

- every version of it in the same index, so a notch keeps the consumers of the version before;
- a class with the same module and qualified name, so an edited class that is bound again serves them too. A class
  made inside a function counts only as itself.

A checkpoint, a formation and an index graft keep the classes each index has served (record 6.1.0), so consumers of a
version that you removed before saving still get the newer one after loading.

A type that is imported only for the type checker goes by its name, as before. Spell ids don't change.

**To upgrade:** bind the class that the annotation names, or supply it with `override`. When another class already
holds the plain name, bind yours under a binding name and give the parameter a
`SpellMap(Work.Pool, binding_name=...)` default. A module that runs as a script and is also imported has two copies
of each of its classes, and they are two classes now.

## Borrow all

A borrower can now take everything that a linked conduit owns, and everything it binds later, with one call:
`borrow_all_indexes(conduit=lender)`, the one for general use, or `borrow_all_spell_ids(conduit=lender)`, and
`stop_borrowing_all(conduit=lender)` gives it back. It takes every version, active or not, and what comes later: a bind
after conjure, `bind_inactive`, a transfer in. Each spell comes with the permission asked for, or its own when that is
lower, and a blocked spell never comes. While it is on, single loans from that
lender can't be given back; stopping takes back exactly what it brought, and what was borrowed by hand stays. Ending the
link takes back everything, as before. It is saved with the world. A later bind that a borrower can't be given still
binds, and raises an error naming each borrower and why (GitHub issue #565).

## A borrowed index hands over no version that the lender blocks

- A lender checks each version before it goes over an index link: at the borrow, when a version is added later and at a
  notch. A version bound with `block`, or with less than the link asks, isn't handed over; while it is active, the
  borrower has nothing in its place and the meld says why. Until now only the active version was checked at the borrow,
  so a blocked version could be melded after a notch (GitHub issue #568).
- A transfer that keeps loans goes through while such a version is active, where it was refused. A load leaves out a
  loan that may no longer go and names it, where it now would fail.
- The Book's own `bind_inactive` tells the borrowers of the index, as the Conduit's does; until now they didn't list the
  version (GitHub issue #572).
- Severing a link also stops the borrower's Book tracking the indexes it borrowed over it.

## A constructor that needs a definition-only class is refused clearly

**Breaking change:** a constructor that asks for a class bound with `resolvable=False`, by annotation or `SpellMap`,
and gets no value raises `UnresolvedInputError`, naming the parameter and the class and asking for it with
`override=`. Until now a class without other dependencies raised Python's `TypeError`, one with them a
`MeldExecutionError` caused by it, and the `SpellMap` form built the object with the `SpellMap` itself. Code that
catches `TypeError` there misses the new error, which is a `RuntimeError` like other meld errors. A plain default, a
supplied value and a constructor's own errors are as before (GitHub issue #551).

## A load keeps each conduit's link policy (GitHub issue #575)

A policy set with `set_new_policy` is now saved with the world. Until now it was saved only when the conduit next
linked, severed or took a transfer, so a load could give back the policy from before. And once a conduit that had
narrowed to `inbound_only` or `outbound_only` was saved again that way, loading the world failed as a whole. A load
now sets those two policies after the links, clusters and loans are back.

A blocked spell is no longer lent under `whitelist_all` (GitHub issue #569), so a saved world that has such a loan
loads without it and names it, as it does any loan the lender no longer lends.

## A lender can block and whitelist single spells and whole spell indexes

On the conduit that owns them: `block_spells(spell_ids=[...])` and `block_spell_index(spell_id=...)`, with
`unblock_spells` and `unblock_spell_index`; `whitelist_spells` and `whitelist_spell_index`, with their `unwhitelist_`
calls. Binding can say it too: `block_index=True` on `bind`, `ensure_bound`, `bind_inactive` and `scan_bind`, and
`SpellBinder.with_blocked_index()`.

- A block takes the spell from every borrower that holds it at once, and the meld there says the lender blocks it.
  Taking the block off gives it back with no new borrow, unless the borrower dropped the loan meanwhile. Nothing is
  checked at a meld, and the lender's own melds are never touched.
- What is said about a spell beats what is said about its index, which beats the conduit's policy. A `block_all`
  conduit that whitelists something can be linked and lends only that; it still borrows nothing and joins no cluster.
- A version moved to another index takes that index's rule; one split off from a blocked index stays blocked.
- The rules are saved with the world, move with a transfer and come with a graft. Saved records say 6.3; an older
  Melder reads such a world and ignores the rules.
- **Breaking change:** `whitelist_all` no longer lends a blocked spell, borrow all included (GitHub issue #569).

## A load keeps what a borrow with its dependencies made (GitHub issue #579)

A save now holds the links and loans that a borrow with `link_dependencies=True` makes, also through a cluster's
share. Until now a load could come back without them, or failed as a whole with "No contract found for conduit ID".
A link that only such a borrow made still counts as one after a load, so ending a cluster still cuts it.

A save made by an older version that holds a loan without its link now loads: the load makes the link. A loan that
such a save never recorded stays lost.

## A borrower that melds first no longer breaks a spell (GitHub issue #580)

A spell bound before its owner had one of its dependencies is checked again at its first meld. When a borrower melded
it first, the check looked in the borrower's Book: the borrower failed, and the owner failed from then on too. This
happened in a running program, and after a load. The check now looks in the owner's Book, whoever melds first.

Where only the borrower has the missing provider, the borrower's meld now raises `UnresolvedInputError`, as the
owner's does, instead of `SpellbookValidationError`, and the spell is not marked broken.

## A long chain of dependencies conjures (GitHub issue #574)

A long chain of dependencies, each taking the one before it, could fail with a `RecursionError`: at `conjure`
from about 1,000 links, and at the first meld from about 330 links of a shared lifetime such as `unique`. Three
walks in Melder called themselves once or more for every link; they now keep their own stack.

- A chain of `many` classes conjures and melds past Python's recursion limit.
- The first build of a shared chain still calls one function per link, so it builds up to about 1,000 links at the
  default limit. A longer one conjures, and its first meld raises `RecursionError`.
- Conjure time still grows with the square of a chain's length (GitHub issue #587).

## A meld no longer fails while links change

The first meld of a borrowed spell, and a meld of a name that the conduit doesn't have, look through the conduit's
links. While another thread linked or cut a link of the same conduit, that could raise `RuntimeError: dictionary changed
size during iteration`; in a trial of 3,000 links and cuts beside melds, it did 170 times (GitHub issue #589). A meld
that has found its spell once doesn't look again, and its time is unchanged.

A meld could also raise `RuntimeError: ... no spell object found` when another thread took a loan back, or cleaned up
the conduit's own spell, in the middle of the lookup. It now finds the spell, or raises `KeyError` as for any spell that
isn't there (GitHub issue #618).

## A refused meld names every missing input at once

A class without dependencies that lacked both an input that nothing provides and a definition-only one was told of
them one meld after the other. Now the first refusal names both, in the order of the constructor, as it already did for
a class with dependencies. The same holds for an open `SpellContract` or a `SpellMap` beside a definition asked by
annotation. Only the error changes: a meld that builds runs nothing more (GitHub issue #578).

## `validate_resolution()` checks what changed, beside other work

`Conduit.validate_resolution()` rebuilt every class of a Spellbook while it held none. Beside a meld or a late bind it
could leave a later meld waiting for good, hang, or fail both. It now runs as a transaction, as a conjure does: binds,
notches, links and other checks take their turn with it, and it takes its turn after a late bind's own check. It checks
one class at a time, holding that class as a meld does, and melds of other classes go on (GitHub issues #392, #502 and
#503). A `cleanup_spell` that lands while a check is on its class waits for the check instead of failing it. A lender that
shuts down while a borrower's check is on one of its classes no longer fails that check (GitHub issue #596).

It checks only the classes that a change marked, or that it refused before. What changes for you:

- A class that arrives in a Spellbook or leaves it now marks every class that takes it, and everything built on
  those: after a bind, a contract, a transfer, a cleanup, a notch or a park (GitHub issues #385, #386, #210 and #541).
  After a second provider, or a cut link, a class that worked before can be refused, as in a world built fresh. A
  class refused over a provider that you have since cleaned up is judged again, and melds as a missing input.
- It raises for every fault it finds, also for one it only recorded before, such as a part that a borrower lacks
  (GitHub issue #528).
- A class refused only for what it is built on gets no incident of its own; the error names it in a note. One cause
  raises its own error, several raise one report of them all.
- A refused class keeps its reason, and each later meld of it names it. Once it passes a check, it builds again and
  its incident is resolved, a notched version that other classes use too (GitHub issues #522 and #544).

The new `MeldExecutionError.late_bind_open` is True when a meld reached a class that another thread is still
late-binding. A check passes such a class over, and its bind checks it.

## A borrowed class that you never meld no longer slows other melds

A conduit that had borrowed a class and never melded it took the checking path on every warm meld of its own classes,
about four times slower, until the borrowed class was melded or `validate_resolution()` ran. A borrowed class is now
checked for the borrower as soon as the borrow, the cluster share, the lender's notch or the lender's late bind brings
it, as its first meld would check it, so melds keep their speed (GitHub issue #592). Borrowing costs about 1.5
milliseconds a class for that. A borrowed class that still waits to be compiled, as after a load or a notch with
`validate=False`, is checked at its first meld, as before; so is one built with a part the borrower doesn't hold,
which that meld now refuses (GitHub issue #602).

## A borrower builds only with parts it holds (GitHub issue #602)

A plain borrow took a class alone, and its meld built it with the lender's parts, also with one that the lender binds
with `block`: the borrower couldn't meld that part, and got it inside the class that takes it.

- **Breaking change:** `add_spell_to_contract` and `add_spells_to_contract` borrow a class's parts with it, and
  `add_index_to_contract` borrows those of the index's active version; it takes `link_dependencies` now. A part that
  is blocked, or can't be lent, refuses the borrow, and the error names the class and the part (GitHub issue
  #608). A part the borrower holds already stays as it is, whatever its permission. `link_dependencies=True` also refuses one held with another permission, and `False` borrows the class or
  the index alone.
- **Breaking change:** a meld of a borrowed class is refused, naming the part, while the borrower doesn't hold a part
  that it would be built with: one that the lender bound or borrowed after the borrow, an item added to a list that the
  class takes, a provider that the lender holds for a `SpellContract`, or a version that the lender notched in.
  Borrow the part by its id (`add_spell_to_contract`) or its index (`add_index_to_contract`), or pass the parameter by
  name. A borrow by id is that one version: to follow a part's notches, borrow its index. Until now such a meld built
  with the lender's part (GitHub issue #580), while `validate_resolution()` reported it (GitHub issue #600).
- A cluster told to share without dependencies, with `set_auto_link_dependencies(False)`, gives a member the class
  alone, so its meld is refused until it holds the parts.
- Giving a borrowed class or index back leaves the parts borrowed, as it did for a borrow that brought them before.
  `remove_root_from_contracts(root_spell_id=...)` gives the class and its parts back together.
- What a meld hands out without building is handed out as before: an object that exists already, and whatever is built
  on it.
- A borrower's `validate_resolution()` that refused a borrowed class left the lender and every other borrower unable to
  meld it, with a `RuntimeError` about its creation context. It now refuses the borrower alone.

## A class that holds a weak proxy can be bound

A class that kept a `weakref.proxy` of a class, a container, a number or a text, as a class value, in a default argument
or in an object's data, couldn't be bound: computing its spell_id raised `TypeError`. A proxy now counts as a weak
reference does, by its type and not by what it stands in for. No spell_id that worked before changes (GitHub issue
#560).

## A class whose set changes while it is bound no longer raises

Computing a spell_id walked each set it met, so a set that one of your threads changed at that moment made the bind
raise `RuntimeError: Set changed size during iteration`. A copy of the set, made in one step, is read now, which costs
one copy of each set met while an id is worked out. No spell_id changes (GitHub issue #562).

## A function from `create_autospec` can be bound

`unittest.mock.create_autospec(your_function)` returns a function that keeps a mock, and binding it raised `TypeError`.
It binds and melds now, with the same spell_id in every process (GitHub issue #563).

## A `singledispatch` function keeps its spell_id

Once a case was registered on an abstract class, the spell_id of a `functools.singledispatch` function depended on how
many `ABC.register` calls the process had made, so it differed from one process to the next. It stays the same now. A
function whose cases are all on concrete classes keeps the id it had; one with a case on an abstract class, which got a
new id in each process, has a fixed one (GitHub issue #566).

## Packaging and documentation

The guides "Link, pull, and choose permissions", "Registration" and "Overrides" say all of the above.

The guide "Named conduits, ownership transfer, and severing" and the docstring of
`Conduit.transfer_spell_ownership` say what borrowers get (GitHub issues #552, #557 and #559).

The docstrings of the internal `TransferOfOwnership`, `Incident`, `ConduitWard`, `CachingSystem` and
`ManagedSpellQuantity`, and of `Conduit.scan`, say who ends what: the helpers of a transfer and of a scan end with the
call that made them, also when it fails, and a managed pool that has ended no longer keeps the class it managed (GitHub
issues #475, #489, #490, #491 and #493).

The docstrings of `Conduit.cleanup_spell`, `Conduit.validate_resolution`, `Spellbook.cleanup_spell` and
`Spellbook.inspect_spell` say who waits for whom, and the new internal `RunningChecks` documents the count of the checks
that are running in a frame. The expert guide on structural operations has a section on cleaning up a spell beside other
threads (GitHub issue #391).

The docstrings of `Crystallizer.load_checkpoint`, `Crystallizer.restore_formation` and `CrystallizerBootstrap`, and of
the internal `RestoreEngine`, `LoadAdmission` and `CrystalLoaderSystem`, say what is in the way of a load, and what a
load that fails takes back. The guide "Restore and cold boot" has a section on it, and the README, the troubleshooting
page, the operating sheet for agents and three expert lessons follow the rule (GitHub issues #416, #499 and #517).

The docstrings of `Conduit.transfer_spell_ownership`, and of the internal `ConduitWard`, `TransferOfOwnership`,
`Creations`, `ManagedSpellQuantity` and `AethericFrame`, say what a link's end drops, what a transfer refuses, and in
which order a frame ends its roots. The guide "Named conduits, ownership transfer, and severing" says it for users,
and the guide on managed spells says what becomes of a pool that a transfer leaves behind, and of an object whose pool
has ended (GitHub issues #403, #404, #405, #414, #458, #468, #478 and #519).

The docstrings of the internal `SpellCompilerSystem` and `SpellCompilerArtifact`, and of the compiler's phases 5 to 7,
say who owns what a check of a whole Spellbook builds: the new internal `ResolutionRunArtifacts` holds the blueprint of
every root and the system index for the run that built them and ends them with it, and each spell keeps its own
blueprint. The source and test maps, their indexes and the source graph describe it (GitHub issue #384).

The docstrings of the internal `SpellSystemStates` and `SpellLocalTopology` say who owns a spell's local topology:
the registry keeps the current one per version and hands it out shared, so it never cleans one it replaces or
drops, only what it still holds at its own cleanup. The internal Phase 5 and Phase 8 readers of the registry use two
new public reads instead of its private fields. The source and test maps, their indexes and the source graph
describe these changes (GitHub issue #209).

The docstrings of `Spellbook.end_transaction` and `Conduit.end_transaction` say what `success` does for a bind
window - nothing: the window commits unless an error is in flight, and nothing it bound is undone - and that after
a failed late window an agent runs `validate_resolution()` once the fixed spells are bound; `Conduit.end_transaction`
no longer says `success=False` marks a bind window abort-only. The docstring of `Spellbook.scan` says how to recover
from a scan a failing target stopped. The internal `SpellSystemStates` and `WeakConcurrentDict` no longer test for
None the fields their constructors always build, and the methods that changed document what they raise. The source
and test maps, their indexes and the source graph describe these changes (GitHub issue #209).

The docstring of `Conduit.cleanup` describes the teardown's close and its one-second wait, and the new internal
methods `CreationGate.close_terminally` and `CreationGateController.close_for_teardown` document theirs. The
docstrings of the transfer helper `TransferOfOwnership` - its `execute`, its rollback and the undo steps - say what a
failed rollback reports, and the docstring of `Conduit.cleanup_spell` says it takes the Spell object or its spell_id
and names each refusal. The docstring of `Conduit.notch_spell` says a version that fails its check stays active and
broken and how to go back, and so does the expert guide on governed change. The source and test maps, their indexes
and the source graph describe these changes (GitHub issue #209, C9, C10, C11 and C15).

The docstrings of `Spellbook.end_transaction`, `Conduit.end_transaction`, `Conduit.notch_spell`,
`Conduit.validate_resolution`, `Conduit.cleanup_spell` and `Spellbook.conjure` - whose Raises now name
SpellbookValidationError - describe these changes, and the `IncidentRecord` value type documents its own. The source
and test maps, their indexes and the source graph describe the incidents, the change records and the bind windows
(GitHub issues #372 and #209, C16).

The docstrings of the internal `Aether._create_frame`, `Aether._collapse_configuration_on_first_frame` and
`Spellbook._reactivate_contracted_spell` describe the first-frame seal and the reactivated copy's announcement, and
the source and test maps, their indexes and the source graph describe both (GitHub issue #209, C13 and C14).

The internal `SpellSystemStates` no longer keeps a set of the spell-index ids every revalidation mark also
recorded, which nothing read, nor its drain `consume_dirty_indexes()`; each mark still gates the lineage it reaches.
The docstring of the internal `Spellbook._run_post_conjure_structural_phases` says its callers hold no Spellbook
lock (GitHub issue #209, C4 and C7).

The room command lists of the capability and codegen rooms, and the docstrings of `devops_list_incidents`,
`devops_validate_pending` and the internal `RiftDevOpsSystem` and `CommandSystem.attach_devops_system`, describe the
DevOps room commands; the docstrings of the internal `Conduit._list_incidents` and `Conduit._validate_pending` say
they are the commands' door. The source and test maps, their indexes and the source graph describe them (GitHub issue
#380).

The docstrings of the internal `Aether._ensure_frame`, `Aether._create_frame`, the new
`LoadGate.admits_calling_thread` and the crystallizer's load verbs describe the load's claim and the frame births it
holds back, and the Aetheric Mediator's notes name the loads that now use it; its `Identity` contract states the
model the plane rests on: an identity is one actor on one thread. The source and test maps, their indexes and the
source graph describe them (GitHub issue #209).

The internal Aetheric Mediator plane now handles a transaction begun inside another on the same thread, modelled on
the frame-level mediator: the same identity on the same thread joins its open session, `Mediator.begin`'s new
`existing_request_id` nests another identity's call under an open session on that thread, and a joined call's scopes
are added to its session's claims - or refused at once, never waiting, when another holder has them. A new internal
`NestedTransactionJoiner` holds those rules; `Mediator.get_active_session()` replaces `has_any_active_session`, and
Aether's frame creation on a crystallizer load's thread nests under the load's session instead of skipping the plane
(GitHub issue #382).

The README and the guides no longer promise what Melder doesn't do (GitHub issue #429). A static room creates and links
nothing, but it can use the objects that exist already, so it isn't read-only. A `SpellMap` target where nothing is
bound waits for an `override`. It fails at `conjure()` only when its class is bound at another address. The names of
disposal methods count only for a class, inherited methods included, and not for an object that exists already or for
what a function returns. Nobody should meld a spell while it's being transferred. And an object that a managed spell
built with an override goes back into the pool.

The documentation has a new page, "Where Melder stores things": the folders for each system, how to move them, what is
deleted and when, and why a program names a profile of its own. The README and the guides on checkpoints, restore and
external storage point to it, and the troubleshooting page has two more rows (GitHub issue #488).

The README, the guides on checkpoints, restore, storage and external storage, the operating sheet for agents and six
lessons say that each checkpoint holds the whole recorded world, and what that takes on the disk and in a database
(GitHub issue #512). The expert lesson "A world that outlives its own runtime" loads its world when it runs as a script,
too. The guide on restore says how a program in one file is known (GitHub issue #515). The guides on checkpoints,
persistence and restore also say that only a dynamic world is saved (GitHub issue #521).

The guide on managed spells says to give each object back once, because Melder doesn't check it: an object that was given
back twice is in the pool twice, and two holders can get it (GitHub issue #476). It also says what an `override` does to
the limit. The README, the guide on registration and the operating sheet for agents say that the parents of a Protocol
are checked, too (GitHub issues #459 and #461). The new internal `InstalledPackages` documents which package a module
comes from, and belongs to the Aether (GitHub issues #463, #486 and #526).

The guide on clusters says what goes back when a conduit leaves, or when the cluster is deleted (GitHub issue #527),
and how a cluster shares everything (GitHub issue #584).

The README has a section on `purge`: it disposes what Melder holds for one target, it doesn't cascade, and what it leaves
alone (GitHub issue #543).

The docstrings of `Conduit.validate_resolution`, of `MeldExecutionError` and of the internal marks, verdicts and
`ValidateTransactionStrategy` say what a check looks at now, and so does the guide on governed change (GitHub issue
#531).

The internal-bind guard manifest holds 664 entries (639 at 0.2.8330): the new value records `ChangeRecord`
and `IncidentRecord`, the Spellbook's `BindWindow`, the rooms' `RiftDevOpsSystem`, the plane's
`NestedTransactionJoiner`, the compiler's `ResolutionRunArtifacts`, the frame's `RunningChecks`, the Aether's
`StorageFolders` and its error `StorageFolderError`, the loader's `LoadCollisions`, the binding pipeline's
`InstalledPackages` with its value `InstalledPackage`, its `CodeWalk` and `CircleShape`, the Crystallizer's
`ModuleFinder`, `BorrowAllWay`, `LendingRule`, `ChangeLendingTransactionStrategy`, `ValidateTransactionStrategy`
a cluster's `ClusterSwitch` and the Crystallizer's `RecordedPathRule` joined it.

Agent documentation metadata and the whole-repository LLM bundles are rebuilt for 0.2.8422.
