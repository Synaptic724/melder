# Bugs found by reading the whole code base (#663)

**Status:** growing. In so far: the first drafting round and 12 of the 34 readers. None is checked a second time yet;
that pass runs when all readers are in.

**How to read it.** Each bug stands once. **Run** means a script reproduced it; **read** means it follows from the
code. **Weight** is the architect's rough rating: **High** is a wrong result, lost data or a broken signed promise in
normal use; **Medium** needs an unusual order, setting or threads; **Low** is a leftover or an edge. Faults that
somebody could use aren't listed here. They're held privately until repaired.

## Worlds, the Aether and settings

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| A1 | `find_frame(name).cleanup()` and `Aether().cleanup()` raise no disposal failure; with logging off nothing is seen | run | | High |
| A2 | A world ended on one thread while another ends the Aether: one returns early, the other gets "Crystallizer has already been cleaned" | run | | Medium |
| A3 | One service's failing cleanup leaves the services after it running, and the next Aether hands out the old ones | run | | Medium |
| A4 | A world created, or a thread waiting for a change, while the Aether is cleaned up fails with an internal `AttributeError` | run | | Medium |
| A5 | A wait limit of not-a-number is accepted, and a conjure then cleans up the world's own settings; infinity waits forever | run | | Medium |
| A6 | A dynamic and a plain first conjure of one new world at once can fail the dynamic one (D3) | run, gap widened | | Medium |
| A7 | The conduit cloud's public `cleanup()` runs on a live world; after it no new root or named child can be made | run | | Medium |
| A8 | After a world ends, an unconjured Book and held control objects fail with internal errors | run | | Low |
| A9 | `StorageFolderError` is raised by two public saves but isn't on the package root | read | | Low |
| A10 | `pip` is still required | read | #407 | Low |

## Changes, checks and settings that refuse changes

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| B1 | A bind that lands while a class is being checked is lost: the class counts as valid, its melds raise until another change, and `validate_resolution()` doesn't repair it (D35, D62) | run, order forced | | High |
| B2 | A meld is refused as broken when nothing is, when a late bind of something it takes lands at that moment (D62) | run, 44 of 1,000 | | High |
| B3 | Each conjured root leaves a revalidation hook until its world ends, so ended Books stay in memory (D57, D64) | run | | High |
| B4 | `disable_all_transactions_after_conjure` lets notch, index moves, `set_new_policy`, block calls, `validate_resolution()` and `upgrade_to_normal` through | run | | High |
| B5 | An index move or a transfer doesn't pause running melds; a meld beside a transfer can build a second `unique` that nothing ends (D16, D62) | run | #410 | High |
| B6 | A `SpellMap` with an `override` on a definition-only class raises instead of reporting: conjure raises a phase error, a late bind stays unmarked, a notch is undone (D5, D13, D14, D25) | run | | Medium |
| B7 | After a notch, a `SpellMap(X)` default says nothing is bound, though `meld(X)` gets the new version | run | | Medium |
| B8 | With `profile="detailed"`, `bind` runs the class's descriptors, and one that raises fails the bind | run | | Medium |
| B9 | A check waits for a meld inside a class for up to 30 seconds, not the one second of D18 | read | | Medium |
| B10 | A call that joins its own window claims nothing more, so a joined link window misses a third conduit (D23) | run | | Medium |
| B11 | A link or a notch inside a Book's own bind window times out on itself | run | | Medium |
| B12 | A notch holds new melds of other spells on the roots that it seals while it runs (D17) | run | | Medium |
| B13 | `disable_linking=True` doesn't stop a share-everything cluster linking its members, and refuses `sever_link()` | run | | Medium |
| B14 | Finished changes and windows are never cleaned up, and records of ended Books and conduits stay until the world ends (D57, D64) | run | | Medium |
| B15 | A borrow that commits can still raise afterwards, without saying that the loan stands | read | | Medium |
| B16 | Information checks run at once from several threads can count too low | run | | Low |
| B17 | `spell.validated` is True while `validation_result_phase4` is None, which the property says means "not checked" | run | | Low |
| B18 | Another thread can leave, commit or fail an open change; Melder's own calls don't | run | | Low |
| B19 | Replaced build plans and a run's stop signal are let go without their cleanup (D57) | read | | Low |

## Meld, lifetimes and managed objects

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| M1 | With `generalized_singleton_specialization_enabled` (off by default): after `purge` of a `unique`, a class melded before keeps handing out the disposed object | run | | High |
| M2 | Same setting: below a class melded once, an unfilled `SpellContract` or a `SpellMap` nobody provides is passed to the constructor as its value, and the meld succeeds (D83) | run | | High |
| M3 | A meld that fails after the taker of a managed lease was built doesn't give the lease back; a pool of one stays used up | run | | High |
| M4 | A managed object built with an `override` and given back keeps parts owned by the scope that built it, so a later holder can get closed parts | run | | High |
| M5 | A missing input or unfilled `SpellContract` can be refused after other parts were already built (D83) | run | | Medium |
| M6 | An `override` for a `many` object inside a shared object that already exists, or an idle pooled one, is ignored without a word | run | | Medium |
| M7 | A position and a name for one parameter: a class with dependencies silently drops the named value, one without raises `TypeError` | run | | Medium |
| M8 | A child or spell space that goes back to its pool keeps an object passed as `spell=` (D64) | run | | Medium |
| M9 | Ctrl+C in a disposal method leaves the other objects open, and a second `cleanup()` does nothing (D57) | run | | Medium |
| M10 | A first build of more than about 1,000 linked shared objects raises `RecursionError` | run | #574 | Medium |
| M11 | A constructor's error comes out bare for a class without dependencies, and as `MeldExecutionError` otherwise | run | | Low |
| M12 | Confirmed again: two stored-object promises | read | #469, #470 | Medium |

## Binding and Spellbook (readers still out)

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| S1 | A Book ends the logger that the program handed to it, which it only borrows (D64) | run | | Medium |
| S2 | Two Books handed one configuration end it for each other, and the other then fails at its next bind (D64) | run | | Medium |
| S3 | `configure_aether_frame` changes the world and then raises | read | | Medium |
| S4 | Cleaning a `SpellMap` or `SpellContract` empties a list or dict that the caller handed over | run | | Medium |
| S5 | A refused bind doesn't clean up the profile that it made (D57) | run | | Low |
| S6 | Confirmed again: disposal names never used, look-alike objects count as one, index methods that change only the index, packages installed while running | read | #460, #462, #465, #525, #294 | Medium |

## Conduits, links and clusters (readers still out)

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| K1 | In a sharing cluster with a leader, a member's leave drops a shared object from the cluster's store, and nothing closes it | run | | High |
| K2 | Borrowing an index can fail part way and leave the index link and part of it lent | run | | Medium |
| K3 | A default cluster's join and `add_and_share_spell` swallow share errors without a word | run | | Medium |
| K4 | A sharing cluster never shares between two members linked after a refused join, and a refresh does nothing | run | | Medium |
| K5 | A transfer with `include_dependencies` swallows every error for a dependency, which stays behind unnamed | read | | Medium |
| K6 | `elect_leader` and `add_and_share_spell` accept a conduit that isn't a member (may be meant; also asked as a question) | run | | Medium |
| K7 | On an ended root, `enter_spellspace()` and the contract calls raise `AttributeError` | run | #436 | Medium |
| K8 | At a world's end, an object in a cluster's store is closed after the lender that it uses | run | #403 note | Medium |
| K9 | `notch_spell` and the index moves on a child fail with "identity must not be None" | run | | Low |
| K10 | `remove_from_spell_index` leaves the moved version parked alone in an index of its own (D56) | read | | Low |

## Crystallizer: recording, saving, loading

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| P1 | A load builds modules without a file in name order; one that imports a later name is left out, the load says "complete", and the half-run module stays loaded | run | | High |
| P2 | Under a named profile, the Aether's settings are saved into `default`: a per-world id setting restarts with a spell missing, and the load says "complete" | run | | High |
| P3 | After `block_spells`, and by reading after a transfer, an old version's saved source becomes the newer file's text, so bringing back the old version brings back the wrong code | run | | High |
| P4 | A module saved with a byte-order mark is recorded with no imports or hash, and its saved text doesn't run; the load says "complete" | run | | High |
| P5 | One changed saved text refuses the whole load, even when the file is there, against the signed line | run | | High |
| P6 | Recording switched on after a bind, or off and on again, misses what happened, without a word | run | | High |
| P7 | The live copy to a database sends no class notes and no removals | run | | High |
| P8 | A new profile in a running world starts empty: a later bind records the class but not its Book | run | | Medium |
| P9 | When the import walk raises during a bind, the class stays bound but unrecorded, and after a late bind it can't be found by its id | run | | Medium |
| P10 | A load runs every module without a file at once, also one that is imported only inside a method (#539) | run | | Medium |
| P11 | A graft doesn't build modules without a file, and its error points to shortfalls that are lost with it | run | | Medium |
| P12 | The saved source is read from disk when the note is made, so it can hold text that never ran | run | | Medium |
| P13 | A recorded bind runs a module that was set up to load lazily (D80) | run | | Medium |
| P14 | The check says "clean" for a class whose file is there but can't be imported, or that was renamed; the load then leaves it out | run | | Medium |
| P15 | What the import walk couldn't read reaches no report | run | | Medium |
| P16 | An automatic checkpoint is made only on a change after the interval, so a quiet world is never saved | run | | Medium |
| P17 | A failed load leaves recording on; settings of failed starts and the walk's caches are never cleaned (D57, D64) | run | | Medium |
| P18 | The bootstrap loads a truncated old save chain that the record itself calls not restorable | read | | Medium |
| P19 | A malformed research record makes the load check raise `TypeError` instead of reporting a blocker | run | | Low |
| P20 | A caller can change the configuration's type schema, and the change is accepted | run | | Low |
| P21 | Module dependencies are never recorded, and a cleaned module keeps its names that start with `_` | run | | Low |
| P22 | `describe_last_load` has no public way to it, and `with_preflight_gate` does nothing | read | | Low |
| P23 | Already ticketed: failed uploads only counted; failed load keeps settings; old ids in histories; a left-out version isn't in later saves; a parked version alone; a cached function | | #301, #520, #556, #630, #219, #567 | Medium |

## MutationResearch (one reader still out)

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| R1 | Winding a set back past a staged parent isn't refused, and then every new bind in a dynamic world raises until `clear_staged_ancestry()` | run | | High |
| R2 | In that case the way out that the error names also fails (D78) | run | | High |
| R3 | Reading where a version is during a wind back can raise `KeyError` or `AttributeError` | run | | Medium |
| R4 | A source file with a byte-order mark fails part reads and synthesis as "does not parse" | run | | Medium |
| R5 | When handing a change to the Crystallizer fails, the version stays filed and the staged parents are staged again | run, failure injected | | Medium |
| R6 | Synthesis splices the edited file, and the result names no origin | run | | Medium |
| R7 | A program holding a set can write history and clear a lane's anchor without either being recorded as that change | read | | Low |

## Nexus: rooms, commands and rules

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| N1 | A script in a room and a waiting check can stop each other for good | run | #593 | High |
| N2 | A link made while another agent uses the room makes its commands and reads raise "already been cleaned" | run | | Medium |
| N3 | A link that fails while its rules are built stays half done: listed, counted and unreadable | run | | Medium |
| N4 | A rule that doesn't fit the world is accepted while no room is open, and then no room can link the world | run | | Medium |
| N5 | One call of Nexus's keeper of worlds hands out the world itself (D44) | read | | Medium |
| N6 | `Nexus.cleanup` waits for a running script past its time limit | run | #274 | Medium |
| N7 | `research_diff` of two compositions fails in a capability room | run | | Medium |
| N8 | Ending a room cleans up a logger that the program lent it (D57) | run | | Medium |
| N9 | In `indexed` mode, a world that Nexus made outlives its last room (D79) | run | | Medium |
| N10 | Ending a made world's first conduit strands the world | run | | Medium |
| N11 | A typed rules builder from a finished change writes into a later draft, and commits or discards any open draft; a stale commit installs, then raises | run | | Medium |
| N12 | When a world's rules can't be compiled during a commit, a bare error comes out while the change is in force | run | | Medium |
| N13 | Half of the rule sets made by each copy are never ended, and a preset stays behind for each new world (D57, D64) | run | | Medium |
| N14 | Hooks around commands misfire when two agents share a room | read | #285 | Medium |
| N15 | After a refused commit, the kept draft can't change its set or layer, and the error doesn't say to discard it | run | | Low |
| N16 | `get_frame_acl_version()` stays "0.0.1" after changes | run | | Low |
| N17 | A program that ends the builder it was given can't change that world's rules until the world ends | run | | Low |
| N18 | Under `safe` with the layer, a room is told that `enable_imports` is allowed while imports are off | run | | Low |
| N19 | A listener's error on the `binding_collected` event is dropped without a word | run | | Low |
| N20 | The codegen engine's cleanup ends only its monitor, and event and memory records have no cleanup (D57, D64) | run | | Low |
| N21 | The `describe_spell_status_` commands are only in static rooms, though a capability room is to have them too (D52) | read | #428 | Low |

## Utilities and shipped documents

| # | What goes wrong | Known | Ticket | Weight |
| --- | --- | --- | --- | --- |
| U1 | `ProtocolCrafter`: removing a protocol also deletes the constants, functions and decorators after it; an indented match takes the rest of the class | run | | High |
| U2 | Crafting from source gets some annotations wrong, and an int enum default gives code that doesn't parse | run | | Medium |
| U3 | Adding or removing a protocol rewrites the whole file: Windows line endings, and blank runs shrink even inside strings | run | | Medium |
| U4 | Two worlds whose names differ only in case (Windows), or meet at an underscore, share one saved plan file and never start warm | run | | Medium |
| U5 | `stream()` on a section of a shipped document returns one line of the next one | run | | Low |
| U6 | A line over the character budget is split, although its description says it comes whole | run | | Low |
