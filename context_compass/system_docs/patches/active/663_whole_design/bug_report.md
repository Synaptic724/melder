# Bugs found by reading the whole code base (#663)

**Status:** the first drafting round and all 34 readers are in; every module of `src/melder` was read in full. The bugs
are accepted as listed: a sample is checked again, and each is confirmed as it's worked on (the owner, 2027-01-02).
The developers have gone through them and marked none as not real.
Added after that pass, by the testers of the drafts: A24, B44 to B46, F55, F56, K23 to K27, M27, N35, R15,
S29 to S33 and U9. A4, A5 and S3 say more than they did.

**How to read it.** Each bug stands once. **Run** means a script reproduced it; **read** means it follows from the
code. **Weight** is the architect's rough rating: **High** is a wrong result, lost data, a freeze or a broken signed
promise in normal use; **Medium** needs an unusual order, setting or threads; **Low** is a leftover or an edge.
Faults that somebody could use are in the last section, published before repair on the owner's decision of
2027-01-02 (Melder opens no network endpoint).

## Look at these first

- **A22**: ending a world beside named child scopes can freeze the program (confirmed).
- **K13**: a sharing cluster links two worlds and lends across them (confirmed).
- **K11, K12**: a borrow can miss a part, or a contract's provider, against D99.
- **S7, S8, B20**: a failed or interrupted batch of binds leaves classes that are never repaired or never shared.
- **B22, B23, B24, M20**: a wrong class or a closed object is handed out, or a fault turns into internal errors.
- **P24 to P30**: a save or a load can silently lose spells.
- **M15, A11**: a scope's next user hangs; a failing logger leaves a scope half ended.
- **F1, F2**: one request can receive another request's object (confirmed).
- **F3, F15, F22, F41, F56**: saved data or code in a room can do what it shouldn't.

## Worlds, the Aether, loggers and settings

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| A1 | `find_frame(name).cleanup()` and `Aether().cleanup()` raise no disposal failure; with logging off nothing is seen | run | High |
| A2 | A world ended on one thread while another ends the Aether fails with "Crystallizer has already been cleaned", and a second `Aether().cleanup()` returns while the first still runs | run | Medium |
| A3 | After a service's cleanup, or a failed end or start of the Aether, the next Aether hands out old services | run | Medium |
| A4 | A world or Spellbook made, a thread waiting for a change, or a load worker call, while the Aether ends or after it, gets an internal `AttributeError` | run | Medium |
| A5 | A wait limit of not-a-number is accepted; the first conjure fails or cleans the world's settings; infinity waits forever, and while a load runs a change raises `OverflowError` at once | run | Medium |
| A6 | A dynamic and a plain first conjure of one new world at once can fail the dynamic one (D3) | run, gap widened | Medium |
| A7 | The conduit cloud's public `cleanup()` runs on a live world; after it no new root or named child can be made | run | Medium |
| A8 | After a world ends, an unconjured Book and held control objects fail with internal errors | run | Low |
| A9 | `StorageFolderError`, raised by four public calls and a bootstrap start, isn't on the package root | run | Low |
| A10 | `pip` is still required (#407) | read | Low |
| A11 | A program's logger that fails on every record leaves a root half ended: its objects are never disposed, and a second `cleanup()` does nothing (D57) | run | High |
| A12 | A logger that raises makes `link`, `sever_link`, `set_new_policy` and `create_lesser_conduit` raise after they took effect | run | Medium |
| A13 | A conduit's end calls `cleanup()` on a logger the program only lent, and Melder sets the level of a logger it's given (D64) | run | Medium |
| A14 | `Aether().storage_folders.use_home()` moves both folders while a world exists, against the signed #488 line | run | Medium |
| A15 | `KeyboardInterrupt` during a load's wait leaves the load gate held | run | Medium |
| A16 | While recording, activating a spare settings object overwrites the recorded root settings | run | Medium |
| A17 | `activate()` can apply settings that were never activated | run, order forced | Low |
| A18 | `get_conduit_by_id` raises `RecursionError` with 2,000 nested child scopes | run | Low |
| A19 | Replaced settings are never ended, and an installed object that the program made is ended (D57, D64) | run | Low |
| A20 | `async_using_cleanup()` raises `NotImplementedError` on a Melder object and cleans nothing | run | Medium |
| A21 | Binding-name and enum lookups keep a program's `str` subclass alive after the Aether ends | run | Low |
| A22 | Ending a world while another thread makes or ends named child scopes deadlocks both; new Spellbooks and rooms then wait forever | run, confirmed | High |
| A23 | A relative `MELDER_HOME` with a configured folder still makes the first world, against the #488 line | run | Low |
| A24 | A warning about ignored world settings reaches only a logger given to the Aether; under automatic logging it is lost | run | Low |

## Changes, checks and build plans

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| B1 | A bind that lands while a class is being checked is lost: its melds raise until another change, and `validate_resolution()` doesn't repair it (D35, D62) | run, order forced | High |
| B2 | A meld is refused as broken when nothing is, when a late bind of something it takes lands then (D62) | run, 44 of 1,000 | High |
| B3 | Each conjured root, and each ended conduit with its Book, leaves a revalidation hook until its world ends (D57, D64) | run | High |
| B4 | `disable_all_transactions_after_conjure` lets notch, index moves, block calls, `set_new_policy`, `validate_resolution()` and `upgrade_to_normal` through | run | High |
| B5 | An index move or a transfer doesn't pause running melds; beside a transfer a second `unique` can be built (#410) | run | High |
| B6 | A `SpellMap` with an `override` on a definition-only class raises instead of reporting (D5, D13, D14, D25) | run | Medium |
| B7 | After a notch, a `SpellMap(X)` default says nothing is bound, though `meld(X)` gets the new version | run | Medium |
| B8 | With `profile="detailed"`, `bind` runs the class's descriptors, and one that raises fails the bind | run | Medium |
| B9 | A check waits for a meld inside a class for up to 30 seconds, not the one second of D18 | read | Medium |
| B10 | A call that joins its own window claims nothing more, so a joined link window misses a third conduit (D23) | run | Medium |
| B11 | A link or a notch inside a Book's own bind window times out on itself | run | Medium |
| B12 | A notch holds new melds of other spells on the roots that it seals while it runs (D17) | run | Medium |
| B13 | `disable_linking=True` doesn't stop a share-everything cluster linking its members, and refuses `sever_link()` | run | Medium |
| B14 | Finished changes and windows, and records of ended Books and conduits, stay until the world ends (D57, D64) | run | Medium |
| B15 | A borrow that commits can still raise afterwards, without saying that the loan stands | run | Medium |
| B16 | Information checks run at once from several threads can count too low | run | Low |
| B17 | `spell.validated` is True while `validation_result_phase4` is None, which the property says means "not checked" | run | Low |
| B18 | Another thread can leave, commit or fail an open change; Melder's own calls don't | run | Low |
| B19 | Replaced build plans and a run's stop signal are let go without their cleanup (D57) | read | Low |
| B20 | A bind window or conjure that ends while the thread handles an exception counts as failed: late binds go unchecked and a waiting class stays unbuildable | run | High |
| B22 | A fault that only the plan step finds, brought in after conjure, makes every later meld raise an internal error, closes its incident and passes the next check (D13, D14, D25) | run | High |
| B23 | A class named before it is defined is matched by name, so another module's class of that name is injected without a word (D53) | run | High |
| B24 | The lifetime rule checks direct typed dependencies only: through a `many` or a `SpellContract` a `unique` keeps a closed object | run | High |
| B25 | A cycle closed by a late bind marks only one member; the other stays valid and its melds raise an internal error (D13, D25) | run | High |
| B26 | Two threads can build one spell's plan; when one fails first, later melds of that spell hang | run, failure forced | High |
| B27 | `notch_spell` inside a hand notch window closes no gate, returns mid-meld and records nothing | run | Medium |
| B28 | A conduit hand window of another kind joins the open one; leaving raises, and the outer one stays open with its claims | run | Medium |
| B29 | A cluster share, strip or unblock inside a window of another kind, or a joined call refused while widening, leaves a window open without an error | run | Medium |
| B30 | A thread that ends inside a window makes every later load fail until the world ends | run | Medium |
| B31 | A change already waiting when a load starts can run inside the load | run, timing forced | Medium |
| B32 | A cluster join claims only the members it saw before waiting | run | Medium |
| B33 | A notch or a leader's unelection re-enables a conduit that `disable_meld()` paused; a child made while a notch waits isn't paused | run | Medium |
| B34 | A second meld queued behind a rebuild gave up after 60 s, not 30 (D18) | run | Medium |
| B35 | Adding or removing a lent spell while its consumer melds gives refusals with no reason and internal errors | run | Medium |
| B36 | At conjure, plan-step faults raise a phase error instead of the report (D5) | run | Medium |
| B37 | `Optional[list[X]]` with nothing bound passes conjure, then the meld raises `TypeError` | run | Medium |
| B38 | A chain of 3,000 `SpellContract`s fails conjure with `RecursionError` | run | Low |
| B39 | A borrower's compiled plan keeps the lender's object alive after the loan ends (D64) | run | Medium |
| B40 | A later start that takes saved plans keeps the earlier start's `list[...]` order | run | Medium |
| B41 | The first `validate_resolution()` after conjure rechecks every class another is built on (#531) | run | Low |
| B42 | Name and position payloads over a positional-only or a filled parameter fail in some builds and not others | run | Low |
| B43 | The phase scheduler's `cleanup()` during a run leaves a worker blocked (no owner does that today) | run | Low |
| B44 | A lender's end, or a loan given back or severed, gives the borrowers' classes no incident (D20) | run | Medium |
| B45 | A late bind's own check has no step time limit | run | Low |
| B46 | A class built on one that needs itself, or on a cycle, has an incident that points nowhere (D25, #529) | run | Medium |

## Meld, lifetimes, scopes and managed objects

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| M1 | With `generalized_singleton_specialization_enabled` (off by default), after `purge` of a `unique` a class keeps handing out the disposed object | run | High |
| M2 | Same setting: below a class melded once, an unfilled `SpellContract` or a `SpellMap` nobody provides is passed in as its value (D83) | run | High |
| M3 | A meld that fails after the taker of a managed lease was built keeps the lease; a pool of one stays used up | run | High |
| M4 | A managed object built with an `override` can be lent again with parts that are already closed | run | High |
| M5 | A missing input or unfilled `SpellContract` can be refused after other parts were already built (D83) | run | Medium |
| M6 | An `override` for a `many` object inside an existing or idle pooled object is ignored without a word | run | Medium |
| M7 | A position and a name for one parameter: a class with dependencies drops the named value, one without raises `TypeError` | run | Medium |
| M8 | A child or spell space that goes back to its pool keeps an object passed as `spell=` (D64) | run | Medium |
| M9 | Ctrl+C in a disposal method leaves the other objects open, and a second `cleanup()` does nothing (D57) | run | Medium |
| M10 | A first build of more than about 1,000 linked shared objects raises `RecursionError` (#574) | run | Medium |
| M11 | A constructor's error comes out bare for a class without dependencies, and as `MeldExecutionError` otherwise | run | Low |
| M12 | Confirmed again: #469 and #470 | read | Medium |
| M13 | A `many` or per-scope object that finishes building after its root ended is never closed, and the meld fails with an internal error (D57) | run | High |
| M14 | A root's end waits as long as a constructor or a rebuild takes (30 s seen), against D21; a child ending meanwhile cuts the wait to 0.2 s with a meld inside | run | Medium |
| M15 | A child paused by `disable_meld()` goes back to the pool still paused, so its next user's melds hang | run | High |
| M16 | A second `cleanup()` through an old reference to a child ends whoever holds that child now | run | High |
| M17 | After `cleanup_spell` and a new bind under another address, a scope still hands out an object for the old name | run | Medium |
| M18 | A disposal method set only on an object is dropped, and async disposal and reset methods never run (D54) | run | Medium |
| M19 | A managed spell bound again closes its old pooled objects with the new disposal names | run | Medium |
| M20 | Two `type()`-made classes of one name count as one, so the wrong one is melded and injected (D53) | run | High |
| M21 | The elastic pool's end raises if an object comes back meanwhile, and the rest are never destroyed | run | Medium |
| M22 | A child reused from the pool ignores `create_lesser_conduit(logger=...)` | run | Low |
| M23 | A spell-space spell melded through a conduit raises a plain `RuntimeError`, not `SpellSpaceScopeError` | run | Low |
| M24 | In a dynamic world, a `queue` waiter at a root's end gets an internal gate error | run | Low |
| M25 | `permanent_cleanup()` on an already returned child makes a later `create_lesser_conduit()` fail | run | Low |
| M26 | `with conduit.create_spellspace()` fails on exit with "stack corruption" and no hint | run | Low |
| M27 | `ReleaseManagedSpell().cleanup()` from program code ends every release in the process while worlds live | run | Medium |

## Binding and Spellbook

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| S1 | A Book ends the logger the program handed to it, which it only borrows (D64) | run | Medium |
| S2 | Two Books handed one configuration end it for each other (D64) | run | Medium |
| S3 | `configure_aether_frame` changes the world and then raises; on default settings any disposal value it's given raises that way | run | Medium |
| S4 | Cleaning a `SpellMap` or `SpellContract` empties a list or dict that the caller handed over | run | Medium |
| S5 | A refused bind doesn't clean up the profile that it made (D57) | run | Low |
| S6 | Confirmed again: #460, #462, #465, #525, #294 | read | Medium |
| S7 | After a bind window aborts, classes waiting on what it bound are never told, and `validate_resolution()` no longer repairs them; the #209 ruling rests on that repair | run | High |
| S8 | Spells that `bind` adds in an aborted window never reach borrow-all borrowers or sharing cluster members (D92, D100) | run | High |
| S9 | A conjure that fails still settles the world, and in an automatic world the Book can't drop a spell to repair it | run | Medium |
| S10 | A spell that can't be wired to its root is only logged, and `conjure` returns | run, stand-in | Medium |
| S11 | Objects of `dict`, `list`, `set` or `tuple` subclasses are told apart by type name and items, so a second bind gives back the first | run | Medium |
| S12 | The disposal-name list is borrowed, and `clear_properties()` empties write-once settings that binds used (#440) | run | Medium |
| S13 | Bind hooks run inside the Book's window, so other threads' binds wait and are refused after 30 s | run | Medium |
| S14 | `invalidate_spell()` beside melds, and a stored override on a kept lifetime, make melds fail | run | Medium |
| S15 | Hooks don't run when an object is built as a part, and a failed activation leaves it for others (may be meant) | run | Medium |
| S16 | Hooks given as a generator are silently dropped, and `SpellBinder` changes the caller's list | run | Medium |
| S17 | Objects in a program module named like a standard one are told apart by printed form only | run | Medium |
| S18 | `scan` raises if the module gains a name while it runs | run | Low |
| S19 | Reads of a cleaned spell or ended settings raise `AttributeError`; a metadata key that `Spell` uses raises a bare `TypeError` | run | Low |
| S20 | Spell ids change under `python -O`; a class of an unreadable package can take another package's version (D82) | run | Low |
| S21 | At the Aether's end, each Book ends the configuration its world shares (D64) | run | Low |
| S22 | `contracted_spells` raises while links change (D62) | run | Low |
| S23 | A named function that captures a lambda is refused as unnamed; one that captures a function is described by it | run | Medium |
| S24 | A parameter named `cls` or `self` is never filled, and nothing says so | run | Medium |
| S25 | A `detailed` profile says every class overrides attribute access; profile helpers and a retired version's view are never cleaned | run | Low |
| S26 | `Spellbook(logger=...)` accepts something that isn't a logger, and then logs nothing | run | Low |
| S27 | `scan` raises on a marked object of an imported class | run | Low |
| S28 | A signature's text can hold a memory address, and it goes into the spell's description | run | Low |
| S29 | `bind` and `bind_inactive` run the before-bind hook before they refuse a module, a Protocol provider, a registered object and others (signed #472 says before any hook) | run | Medium |
| S30 | A bind window opened inside another checks nothing at its own end (signed #440 says each window checks what it bound) | run | Medium |
| S31 | A `disable_bind` refusal on a never-conjured Book says "after conjure" | run | Low |
| S32 | The error for an unnamed lambda tells the caller to pass `name=`, which `bind` doesn't take | run | Low |
| S33 | The agent skill's page on injection promises bind order for `list[...]`; a notch breaks it | run | Low |

## Conduits, links, borrowing and clusters

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| K1 | In a sharing cluster with a leader, a member's leave drops a shared object that nothing then closes | run | High |
| K2 | Borrowing an index can fail part way and leave the index link and part of it lent | run | Medium |
| K3 | A default cluster's join and `add_and_share_spell` swallow share errors without a word | run | Medium |
| K4 | A sharing cluster never shares between members linked after a refused join, and a refresh does nothing | run | Medium |
| K5 | A transfer with `include_dependencies` swallows errors for a dependency, which stays behind unnamed | read | Medium |
| K6 | `elect_leader` and `add_and_share_spell` accept a conduit that isn't a member (may be meant) | run | Medium |
| K7 | On an ended root, `enter_spellspace()` and the contract calls raise `AttributeError` (#436) | run | Medium |
| K8 | At a world's end, an object in a cluster's store is closed after the lender that it uses (#403 note) | run | Medium |
| K9 | `notch_spell` and index moves on a child fail with "identity must not be None" | run | Low |
| K10 | `remove_from_spell_index` leaves the moved version parked alone in an index of its own (D56) | read | Low |
| K11 | A borrow doesn't bring a part the lender gained after its last check, so a blocked part isn't refused (D99) | run | High |
| K12 | A borrow never brings a `SpellContract` provider (D99) | run | High |
| K13 | A sharing cluster takes a conduit of another world, links the two and lends across; `link()` refuses the same pair | run, confirmed | High |
| K14 | A transfer that keeps loans checks link policies only: a loan the new owner can't give fails after the move (D86) | run | Medium |
| K15 | Leaving cluster `team` also takes back what cluster `team:2` lent (D85) | run | Medium |
| K16 | A hand share that races a leave stays lent, even after the cluster is deleted (D85) | run | Medium |
| K17 | A borrow that fails can drop a stored object that was still usable, and nothing closes it (D98) | run | Medium |
| K18 | A refused borrowed class stays refused after a sever and a new borrow, until `validate_resolution()` | run | Medium |
| K19 | A load doesn't restore an index borrowed by hand: it comes back as one version and stops following (D30, D33) | run | High |
| K20 | `get_initiated_conduits()` and `get_provider_conduits()` raise while other conduits link or sever (D62) | run | Low |
| K21 | With a foreign root in a cluster with a leader, unelect, delete and the leader's leave raise `AttributeError` | run | Medium |
| K22 | `transfer_spell_ownership(include_dependencies=True)` moves direct parts after the spell, so the target closes a part before its user, and parts left behind are closed while still used | run (melder_0, #709) | High |
| K23 | A child ended by another thread while it opens a child becomes its own child: its cleanup always raises, and its objects are never closed | run, order forced | Medium |
| K24 | `cleanup_lesser_conduits()` logs its children's disposal failures and raises none (signed 2026-09-27 says they are raised together) | run | High |
| K25 | With `move_creations=False`, a parked version's object stays with the old owner and is closed when that ends (D16) | run | Medium |
| K26 | A `delete_cluster` refused while it takes back has already unelected the leader, so no cluster spell is melded until one is elected | run | Medium |
| K27 | A sharing cluster lists no later bind, and a later joiner gets no parts that `add_and_share_spell(link_dependencies=True)` gave while the cluster's setting is off | run | Low |

## Crystallizer: recording, saving, loading

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| P1 | A load builds modules without a file in name order; one that imports a later name is left out, and the load says "complete" | run | High |
| P2 | Under a named profile, the Aether's settings are saved into `default`, and a restart can lose a spell | run | High |
| P3 | After `block_spells` or a transfer, an old version's saved source becomes the newer file's text | run | High |
| P4 | A module saved with a byte-order mark is recorded with no imports or hash, and its text doesn't run; "complete" | run | High |
| P5 | One changed saved text refuses the whole load, even when the file is there, against the signed line | run | High |
| P6 | Recording switched on after a bind, or off and on again, misses what happened, without a word | run | High |
| P7 | The live copy to a database sends no class notes and no removals | run | High |
| P8 | A new profile in a running world records a later bind without its Book | run | Medium |
| P9 | When the import walk raises during a bind, the class is bound but unrecorded and may not be found by its id | run | Medium |
| P10 | A load runs every module without a file at once, also one imported only inside a method (#539) | run | Medium |
| P11 | A graft doesn't build modules without a file, and its error loses the shortfalls it points to | run | Medium |
| P12 | Saved source is read from disk when the note is made, so it can hold text that never ran | run | Medium |
| P13 | A recorded bind runs a module that was set up to load lazily (D80) | run | Medium |
| P14 | The check says "clean" for a class whose file can't be imported or that was renamed; the load leaves it out | run | Medium |
| P15 | What the import walk couldn't read reaches no report | run | Medium |
| P16 | An automatic checkpoint is made only on a change after the interval, so a quiet world is never saved | run | Medium |
| P17 | A failed load leaves recording on; settings of failed starts and the walk's caches are never cleaned (D57, D64) | run | Medium |
| P18 | The bootstrap loads a truncated old save chain that the record itself calls not restorable | read | Medium |
| P19 | A malformed research record makes the load check raise `TypeError` instead of reporting a blocker | run | Low |
| P20 | A caller can change the configuration's type schema, and the change is accepted | run | Low |
| P21 | Module dependencies are never recorded, and a cleaned module keeps its names that start with `_` | run | Low |
| P22 | `describe_last_load` has no public way to it, and `with_preflight_gate` does nothing | read | Low |
| P23 | Already ticketed: #301, #520, #556, #630, #219, #567 | read | Medium |
| P24 | An automatic checkpoint inside a notch holds both versions parked: the next start says "complete" and the spell is gone | run | High |
| P25 | In a parallel load (the default), Spellbooks whose agent modules share one run it twice or lose a class; "complete" | run | High |
| P26 | A world holding one broken spell can't be loaded at all, so the healthy classes don't come back either | run | High |
| P27 | A class from a program file that imports an agent module isn't restored in a new process, or binds against other code | run | High |
| P28 | An automatic checkpoint can be taken during a load or shutdown; with automatic flush the next start lacks part of it | run | High |
| P29 | In the SQLite store, one profile's formation replaces another's of the same name | run | High |
| P30 | A stray `.json` file in a profile folder gets a fresh checkpoint deleted, and the reload raises `KeyError` | run | High |
| P31 | Deleting a profile or replacing the store while another thread binds makes the bind raise after it's made (D62) | run | Medium |
| P32 | A slow checkpoint upload stalls other threads' binds, with no time limit | run | Medium |
| P33 | Attaching one store configuration twice makes every later recorded change raise | run | Medium |
| P34 | An agent module that raises during a load stays half-run; a failed load leaves modules and a Nexus behind | run | Medium |
| P35 | An agent module importing a deleted program file doesn't get the kept copy; a copy replaces a file that only moved | run | Medium |
| P36 | A graft refused part way leaves the earlier versions bound and returns no report | run | Medium |
| P37 | A restored saved conduit comes back without links, loans, cluster or rooms; two report rows claim otherwise | run | Medium |
| P38 | The limit of 100 checkpoints in memory counts all profiles together and can drop a newer one | run | Medium |
| P39 | Settings that were only frozen are recorded as Nexus on, so a load switches Nexus on in a program that never did | run | Medium |
| P40 | `cleanup()` on the Crystallizer breaks later binds; binds replay in id order; agent tracebacks show no source | run | Low |
| P41 | Reads hand out the record's own data; `delete_formation(include_remote=True)` with no store deletes, then raises | run | Low |
| P42 | A checkpoint taken while the Aether ends a recorded world holds only part of it | run | Medium |

## MutationResearch

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| R1 | Winding a set back past a staged parent isn't refused, and then every new bind in a dynamic world raises | run | High |
| R2 | In that case the way out that the error names also fails (D78) | run | High |
| R3 | A read that meets a wind back or a load raises an internal error, and a bind beside a load raises "no record" (D62) | run | Medium |
| R4 | A source file with a byte-order mark fails part reads and synthesis as "does not parse" | run | Medium |
| R5 | When handing a change to the Crystallizer fails, the version stays filed and the parents are staged again | run, injected | Medium |
| R6 | Synthesis splices the edited file, and the result names no origin | run | Medium |
| R7 | A program holding a set can write history and clear a lane's anchor without either being recorded | read | Low |
| R8 | Activating research settings alone records research as on, and a load switches it on | run | Medium |
| R9 | With default settings the structural and parts comparisons call different code identical; with source saved they still miss some changes | run | Medium |
| R10 | A preview lists the other modules as removed, and part view and part diff can pick different modules for one name | run | Medium |
| R11 | A slow record-stream handler holds every dynamic bind of a new version in the process | run | Medium |
| R12 | A bind that meets a set being replaced can stop halfway: the spell is in the Book but unknown to its world | run | Medium |
| R13 | A set without the lane "default" is accepted, and then new binds raise | run | Medium |
| R14 | With changes streamed, each noted bind describes the whole history | run | Low |
| R15 | A wind back to an address that isn't kept raises, and still drops the oldest of the 64 kept states | run | Low |

## Nexus: rooms, commands and rules

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| N1 | A script in a room and a waiting check can stop each other for good (#593) | run | High |
| N2 | A link made while another agent uses the room makes its commands and reads raise "already been cleaned" | run | Medium |
| N3 | A link that fails while its rules are built stays half done, and after a linked world ends the room can't refresh | run | Medium |
| N4 | A rule that doesn't fit is accepted while no room is open, and then no room can link the world | run | Medium |
| N5 | One call of Nexus's keeper of worlds hands out the world itself (D44) | read | Medium |
| N6 | `Nexus.cleanup` waits past its time limit for a running script or command, which may then raise "already cleaned" (#274) | run | Medium |
| N7 | `research_diff` of two compositions fails in a capability room | run | Medium |
| N8 | Ending a room cleans up a logger that the program lent it (D57) | run | Medium |
| N9 | In `indexed` mode, a world that Nexus made outlives its last room (D79) | run | Medium |
| N10 | Ending a made world's first conduit strands the world | run | Medium |
| N11 | A typed rules builder from a finished change writes into a later draft; a stale commit installs, then raises | run | Medium |
| N12 | A rules change that can't compile raises but is stored; open rooms keep the old rules, and no new room links | run | Medium |
| N13 | Half of the rule sets made by each copy are never ended, and a preset stays for each new world (D57, D64) | run | Medium |
| N14 | Hooks around commands misfire when two agents share a room (#285) | read | Medium |
| N15 | After a refused commit, the kept draft can't change its set or layer, and the error doesn't say to discard it | run | Low |
| N16 | `get_frame_acl_version()` stays "0.0.1" after changes | run | Low |
| N17 | A program that ends the builder it was given can't change that world's rules until the world ends | run | Low |
| N18 | Under `safe` with the layer, a room is told that `enable_imports` is allowed while imports are off | run | Low |
| N19 | A listener's error on the `binding_collected` event is dropped without a word | run | Low |
| N20 | The codegen engine's cleanup ends only its monitor; event and memory records have no cleanup (D57, D64) | run | Low |
| N21 | The `describe_spell_status_` commands are only in static rooms (D52, #428) | read | Low |
| N22 | Listing calls raise when an item goes during the call, against the signed #428 line | run | Medium |
| N23 | Reads beside a room refresh or a new link raise, some with `AttributeError` instead of the retry error (#274) | run | Medium |
| N24 | In a static room, one broken spell that takes a spell-space object makes every one-world read raise | run | Medium |
| N25 | Under the `precision` layer, one spell bound without the `detailed` profile blocks every later link and rules change | run | Medium |
| N26 | While a script runs, another agent's validate or publish holds the command lock, so other commands wait | run | Medium |
| N27 | `Nexus().activate` installs settings before checking them; then teardown fails and no new world can be built | run | Medium |
| N28 | Ended and returned child scopes stay listed, with stale state | run | Low |
| N29 | Some view reads raise or misname: source of an unrecorded spell, a hidden spell's explain, empty sections | run | Low |
| N30 | A static room counts spells it doesn't list, and its viewer describes 3 of about 150 methods | run | Low |
| N31 | A naming rule must match exactly one spell, so group rules can't be written | run | Low |
| N32 | Agent texts tell agents to call `Nexus().enable()`, which doesn't exist | read | Low |
| N33 | The command classes keep an ended Aether (D64) | run | Low |
| N34 | A detailed spell's profile read that meets its removal raises `AttributeError` or `RuntimeError` (#594) | run | Medium |
| N35 | A refused link of `default` leaves an empty world behind | run | Low |

## Utilities and shipped documents

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| U1 | `ProtocolCrafter`: removing a protocol also deletes the constants, functions and decorators after it | run | High |
| U2 | Crafting from source gets some annotations wrong, and an int enum default gives code that doesn't parse | run | Medium |
| U3 | Adding or removing a protocol rewrites the whole file, changing line endings and blank runs inside strings | run | Medium |
| U4 | Two worlds whose names differ only in case (Windows), or meet at an underscore, share one saved plan file | run | Medium |
| U5 | `stream()` on a section of a shipped document returns one line of the next one | run | Low |
| U6 | A line over the character budget is split, although its description says it comes whole | run | Low |
| U7 | A nested class can be described with a same-named top-level class's members (internal import only) | run | Low |
| U8 | Weak list hooks can be lost or run twice; a weak set can hold one object twice; the fast switch's second cleanup raises | run | Low |
| U9 | The managed spells guide says an `override` always builds a new object; one that reaches only a part does nothing while an object is idle (M6) | run | Low |

## Faults somebody could use

| # | What goes wrong | Known | Weight |
| --- | --- | --- | --- |
| F1 | A child scope ended while another thread builds in it: the next user of the pooled child receives that object | run, confirmed | High |
| F2 | A managed spell space ended from another thread is lent to two requests at once, and one receives the other's object | run, confirmed | High |
| F3 | A checkpoint from an external store writes, and can delete, files outside the data folder: its names are used as paths | run | High |
| F4 | Formation names are checked only at save and profile names never; a name with a separator loses the save | run | Medium |
| F5 | A module made in a room runs with all of Python's built-ins after a save and a load (to keep the limits: D103) | run | High |
| F6 | A network path spelled `\??\UNC\...` passes the saved-path rule, so a load or a check contacts the share | run | Medium |
| F7 | Checking a saved record can run code of the program that checks it | run | High |
| F8 | Adopting a record's recorder settings opens its folders, and lets later checks open them too | run | Medium |
| F9 | A recorded world setting for the cache folder is applied as it stands | read | Medium |
| F10 | A world's cache setting with `..` or a leading slash leads outside Melder's cache folder | run | Medium |
| F11 | With no home folder on Windows, Melder's folders land at the drive root, where other users can create them | run | Medium |
| F12 | The cache folder is trusted like code: what lies there is loaded, and a damaged file is used | run | Medium |
| F13 | A package shell's source is built from the module name, unescaped | read | Low |
| F15 | Under `safe`, `hybrid` and `precision`, room code can import any module | run | High |
| F16 | Room code gets out of the room's built-ins through frame attributes | run | High |
| F17 | `match` class patterns read dunder attributes in a room | run | Medium |
| F18 | `help` in a room imports modules by name and takes over the program's standard input | run | Medium |
| F19 | Room code reaches the codegen engine, past the command gate, hooks and records | run | High |
| F20 | Publishing from a room can replace the program's own names, also a module not yet imported (D42) | run | High |
| F21 | Two rooms publishing one name both report success, and a failed publish can remove the other's parent package | run | Medium |
| F22 | With imports turned off, an allow of `__import__` opens every import | run | High |
| F23 | Code in a room can stop later rule changes from reaching that room and the other rooms of its world | run | High |
| F24 | A rule by class name lets go of a spell after a notch, and an allow by name can open another spell | run | Medium |
| F25 | A rule written while a draft is committed lands in the installed set unchecked | run | Medium |
| F26 | A composed profile's view rules go to the world level and drop the draft's own, so a hidden spell shows | run | Medium |
| F27 | Editing the returned rule set, then refreshing, turned imports on under `safe` | run | Medium |
| F28 | A room built by hand gets past the creation switch and the creation token | run | Medium |
| F29 | The denied worlds list doesn't apply to a world Nexus made, and a static room gets its root without linking | run | Medium |
| F30 | A public call drops a live world's rules and records | run | Medium |
| F31 | Two rule changes at once reopen a room's door while one is still applying | run, delay injected | Medium |
| F32 | A room's access rules are in no checkpoint, so a load gives `safe` rules | read | Medium |
| F33 | A rule change doesn't reach a function kept from an earlier run, and the ban on nested runs covers one name | run | Medium |
| F34 | `exit()` in a `safe` room closes the program's standard input and raises into it | run | Medium |
| F35 | A room can change research lanes that hold another world's work | run | High |
| F36 | A live spell from a room does what the room's commands don't offer | run | Medium |
| F37 | A spell that a view rule hides is reached, and built, through a shown spell's description | run | High |
| F38 | A held helper, or an old room on a world made again, keeps showing under the old rules | run | Medium |
| F39 | Room code can end the room's viewer, and reaches the Rift through it | run | Medium |
| F40 | The details of an existing object show its `repr`, secrets included, under the default rules | run | Medium |
| F41 | A view hands out the program's own classes, from which a caller can build objects | run | High |
| F42 | A reader can clean an object that a view hands out and break a spell that isn't built yet | run | Medium |
| F43 | A view's research read names worlds that the room isn't linked to | run | Medium |
| F44 | Hidden and closed conduits are still named in a world's description | run | Low |
| F45 | A room viewer's description of itself carries Melder's full path on the machine | run | Low |
| F46 | Rules changed while Nexus is off never reach open rooms, and a rule change reopens a gate closed by hand | run | Medium |
| F47 | A comparison can call a changed function identical, or a real change a newline difference | run | High |
| F48 | A source view reads whatever file a module named at bind time, of any kind | run | Medium |
| F49 | Part reads and synthesis count lines two ways, so text inside a comment can become running code | run | High |
| F50 | A cluster strip or share that isn't admitted in time is skipped, and the call returns as if done | run | Medium |
| F51 | What a profile publishes to a room holds live objects of the program, default values of helpers included | run | Medium |
| F52 | A meld still building when its spell space's block ends files its object for the space's next user | run | High |
| F53 | A child returned while another thread is in one of its spaces gets that thread's objects into its next use | run | High |
| F54 | A kept reference to a left spell space works in the space's next use, and its `cleanup()` ends that scope | run | High |
| F55 | A comparison answers "identical" for two versions whose files weren't recorded, though it compared nothing | run | Medium |
| F56 | A codegen run is judged only by the code rules of the world it names, so a room linked to several worlds has the limits of the loosest one | run | High |
