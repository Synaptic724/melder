<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_components_design.md: one entry for each part

Only what the owner has signed off stands in here. Everything else waits as a draft in `draft/`, one file for each
part with its entry and its cases (the owner, 2026-12-25). After the yes, the entry moves in here, and the cases
move into `tests_components_design.md`.

What still has to be worked out doesn't move into an entry. It stands at the end of this document, under "Open
questions", sorted by part. That place stays, also for a single thing that the owner still has up in the air.

The names are those of the context docs. A line with a D-number is one of the owner's decisions
(`decisions/INDEX.md`). *Proposed* is the architect's. *Recovered* means that the code does it today, and nobody has
said yet that it was meant.

## Where each part stands

| Part | Its draft | Its canvas | Its entry is signed off |
| --- | --- | --- | --- |
| SpellCompiler | [draft/spell_compiler.md](draft/spell_compiler.md) | Not written yet | Not yet |
| Binding Pipeline | [draft/binding_pipeline.md](draft/binding_pipeline.md) | Signed off, 2026-12-25 | Not yet |
| Spellbook | [draft/spellbook.md](draft/spellbook.md) | Written, not signed off | Not yet |
| Conduit | [draft/conduit.md](draft/conduit.md) | Written, not signed off | Not yet |
| ConduitWard | [draft/conduit_ward.md](draft/conduit_ward.md) | Written, not signed off | Not yet |
| Meld | [draft/meld.md](draft/meld.md) | Written, not signed off | Not yet |
| Creations | [draft/creations.md](draft/creations.md) | Written, not signed off | Not yet |
| Nexus | [draft/nexus.md](draft/nexus.md) | Not written yet | Not yet |
| Ownership Transfer | [draft/ownership_transfer.md](draft/ownership_transfer.md) | Written, not signed off | Not yet |
| ConduitCluster Auto-Sharing | [draft/conduit_cluster_auto_sharing.md](draft/conduit_cluster_auto_sharing.md) | Written, not signed off | Not yet |

The other parts have no draft yet. What they are for stands in `draft/architecture.md`.

## C3 Components Catalog

No entry is signed off yet.

## Open questions

What the owner and the team still have to work out, sorted by part (the owner, 2026-12-25). Until a question is
answered, everything stays as it is today. Its answer then moves up into the entry of the part, and the question
goes. A number after "canvas" is from the canvas of that part.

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
   data. Its id stays the one from its bind.
3. **What tells two objects apart that look alike, such as two queues?** (canvas 7, #462) *Proposed:* for an object
   that exists already, the name under which it's bound joins its id. A class and a function keep their code as
   their id. It makes an exception from D6, by which the way something is bound isn't part of the id.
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

1. Canvas 3: a dependency is purged, and then its user is melded once more. Is the order kept there, too?
   *Proposed:* yes. Agents work exactly like that, and no error tells them. It takes a number on each object, and
   what that costs a warm meld has to be measured first.
2. Canvas 2: what happens when a `unique` function returns `None`? *Proposed:* the meld raises, names the function,
   and says that there is nothing to keep.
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
