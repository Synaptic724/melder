<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Conduit

**Signed off:** Not yet. This is a draft.

The seven modules and eight classes of story #436, as they are today, at source 0.2.8346. A canvas says what an
object does, why it was built like that, who relies on it, and what looks odd. It changes nothing, and it promises
nothing. What the part has to do stands in its design patch, which is a draft: `component_design_patch_conduit.md`,
in `436_conduit`.

- **Read by** melder_architect on 2026-12-25, at commit b9c3d7386: every module to its end, most of the places that
  call them, the names of their tests, and the closed tickets for the reasons. The architect ran nothing. Where a
  line comes from a run, it says so.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. A D-number stands in
  `../design/decisions/INDEX.md`. An epic, a story or a task without a number is a file in
  `context_compass/tickets/`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** a *root* is the conduit that a Spellbook conjures, and a *child* is one that is made under it. The
  code calls them normal and lesser. A *gate* lets melds in, counts them, and can be closed.
- **The context docs** have the rest: "Conduit Runtime (Normal and Lesser)", "ConduitCluster Auto-Sharing", and
  "Creations and SpellSpace" in `../src_components.md`.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `Conduit` | The scope in which objects are resolved, and the public door to a conjured world | 1 to 12 |
| `ConduitCluster` | A named group of roots that share the spells of a cluster, and one object of each | 13 to 18 |
| `ConduitPool` | Keeps the child conduits of a root that have ended, to use them again | 19, only a text |
| `SpellSpace` | A scope for one request, inside a conduit | 20 |
| `SpellSpacePool` | Keeps the spell spaces of a conduit that have ended, to use them again | nothing |
| `SpellSpaceThreadState`, `_SpellSpaceLocal` | Which spell spaces are open on which thread | 21, only for tests |
| `ConduitState` | Root, child, child in the pool, or ended | nothing |

**New finds:** 2, 4 to 7, 12 to 16, 18 to 21, and a part of 3 and 8. **Known before:** 1, 9 and 17, and the rest of
3 and 8. None of them has a ticket. **Waiting for the owner:** 10, since 2026-11-28, and 11, which is #381.

## The objects

### `Conduit`

- **What it does:** Is the scope in which spells are melded. It has the way to resolve a spell, the store for its
  objects, and the gate. A root owns its Spellbook and ends with it. A child shares the Spellbook of its root. And
  it's the public door for nearly everything that somebody does with a conjured world: melding, binding later,
  notching, linking, handing a spell over, opening scopes, and watching with hooks.
- **Why it's like that:**
  - *A child goes back to a pool when it ends, and is used again.* Building a new one for each request took too long
    (2026-05-24, epic `reusable_lesser_runtime_pooling`). So `cleanup()` ends a root for good, and only empties a
    child. `permanent_cleanup()` ends a child for good. How many stay in the pool follows the demand since
    2026-10-12.
  - *Children end before their parent.* That is the one job of the link between the two. Turned down: hanging all
    children on the root (the owner, 2026-07-02, epic `flatten_lesser_conduit_ownership_to_root_star`).
  - *`with` ends a scope,* as `using` does in .NET, and every end finishes before it raises (the owner, 2026-09-27,
    0.2.8203). Before, `with` only held a lock.
  - *A root closes its gates first, and then gives the melds inside one second* (D21).
  - *In a dynamic world, a meld takes its ticket before it looks at the gate.* Before 2026-07-12, a pause could
    begin without seeing it.
  - *A notch pauses the conduits that it touches,* so that no check ends up on the wrong version (the owner,
    2026-07-12). Since 0.2.8275 (2026-10-25), that includes the borrowers.
  - *A child can have a name,* so that others find it. It's unique in its world, it's only given at creation, and
    it's gone at the end of the scope (the owner, 2026-09-22, epic `named_lesser_conduit_discovery`).
  - *An upgrade keeps the objects and the id, and starts with an empty Spellbook.* The new root has no parent, and
    inherits no spells (the owner, 2026-09-22).
  - *`cleanup_spell` isn't a transaction* (D2). It works where a spell can be bound, and nowhere else (the owner,
    2026-11-30).
  - *The quick ways of `meld` are written out in four places,* each with a note to keep them in step. That is the
    price for a fast warm meld (D18).
  - *Conduit offers no DevOps calls of its own.* Agents reach them through their room (D27).
- **Who relies on it:**
  - Everybody who uses Melder. It's what `conjure()` returns.
  - Spellbook makes the root, and wires it. AethericFrame knows the roots and the names of the children. Meld,
    Creations and ConduitWard belong to it.
  - Nexus shows it, and its rooms call it. The Crystallizer records the roots and the named children, and builds
    them again through the public calls.
- **What looks odd:**
  1. **A child conduit can still be used after it has gone back to its pool.** `meld` doesn't look whether the
     conduit has been returned. A spell space refuses that since 0.2.8203. For a conduit, it was noted on 2026-09-27
     and left as it was, because `Conduit.meld` has to stay the fastest path (D18, task
     `make_with_dispose_scopes_and_finish_pool_returns`).
  2. **The master switch doesn't stop a notch.** `disable_all_transactions_after_conjure` refuses every new change
     once the world is live. That is what its text says. A bind, a link, a cluster and a transfer ask it.
     `notch_spell`, `add_to_spell_index` and `remove_from_spell_index` don't. A version that was staged before
     conjure can still be notched in, in a world that was meant to be locked. *From reading, not run.*
  3. **`disable_meld()` stops less than it says.** Its text speaks of the whole lineage. It closes the gate of this
     one conduit. Its children go on, and so do its spell spaces. *From reading.* And in an automatic world, it does
     nothing at all, and doesn't say so. *Run by melder_0 on 2026-12-24 (#398).*
  4. **An interrupt leaves a change open.** `with conduit.transaction(...)`, and every call that opens a change
     itself, ends the change when an error comes out. They only look for ordinary errors, and Ctrl+C isn't one. Then
     the claims of the change stay, and whoever needs the same place later waits 30 seconds and is refused. What
     speaks for leaving it: Ctrl+C mostly ends the program. *From reading, not run.*
  5. **Some changes open their own window, and others want one.** Pulling one spell, linking an index and unlinking
     it work by themselves. Pulling several spells, and taking back one, several or a root, only work inside `with
     borrower.transaction("link", conduits=[...])`. The error says so. No reason was found. *From reading.*
  6. **A scan holds up new scopes.** `scan` keeps the lock of the conduit as long as it runs. Whoever wants a child
     conduit from it, or a link, waits until all of the module is bound. A bind doesn't hold that lock. *From
     reading, not run.*
  7. **On a child conduit, a notch fails with an internal error.** `bind`, `link` and a transfer say that only a
     root can do that. `notch_spell` and the two index moves say "identity must not be None". *From reading.*
  8. **A hook that fails only stands in the log.** That goes for all hooks of conduits, links and contracts. A bind
     hook that fails is raised. It belongs to question 1 on #398. And the hook at the end of a cleanup gets a
     conduit that answers nothing any more, not even its id. *From reading.*
  9. **A new link policy isn't recorded.** Nexus hears of it. The Crystallizer doesn't, so a checkpoint made
     afterward has the old one, and there is no change record either (D26, and point 8 of "What doesn't match yet"
     in `hld.md`).
  10. **A faster shape of `meld` waits for an answer.** Melding by the id of an index made every other warm meld 6
      to 11 ns slower. The owner accepted that on 2026-11-28 (#346). In the same place, a split was proposed that
      would win back more than that, an estimated 12 to 22 ns a call. It changes how a spell is melded by its id, so
      it waits for the owner.
  11. **It's the largest class of Melder.** It has about 9,000 lines and 80 public names, and most of them only pass
      the call on. Whether a dynamic and an automatic conduit should be two classes stands on #381.
  12. **Some of it nobody calls,** or it can't work any more: four private methods, and a branch for a kind of stack
      that doesn't exist any more. A root can be given a name once, but conjure has always done that already, so the
      setter can only raise.

### `ConduitCluster`

- **What it does:** Is a named group of roots in one world. Each member lends its `unique_per_conduit_cluster`
  spells to all the others. The cluster also keeps the objects of these spells, one for the whole group. They can
  only be melded while a leader is elected.
- **Why it's like that:**
  - *It exists since 2025-12-07.* What it was needed for then isn't on record.
  - *It's made of links and pulls,* and marks what it has lent. So when somebody leaves, only that is taken back,
    and not what the two had shared by themselves.
  - *A conduit is in one cluster at most.* Otherwise, it wouldn't be clear which object is meant.
  - *Without a leader, there's no object.* Agreed on 2026-06-16 (epic `unique_per_conduit_cluster_team_store`).
  - *The objects belong to the cluster, and not to its leader* (0.2.8237, 2026-10-14). Before, a change of the
    leader left the object behind.
  - *A root that ends leaves its cluster first* (the owner, 2026-10-14, 0.2.8236). Before, it stayed in the list,
    and later calls failed on it.
  - *Joining and leaving are one change each,* since 2026-06-20. They hold every member while they run.
- **Who relies on it:** People who use clusters, through the cloud of a world (`create_cluster`,
  `add_conduit_to_cluster`, `get_cluster`). AethericFrame owns them. A root leaves its cluster when it ends. DevOps,
  the Crystallizer and Nexus know the members.
- **What looks odd:**
  13. **A notch takes the spell away from the other members.** A cluster lends the version that is active when
      somebody joins, by its id, and not the index. When its owner notches to another version, the members' copy is
      parked, and nobody lends them the new one. They can't meld the spell until somebody refreshes the shares, or
      until the notch is taken back. *From reading, not run.*
  14. **Who leaves after a notch keeps a version.** At the end, the cluster looks for what it has lent by the
      version that is active now, so it doesn't find the older one. That stays lent. When the owner notches back,
      its contract for the spell comes back, although it can't meld the spell itself. What was lent along with it,
      such as a dependency, it can still meld. *Run by melder_design_eng on 2026-12-25 (#436).* Corrected on that
      day: it said that the conduit can meld the spell again. *Repaired in 0.2.8372 (added 2026-12-30, #527).*
  15. **Deleting a cluster leaves what it has lent.** `delete_cluster` closes the objects and forgets the members,
      and takes nothing back. A member that leaves by itself gives everything back. The spells themselves can't be
      melded without the cluster. What was lent along with them, because they need it, still can. *From reading, not
      run.* *Repaired in 0.2.8372 (added 2026-12-30, #527).*
  16. **A spell that is bound later isn't shared.** Only a join and `refresh_cluster_shares_for_conduit` share
      something, and no text for users says so. The cluster has two methods for adding and taking away a single
      spell, and nobody calls them. The first one would share nothing when dependencies aren't linked along. *From
      reading.*
  17. **When a share fails, nobody hears of it.** That also happens when two members aren't linked: they're in the
      same cluster, and share nothing. The guide and the lesson say that links matter. The cluster itself says
      nothing. And when a join fails halfway, the conduit is in the cluster all the same (melder_0's answer on
      #398).
  18. **Its text describes a gap that is closed.** It says that joining isn't one change yet. It is, since
      2026-06-20. Only the text is wrong.

### `ConduitPool`

- **What it does:** Keeps the ended child conduits of one root, and hands them out again. When none is there, the
  root builds a new one.
- **Why it's like that:** It belongs to the root, so that it ends with it. It keeps at least 20, at most 256, and
  lets go again when it gets quiet (2026-10-12, epic `melder_services_and_pools`). Before, it always kept 20.
- **Who relies on it:** Only `Conduit`.
- **What looks odd:**
  19. **Its text calls it a scaffold** for something that isn't built yet. It has been in use since May 2026.

### `SpellSpace` and `SpellSpacePool`

- **What they do:** A `SpellSpace` is a scope for one request. `with conduit.enter_spellspace() as space:` opens it,
  and its objects end with the block. It has a store and a way to resolve spells of its own. Spell spaces can lie
  inside each other, and end in the opposite order. The pool keeps ended ones, to use them again.
- **Why they're like that:**
  - *It has its own store* since 2026-05-30. Before, its objects lay in the store of the conduit, and had to be
    sorted out at the end.
  - *A space that was given back refuses everything* (the owner, 2026-09-27). The owner's condition was that it
    costs nothing, and it was measured.
  - *The way into it and out of it is written for speed,* because it's used once for every request. So some steps
    stand in two places, with a note to keep them in step.
- **Who relies on them:** Whoever binds something as `unique_per_spell_space`, and web requests or jobs above all.
  The end of a conduit ends the spaces that are still open.
- **What looks odd:**
  20. **A meld in a spell space doesn't stop at the gate of its conduit.** In a dynamic world, a meld through a
      conduit takes a ticket there. Through a spell space, it doesn't. It only takes one at the spell itself, and
      only when its check is through. So a notch doesn't wait for a check that is running in a spell space, although
      its pause is there for exactly that (2026-07-12). *From reading, not run.*

### `SpellSpaceThreadState` and `_SpellSpaceLocal`

- **What they do:** Remember, for each thread, which spell spaces of a conduit are open, in their order.
- **Why they're like that:** Two threads can work in the same conduit, each in its own request. With one list for
  each thread, no lock is needed. What was there before was a `ContextVar` for each conduit. Async will need
  something else, and gets it with a conduit of its own (D46).
- **Who relies on them:** `Conduit`, `SpellSpace`, and Spellbook at an upgrade.
- **What looks odd:**
  21. **Four of their methods are only called by tests:** `set`, `push`, `pop` and `clear_current_thread`. `Conduit`
      writes to the list directly, because that is faster.

## The states of a conduit

`ConduitState` is text since 2026-11-01, and was a number before. Old records with the numbers can still be read.

| State | What it means | What comes next |
| --- | --- | --- |
| `normal` | A root: it has a Spellbook, and can link | It ends for good |
| `lesser` | A child | It goes back to the pool, becomes a root, or ends for good |
| `pooled_lesser` | A child in the pool, without a parent | It's handed out again, or ends for good |
| `CLEANED` | It has ended for good | Nothing |
