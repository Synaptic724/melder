<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_architecture_design.md: the whole system

It only says what the owner has signed off, and what is built. Worked in so far: where Melder stores things. The
draft for the rest is `architecture_design_patch.md`, in `system_docs/patches/active/466_sort_the_design_docs/`.

**Signed off:** where Melder stores things, by the owner on 2026-12-28 (#488), and what a checkpoint holds, on
2026-12-29 (#512), and what a load does over a live world, the same day (#499). Built in Melder 0.2.8359.

## Main parts

- **Storage Folders** says where everything that Melder stores lies. It uses nothing else of Melder, so code that
  runs at import can use it. Each part keeps its own saving, loading and cleanup.
- The other parts have no entry here yet.

## Who may use what

Every part that saves or loads asks Storage Folders for its folder, for both. No part works out a folder itself.

## What holds everywhere

### Where Melder stores things

**No program has an ID** (D67)
- No program claims anything, and none is refused because another one runs.
- What a program saves lies under its profile, which it can name today. Unnamed, it's `default`.
- Programs that share a profile share its folder and its checkpoint limit, and a formation saved under a name
  replaces one of that name. Laying programs out over profiles is the user's job.
- All projects of a user share the profiles, `default` among them. A start under a named profile works.
- A start that loads the newest checkpoint of a shared profile gets the newest save of any
  program in it. When it can't build that, it stops with an error that says to name a profile or to set
  `MELDER_HOME`.
- A class from the file that was started is built again when a program of that file name runs, and the class is
  there. Where there is no file, as in a notebook, the class name alone counts. Otherwise the load names both
  programs, says to name a profile or to set `MELDER_HOME`, and builds nothing (D76, D77).
- A worker process counts as the program that started it.

**The folders**
- Melder writes nothing inside its installed package (D66).

| System | Can be made again | Saved by people |
| --- | --- | --- |
| Linux | `melder` under `$XDG_CACHE_HOME`, or `~/.cache` | `melder` under `$XDG_DATA_HOME`, or `~/.local/share` |
| macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
| Windows | `%LOCALAPPDATA%\melder\Cache` | `%LOCALAPPDATA%\melder\Data` |

- One environment variable, `MELDER_HOME`, holds one absolute path and moves both.
- **The cache** (D66): a folder for each version of Melder, and in it one for each installed copy, named by a short
  hash of the folder that the package is installed in.
- **What people saved:** in the data folder, one folder for all versions of Melder, with a folder for each profile.
  So an upgrade, a new environment or a moved project still finds it.
- A program can also set the folder on the Aether's configuration, before its first world. What's written while
  `melder` is imported follows `MELDER_HOME` only.
- A relative `MELDER_HOME` lets the import go on without its cache. The first world raises, and names it.
- A world's own setting for a cache folder names a folder inside Melder's cache folder.
- While a world exists, both folders stay where they are.
- `Aether().storage_folders` shows both folders, and `AetherConfiguration.with_melder_home(path)` is the
  configuration's setting for them.

**What can be made again**
- A version that finds no folder of its own makes it, and deletes the folders of older versions (D66). It never
  deletes a newer one. Two processes may do this at once, and neither fails. What can't be deleted is left for
  the next time.
- Several processes may write the same build plan file. Each writes it whole, at the end of a conjure or a meld, so
  the last one wins. What the file loses is built again (*recovered*; read, not run).
- Anything there may be deleted at any time, also while a program runs. Melder makes it again.
- A program that still runs an older version loses its caches when a newer version first runs on the
  machine, and makes them again.
- There are at most 100 saved build plans in a folder. The one saved longest ago goes first (#509).

**What people saved**
- Melder moves and converts nothing that was saved (D69). A load refuses a format version that it can't read, as
  it does today.
- A new version of Melder deletes nothing that was saved.
- Only a call made for it deletes a checkpoint or a formation, and the limit that checkpoints have already.
- **Each checkpoint holds the whole world** (D70), and a load needs no other file. Checkpoints of older versions
  hold only what changed, and load as before, with those before them in their line.
- The limit, or a deleted file, takes only that one checkpoint.
- What two checkpoints share in memory has one owner, and ending one checkpoint leaves it whole for the others.

**When a folder can't be written**
- The caches are skipped, and Melder runs on (*recovered*).
- Saving a checkpoint or a formation raises, and names the folder and `MELDER_HOME`.
- An automatic checkpoint that can't be written doesn't fail the change that set it off. The failure is logged.
  Melder's logging is off by default, so only a program that switched it on sees it.

**Also**
- Melder needs no other package, so it works these folders out itself (D49, D66).
- The loader at import closes every file that it opens (D64). Today it leaves each bundle that it reads to Python
  (#506, part of this refactor by the owner, 2026-12-28).
- **Cleanup** (D57, D64): on disk, the version folders are removed by the new place, the build plans above the limit
  by Spellbook's cache, and checkpoints and formations by the Crystallizer.

### Loading what was saved

A load never builds over something that is there. When anything that it brings is taken (a frame, conduit or
cluster of that name, a bound class or address, a module with other code), or it brings a Nexus or a
MutationResearch and one is active, it refuses, names each of them, and builds nothing. What is free loads, also
a saved conduit into a live frame. A load that fails takes back all that it has built, and ends nothing else.
(D73)

*Not kept today:* when a program has given the Aether no settings, the saved ones stay after a failed load
(#520).

## Methods and structure

As `hld.md`, section 4, "Architecture and methods" (D59, D61, D63). No exceptions.

## Open questions

What the owner and the team still have to work out, sorted by part (the owner, 2026-12-25). Until a question is
answered, everything stays as it is today. Its answer then goes into the design patch of the part, and the question
goes. The owner answers them, unless it says something else. A number after "canvas" is from the canvas of that
part.

### Open questions: the whole

They stand on #398 in full, under "Next questions".

1. **When the Crystallizer or Nexus can't hear of a change, does the call raise all the same?** For research it
   does, at its end (D78). *Proposed:* the same for them. The error says what is bound, and which service
   doesn't have it.
2. **How far does "nothing changes in an automatic world" reach?** *Proposed:* to each Spellbook. The world itself
   can still gain and lose whole roots.
3. **From when on can people count on what is public?** *Proposed:* from 0.5 on, as in the roadmap.
4. **Does a load that fails halfway leave a half-built world for agents to repair?** That was wanted on 2026-07-29.
5. **Which service may call which, and what may one agent change for all the others in a process?** (#315, #317,
   #319, #321) That is a talk of its own.
6. **What may an agent see and do in a room, and what holds it back?** (#338, #344, #345) That is a talk of its own.
7. **What does a change mark for a recheck, and how far does a check reach?** (#392, #385, #386, #387, #410) The
   owner takes this up after the design docs.

### Open questions: SpellCompiler

1. A class with both `__new__` and `__init__`: only `__new__` counts. Was that meant?
2. A shape that Melder doesn't read, such as `Sequence[Handler]` or two types in a union: nobody is told, and the
   meld fails with Python's own error. Should conjure say it?
3. With #390 repaired, a subclass can no longer redirect what its base asks for by giving that name to something
   else. That works today when the annotations are text. It has to stand in the release note.

### Open questions: Binding Pipeline

1. **What do people and agents want to do with objects that exist already?** The owner wants that worked out first
   (2026-12-25). Somebody who has ten of them, and wants to meld them, should have a way to do that. Today, that
   works under ten names, as long as their data differs. The next two points are parts of it, and so is the purge
   under Creations. What was thought about it before stands on #214.
2. **Does Melder still know a thing once it has changed?** (canvas 10, #409) The data of a living object changes
   after its bind, or a value in a class that is bound. Today, Melder then doesn't know it any more.
   `check_if_bound` says no, `ensure_bound` raises, and under another name the same object becomes a second spell.
   *Proposed:* whoever asks with an object is asked first whether this very object is bound, and only then by its
   data. Its id stays the one from its bind. Parked with question 3 by the owner on 2026-12-28 (#462).
3. **What tells two objects apart that look alike, such as two queues?** (canvas 7, #462) *Proposed:* for an object
   that exists already, the name under which it's bound joins its id. A class and a function keep their code as
   their id. It makes an exception from D6, by which the way something is bound isn't part of the id. Parked by the
   owner on 2026-12-28: not decided (#462).
4. **Does somebody have to hand over the index to stage or notch a version?** (#465) The index is there in any case.
   *Proposed:* no. The version that somebody names knows its index, and the spellframe and the binding name lead to
   it, too (D10). It stays as an argument that can be left out.
5. **Do comments and docstrings count for the id?** On 2026-12-25, the owner said that they should be in it, too. On
   2026-10-18, it was decided that they aren't. *Proposed:* they stay out, because a corrected typing error would
   make a new spell, and comments aren't there any more once Python has loaded the code.
6. **What are `add_to_spell_index` and `remove_from_spell_index` for?** (D10, D56) The owner wants the life cycle of
   a version and its index understood first (2026-12-25). The canvas has it as a table. A version can't go to the
   index of another spell any more, and it can't be alone in one without being active. *Proposed:* both calls go.
   Whoever wants a version somewhere else cleans it up, and binds it there, as a spell of its own or with
   `bind_inactive`.

### Open questions: Spellbook

1. **May somebody end a Book while its root still lives?** (canvas 1) *Proposed:* no. It's refused, and the error
   names the end of the root, which ends both. A Book that hasn't conjured can be ended as today.
   Kept for later by the owner (2026-12-28).
2. **How does a spell that is in use get another permission?** (canvas 11) *Proposed:* like every other setting of a
   binding: somebody cleans it up, and binds it again. After the bind, its fields can only be read. That must not
   touch what a warm meld reads (D18).
3. **Does the setting `disposal` go?** (canvas 3 and 15) It does nothing today. *Proposed:* yes, and so do the two
   arguments of `configure_aether_frame`. The names of the methods say everything, and no reason for the switch was
   found. It's a breaking change, so it goes with question 3 on #398, from when on people can count on what is
   public.
4. **Does `with book:` go?** (canvas 8) Today, it only holds a lock. *Proposed:* yes, because everybody expects
   something else from it. `with book.conjure() as root:` does that.

5. **What does a lookup that finds nothing do, in the whole library?** (canvas 6) Of the Book's seven, four give
   back `None` and three raise. Kept for later by the owner (2026-12-28).

### Open questions: Conduit

1. Canvas 1: somebody uses a child conduit through an old reference. *Proposed:* as long as it lies in its pool, it
   refuses, like a spell space. That can be done without adding anything to a warm meld, and what it costs the
   return has to be measured first. Once somebody else has the conduit, nobody can tell an old reference from a new
   one, so the guide says that a scope isn't used after its end.
2. Canvas 5: which calls open their own window? *Proposed:* all of them. Whoever wants several changes in one opens
   the window, as today.
3. Canvas 10: the faster shape of `meld`. *Proposed:* together with the question from when on people can count on
   what is public (question 3 on #398), because it changes a public call.
4. #381: one class for both kinds of world, or two.

### Open questions: ConduitWard

1. Canvas 1: what does `read` stop? *Proposed:* the borrower gets an object that is there, and is refused before a
   new one would be built. A warm meld may not get slower for it (D18), so it's settled where a spell is checked.
2. Canvas 6: does a link end with the last spell that is lent over it? *Proposed:* no. A link was made on purpose.
   It ends when somebody ends it, or one of the two conduits.
3. Canvas 7: somebody takes back a spell by hand that a cluster or another spell still needs. *Proposed:* it goes,
   as today, and the call says who else had asked for it.

### Open questions: Meld

1. Canvas 10: do the hooks of a spell also run when it's built for another one? *Proposed:* the `activation` hook
   does, once for each new object, because its text says that it's there to set the object up. The other two stay
   with the meld that somebody asked for. A spell without hooks must not get slower by it.
2. Canvas 11: what becomes of an object whose `activation` hook fails? *Proposed:* an object is there once its hooks
   are through. So nobody else gets it before that, and when a hook fails, it isn't kept. The price: others who want
   that object wait for the hook, too.
3. Canvas 7: one meaning for a text. *Proposed:* as in `meld`: a text is a name, and an id has its own `spell_id`.
   It's a breaking change, so it goes with question 3 on #398, from when on people can count on what is public.
4. Canvas 8: arguments that are stored on a spell. *Proposed:* together with MutationResearch, because they were
   made for its versions. Until then, nothing leads people to that call.
5. Canvas 3 (#297): connect the mark of change control, or take out the question? *Proposed:* take it out when the
   marks are talked about (#385, #386 and #387), because D35 has a mark for this already.

### Open questions: Creations

1. Canvas 3: a dependency comes in after the first object that uses it, by a purge, an `override`, a notch, a new
   plugin, or a transfer. Then the first object is closed after it. Is the order kept there, too? *Proposed:* yes,
   by a list of places for each store, which the end walks backward. Agents work exactly like that, and no error
   tells them. melder_0 measured both ways on 2026-12-25 (#457), and both put the four cases right that were tried.
   The transfer wasn't tried. A list of places costs a warm meld of a `many` with a disposal method 14 to 18 ns,
   about 3%. A number on each object costs 66 to 74 ns, about 13%, and about 690 ns more at the end of every short
   scope. An object without a disposal method pays for neither. Not tried yet: several threads in one store, the
   purge of one object, and a transfer. The ticket is #470.
2. Canvas 2 (#469): what happens when a `unique` function returns `None`? *Proposed:* the meld raises, names the
   function, and says that there is nothing to keep.
3. Canvas 4: may an object that is finished late land in the next use of a scope? *Proposed:* no change here, and
   the guide says that a scope is only ended when nothing works in it any more. What a child conduit does when
   somebody still uses it after its return is a question for Conduit (#436).
4. D54 (#460): an object that exists already is purged, and its disposal methods run. Nobody can build it again, so
   what does the next meld give? *Proposed:* it raises, and says to bind a new one. Today, it gives the same object.

### Open questions: Nexus

1. How the policies of a codegen room hold for the code that runs in it (#338). The owner designs that with the
   architect (D31).

### Open questions: Ownership Transfer

1. Canvas 16: what do the borrowers get after a transfer? It was asked on 2026-10-16. *Proposed:* by default, every
   borrower loses the spell, whichever way it borrows, because a transfer is no working setup (D16). With
   `force_unshare=False`, each one borrows from the new owner afterward, in the same way and with the same
   permission, and a cluster that both owners are in shares it from the new one. Whoever can't follow, because a
   policy forbids it, loses it. In both cases, the call names who has lost it.

### Open questions: ConduitCluster Auto-Sharing

1. Canvas 13: does a cluster follow a notch? *Proposed:* yes, by sharing the whole index instead of one version.
   Then canvas 14 is settled, too.

### Open questions: Crystallizer

1. **Should a failed automatic checkpoint be seen when logging is off?** (#488) Today it's only logged, and Melder's
   logging is off by default, so a program that didn't switch it on hears nothing. *Proposed:* report it in a way
   that a program can ask for.
2. **Should a program of one file load the rest when a class was deleted or renamed?** (#524) The owner chose it
   on 2026-12-29 and took it back the same day, to keep it simple and look again later.
