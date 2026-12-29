<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Creations

**Signed off:** Not yet. This is a draft.

The six modules and seven classes of story #438, as they are today, at source 0.2.8346. A canvas says what an object
does, why it was built like that, who relies on it, and what looks odd. It changes nothing, and it promises nothing.
What the part has to do stands in its design patch, which is a draft: `component_design_patch_creations.md`, in
`438_creations`.

- **Read by** melder_architect on 2026-12-24, at commit b9c3d7386: every module to its end, every place that calls
  them, the names of their tests, and the closed tickets for the reasons. The architect ran nothing. Where a line
  comes from a run, it says so. melder_design_eng held it against the code on 2026-12-25.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. A D-number stands in
  `../design/decisions/INDEX.md`. An epic, a story or a task without a number is a file in
  `context_compass/tickets/`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The context docs** have the rest: "Creations and SpellSpace" and "Managed Spell Pools" in
  `../src_components.md`.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `Creations` | Keeps the live objects of one scope, and ends them with it | 1 to 7 |
| `ConduitCreations` | The same store, for a conduit | 8, only a text |
| `ClusterCreations` | Leads a meld to the store of its cluster, while the cluster has a leader | 9 |
| `ManyDisposalBucket` | One note on how to end all `many` objects of one binding | nothing |
| `ManagedSpellQuantity` | The pool of one managed spell | 10 to 12 |
| `ReleaseManagedSpell` | The way back into the pool, from anywhere | nothing |
| `ManagedSpellLease` | One lent object, together with its way back | 13, only a text |

**New finds:** 1, 2, 6, 9, and a part of 5 and 10. **Waiting for the owner:** 2, 3, 4 and 5. **Decided, and here so
that nobody repairs them by accident:** 12, and the rest of 5 and 10.

## The objects

### `Creations`

- **What it does:** Keeps the live objects of one scope: a conduit, a spell space or a cluster. When the scope ends,
  it calls their disposal methods. It doesn't decide whether an object gets built, or in which scope it belongs.
- **Why it's like that:**
  - *Two records, one for finding an object and one for ending it.* A meld never pays for disposal, and an object
    without disposal methods costs nothing at the end.
  - *A place of its own for each way in which a class was bound.* Before 2026-10-25, a class that was cleaned up and
    bound again another way met what the old one had left there: its object, its list or its disposal methods (story
    `creations_store_slots_by_binding`, the owner's word).
  - *A lock for each place while its object is built, and a short one for the records.* Before 2026-09-25, a build
    held the whole store, and two threads could wait for each other forever (task
    `implement_creation_slot_build_guards`, the owner's word).
  - *The newest object ends first.* Before 2026-08-01, an object was closed after the things that it was built on
    (task `creations_disposal_reverse_order`, the owner's decision).
  - *Every disposal method runs, and all failures are raised together.* The owner's decision of 2026-09-27. Before,
    the first failure of an object ended its disposal (task `aggregate_creations_disposal_method_failures`).
  - *Cleaning up a spell leaves its objects alone* (D11). A `many` object ends with the scope that built it, and not
    with the object that it was made for (D11, 2026-10-24).
  - *Only the scope that owns an object may purge it.* The owner's decision of 2026-09-20 (epic
    `scope_aware_creation_purge`). Purging a managed spell does nothing and returns 0 (the owner, 2026-10-15).
  - *A root ends its pools before its other objects.* A pool is made at conjure, so it's older than the `unique`
    objects that its own objects hold. In the usual order, those would be closed first (epic
    `managed_spell_quantity`).
- **Who relies on it:**
  - Meld, and the code that SpellCompiler generates. They look up its private records directly, because nothing is
    faster.
  - Spell. When it gets an owner, it remembers the owner's store, and has the pool of a managed spell made there.
  - Conduit, SpellSpace and ConduitCluster. Each owns one, and ends it. A child conduit and a spell space go back to
    a pool, and only empty theirs.
  - ConduitWard. It takes objects out when a contract changes (D48), and carries them to the new owner at a transfer
    (D16).
  - People who use Melder, through `purge`, `has_live_creation` and `describe_live_creation_status`, and through
    what the README promises in "Teardown Is Part of Registration".
- **What looks odd:**
  1. **An object that is a `dict` stays where it is.** That is what a function may return, or a class that is built
     on `dict`. A transfer moves all other objects of a spell (D16). This one stays with the old owner, and the new
     one builds a second. After a contract change, it isn't let go either, so the next meld hands it out again. The
     check behind it comes from the time when a spell space kept its objects in the store of its conduit, in a
     `dict`. That ended on 2026-05-30, and only the check stayed. *Run by melder_0 on 2026-12-25 (#457).* It reaches
     further than read: a bound class that is built on `dict` gets a second object at the new owner, too, and each
     of the two is closed at the end of its own owner. The ticket is #468.
  2. **A `unique` function that returns `None` is called again.** For the store, nothing is there. The next meld
     calls the function once more. When it takes nothing from Melder, that meld then fails with "Key ... already
     exists in creations". When it does take something, it's called at every meld, and nothing says so. No decision
     about it was found. *Run by melder_0 on 2026-12-25 (#457).* The ticket is #469.
  3. **The order goes by the place, and not by the object.** A place keeps its rank from its first object. So in
     five cases, an object ends after what it was built on, although the README says that a dependency outlives it.
     Somebody purges the dependency and melds its user once more. Or the first meld gives the dependency with an
     `override`, and the second one builds it. Both were run on 2026-10-25 (S10 and S11, task
     `rebind_while_old_objects_are_alive_tests`). The other two were found on 2026-12-25 (#457): the dependency is
     notched to another version between two melds, or a second plugin is bound between two melds of a class that
     takes a list of plugins. melder_design_eng found the fifth on the same day (#438): a transfer moves a
     dependency into a store that holds its dependent already. A repair was proposed on that day, and what it costs
     a warm meld still had to be measured. That was done on 2026-12-25 (#457), and the figures stand with the first
     question about Creations, at the end of `../design/src_architecture_design.md`. The ticket is #470.
  4. **An object that is finished late can land with somebody else.** A child conduit goes back to its pool while
     another thread still builds an object in it. The object then lies in the store of whoever gets that conduit
     next. The owner was told on 2026-09-25. What speaks for leaving it: otherwise, the end of a scope has to wait
     for every constructor that is running, and that is how the lock from before 2026-09-25 worked. The text of the
     class asks the caller to stop the melds first. The guides for users don't.
  5. **A transfer throws away what the new owner already has.** When its store holds an object of the same
     spell, the one that arrives takes its place, and the old one isn't closed. But the same happens to `many`
     objects that the new owner has built itself, while it still borrowed the spell. They leave its store, and
     nobody closes them, not even when it ends. A `many` needs no place of its own, so nothing would have to go.
     *Corrected 2026-12-29:* what was recorded on 2026-10-14 for a taken place was an agent's reading. The owner
     decided on 2026-12-29 that such a transfer is refused before anything changes (D71). *Run by
     melder_design_eng on 2026-12-25 (#438).* It has a ticket now, #458.
  6. **Ctrl+C while a scope ends leaves the rest open.** An interrupt inside a disposal method goes straight
     through. The store counts as ended by then, so a second `cleanup()` does nothing, and the objects that were
     still to come are never closed. What speaks for leaving it: an interrupt has to stop the program. *Run by
     melder_design_eng on 2026-12-25 (#438).*
  7. **How to end an object is written twice,** here and in `ManagedSpellQuantity`: each method once, in its order,
     also after a failure. The reason is in the code: the two modules would otherwise need each other. Both say the
     same today.
- **Known faults that reach this object, and start in others:** #403, an object that takes something through a
  `SpellContract` is taken out before the scope ends, and isn't closed. #404, a managed spell of that kind loses its
  pool. In both, ConduitWard takes them out, and the store does as it's told.

### `ConduitCreations`

- **What it does:** It's a `Creations` whose scope is a conduit. It adds nothing of its own.
- **Why it's like that:** It was made on 2026-05-29, and held the objects of the spell spaces, which still lay in
  the store of their conduit. A day later, the spell spaces got stores of their own, and its other methods moved
  into `Creations`. It stayed as a place for rules that only conduits have. None has come so far.
- **Who relies on it:** Conduit makes one for itself. Its name stands in error messages.
- **What looks odd:**
  8. **Its text gives a reason that isn't true any more.** It says that the class exists for the upgrade of a child
     conduit. Today, an upgrade keeps the store as it is. What speaks for leaving the class: it costs nothing. Only
     the text is wrong.

### `ClusterCreations`

- **What it does:** Stands between a meld and the store of its cluster. It hands that store out while the cluster
  has a leader, and refuses otherwise.
- **Why it's like that:**
  - Each root conduit has one, and its child conduits share it. So a meld doesn't have to find out which cluster
    it's in (epic `unique_per_conduit_cluster_team_store`, 2026-06-16).
  - Without a leader, such a spell can't be melded. That was agreed with the owner on the same day.
  - The store belongs to the cluster, and not to its leader (0.2.8237, epic `slotted_lifetime_ownership_fixes`,
    2026-10-14). Before, a change of the leader left the object behind, and a second one was built.
  - It has no lock, because a leader is only taken away once the running melds are through.
- **Who relies on it:** Meld, for every `unique_per_conduit_cluster` spell. ConduitCluster switches it on and off. A
  purge asks it who the leader is.
- **What looks odd:**
  9. **Two of its methods are only called by tests:** `get_creation` and `add_creation`. A meld takes the store, and
     works with that. Nothing was found that speaks for keeping them, and nobody is harmed by them.

### `ManyDisposalBucket`

- **What it does:** One note for all `many` objects of one binding in a store: the list with the objects, and the
  disposal methods that count for all of them.
- **Why it's like that:** Before 2026-10-01, each object had a note of its own. Registering took 25 to 45 % of the
  time of such a meld, and that was the largest saving that had been measured (story `many_registration_trim`,
  chosen by the owner). The list is the store's own one and no copy, so the two can't contradict each other.
- **Who relies on it:** Only `Creations`.
- **What looks odd:** Nothing.

### `ManagedSpellQuantity`

- **What it does:** The pool of one managed spell. It keeps the idle objects, knows how many are alive, and decides
  what happens when none is free. By its mode, one gets built, the meld is refused, or it waits.
- **Why it's like that:** All of it is from the epic `managed_spell_quantity`, with the owner's decisions of
  October.
  - It's for objects that cost more to build than to lend. A logger took 74 to 82 microseconds to build, and about 9
    to lend again.
  - It lives in the store of the root, and ends with it (2026-10-14).
  - Nobody records who holds an object, and none comes back by itself (D43).
  - Its settings aren't part of the spell's id (2026-10-17). So binding the class again with other settings keeps
    the pool and all of its objects.
  - The `many` objects that were built for a pooled object end with it, and not with their scope (2026-10-14, and
    kept on 2026-10-24). Otherwise they'd be closed while the pooled object still works with them.
  - It never builds an object itself. The generated code does, once a place is reserved. So everything that belongs
    to a build stays in one place: what is built for the object, an `override`, and a failure.
- **Who relies on it:** The generated code takes an idle object without any lock. `Creations` makes the pool, ends
  it, and hands it on at a transfer. `ReleaseManagedSpell` puts objects back. People who use Melder read about it in
  `docs/intermediate/managed-spells.md`.
- **What looks odd:**
  10. **An object that was built with an `override` goes into the pool when it's given back.** So the next holder
      gets an object with somebody else's values. It isn't counted either, so a pool can hold more than its limit.
      Decided on 2026-10-16: whoever uses an `override` there does it on purpose. What isn't on record is that the
      limit stays wrong afterwards. When such an object comes back, the pool ends another one that was counted. From
      then on, two objects can be out at a limit of 1. *Run by melder_design_eng on 2026-12-25 (#438).* That has a
      ticket now, #459. The guide for users says neither. *Repaired in 0.2.8363 (added 2026-12-29).*
  11. **`owner_conduit_id` names the root that made the pool.** After a transfer, that isn't the owner any more.
      `describe` shows it next to `holding_conduit_id`, which is right. What speaks for leaving it: its text says
      so.
  12. **When a root ends, it also closes what was built for a pooled object that is still out,** and the holder
      still has that object. The owner looked at it on 2026-10-19 and found it right: a root cleans up what it
      holds, and nothing else (task `correct_root_teardown_docs_wording`).

### `ReleaseManagedSpell`

- **What it does:** Gives an object back to the pool that it came from. It finds the pool by the class of the
  object.
- **Why it's like that:** Giving back needs no conduit, and doesn't go through Aether (the owner, 2026-10-13). There
  is one for the whole process, and Aether makes it and ends it (the owner, 2026-10-15). It doesn't check whether an
  object was lent, because Melder trusts whoever gives it back (D43).
- **Who relies on it:** Everybody who uses managed spells. `Creations` tells it which pools there are.
- **What looks odd:** Nothing. When a class has several pools, the one of the active version gets the object. When
  that doesn't settle it, the call raises, lists the pools, and says how to pick one.

### `ManagedSpellLease`

- **What it does:** Holds one lent object together with its way back. `with` gives it back when the block ends, also
  after an error, and never twice.
- **Why it's like that:** It's the shortest way to borrow and give back (the owner, 2026-10-14, looked at again and
  kept on 2026-10-16). It's a class and no generator, because a generator took about 600 nanoseconds more for each
  use (measured on 2026-10-14).
- **Who relies on it:** Everybody who calls `managed_spell_meld` or `ReleaseManagedSpell().managed(...)`.
- **What looks odd:**
  13. **Its text speaks of "S5",** a step of the plan from October. The call that it announces has been there since
      0.2.8245. Only the text is out of date.
