<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_architecture_design.md: the whole system

It only says what the owner has signed off, and what is built. Nothing is worked in yet. The draft is
`architecture_design_patch.md`, in `system_docs/patches/active/466_sort_the_design_docs/`.

## Main parts

Nothing yet.

## Open questions

What the owner and the team still have to work out, sorted by part (the owner, 2026-12-25). Until a question is
answered, everything stays as it is today. Its answer then goes into the design patch of the part, and the question
goes. The owner answers them, unless it says something else. A number after "canvas" is from the canvas of that
part.

### Open questions: the whole

They stand on #398 in full, under "Next questions".

1. **When a service can't record a bind, does the bind raise all the same?** #402 waits for it. *Proposed:* yes, at
   its end. The error says that the spell is bound, and which service doesn't have it.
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
2. **How does a spell that is in use get another permission?** (canvas 11) *Proposed:* like every other setting of a
   binding: somebody cleans it up, and binds it again. After the bind, its fields can only be read. That must not
   touch what a warm meld reads (D18).
3. **Does the setting `disposal` go?** (canvas 3 and 15) It does nothing today. *Proposed:* yes, and so do the two
   arguments of `configure_aether_frame`. The names of the methods say everything, and no reason for the switch was
   found. It's a breaking change, so it goes with question 3 on #398, from when on people can count on what is
   public. The same goes for canvas 6.
4. **Does `with book:` go?** (canvas 8) Today, it only holds a lock. *Proposed:* yes, because everybody expects
   something else from it. `with book.conjure() as root:` does that.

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
4. Canvas 5: what becomes of the `many` objects that a new owner has built itself, when the spell arrives by a
   transfer? *Proposed:* they stay, and end with their scope (D11). Only an object that needs the same place is
   replaced, as decided on 2026-10-14.
5. D54 (#460): an object that exists already is purged, and its disposal methods run. Nobody can build it again, so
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

### Open questions: where Melder stores things

All of #488. They go to the owner one at a time.

1. **When does a program claim its Melder ID?** *Proposed:* when it activates the Crystallizer. A claim by every
   program that runs Melder would stop each second process of a web server, of parallel tests and of
   `multiprocessing`, also where nothing is saved.
2. **Are checkpoints and formations kept out of the folders that a new version deletes?** *Proposed:* yes, in the
   user's data folder. Otherwise an upgrade deletes what people saved.
3. **May all programs without an ID share one folder of checkpoints?** *Proposed:* yes, as `default`. The price is
   one limit for all of them, and more ways into #510.
4. **Do the saved build plans need a lock?** *Proposed:* no. A lock around the write alone keeps nothing, because
   each process writes the whole file from memory. To keep both, a process would read the file again before it
   writes.
5. **What is the limit of the saved build plans?** (#509) *Proposed:* 100 files, and the one saved longest ago goes
   first.
6. **Does Melder get a call that deletes the saved build plans?** *Proposed:* not yet. The folder may be deleted.
7. **What should an automatic checkpoint do when it can't be written?** Today the error comes out of the change that
   set it off. *Proposed:* the change goes through, and the failure is logged and reported, not raised.
