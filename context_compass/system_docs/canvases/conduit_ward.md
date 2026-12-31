<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: ConduitWard

**Signed off:** Not yet. This is a draft.

The eight modules and nine classes of story #437, as they are today, at source 0.2.8346. A canvas says what an
object does, why it was built like that, who relies on it, and what looks odd. It changes nothing, and it promises
nothing. What the part has to do stands in its design patch, which is a draft:
`component_design_patch_conduit_ward.md`, in `437_conduit_ward`.

- **Read by** melder_architect on 2026-12-25, at commit b9c3d7386: every module to its end, the places that call
  them, the names of their tests, and the closed tickets for the reasons. The architect ran nothing. Where a line
  comes from a run, it says so.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. A D-number stands in
  `../design/decisions/INDEX.md`. An epic, a story or a task without a number is a file in
  `context_compass/tickets/`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** a *lender* owns a spell, and a *borrower* gets it over a link. With a *pull*, the borrower asks for
  one version of a spell. With an *index link*, it asks for all versions, and follows the lender from one to the
  next. A version is *parked* when it isn't the active one.
- **The context docs** have the rest: "ConduitWard and Contracts" and "Ownership Transfer" in
  `../src_components.md`.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `ConduitWard` | Links a conduit to others, says who borrows what, and holds its child conduits | 1 to 13 |
| `Contract` | One link between two conduits, with what each of them lends | 14, only a text |
| `Detail` | One lent version, with its permission and who asked for it | 15 |
| `IndexDetail` | One lent index, which follows the lender's notches | nothing of its own |
| `TransferOfOwnership` | Moves a spell to another conduit, with all its versions and objects | 16 to 23 |
| `Permissions` | `read`, `create` and `block`: what a spell lets others do | 1 |
| `Policies` | The five link policies of a conduit | 3 |
| `ContractTypes`, `DetailReason` | Two notes on each lent spell | 15 |

**New finds:** 1, 2, 4 to 9, 11 to 13, 15, 18 to 21 and 23, and a part of 3 and 16. **Known since October, and never
decided:** 10, 14, 16 and 17. **With a ticket:** 3. The other tickets stand at the end of the object that they
belong to. **Decided, so that nobody repairs it by accident:** none of the numbers. What was decided stands under
"Why it's like that".

## The objects

### `ConduitWard`

- **What it does:** Says which conduit borrows which spell from which other one. It makes the links and ends them,
  and writes down what is lent. When the lender changes something, it tells the borrowers. It also knows the parent
  and the children of its conduit, and ends the children with it. It builds no object.
- **Why it's like that:**
  - *The borrower asks, and names the lender.* So nothing arrives in a conduit that didn't ask for it (README).
  - *A link is only there once every step has worked that can fail.* Before 2026-07-17, a failed link could be there
    on one side only (BUG-004).
  - *A link ends in two phases.* Both sides let go first, in a way that can be taken back, and only then is
    something destroyed. Before, a failure left one side empty and the other one full (BUG-005, the owner's choice
    of 2026-07-18).
  - *There are two ways to borrow.* A pull takes one version. When the lender goes on to another one, the borrower's
    copy is parked, and it's active again when the lender comes back (0.2.8250, 2026-10-16). An index link was added
    on 2026-06-30, because a borrower should be able to follow the lender (epic `index_link_contract`, D33).
  - *A version that is cleaned up leaves every contract first* (D15, 0.2.8261, 2026-10-19).
  - *Whoever tells the borrowers something keeps other links out meanwhile.* Before 0.2.8231 (2026-10-11), a link
    that came or went at that moment stopped it halfway. The change stood, and the rest of the borrowers never heard
    of it (task `prove_and_fix_cross_object_lock_gaps`).
  - *A contract change lets go of stored objects, and doesn't end them* (D48).
  - *A child conduit leaves its parent's list at its own end.* Before 0.2.8319, a search by its id still found it
    (#354).
  - *When a child fails to end cleanly, the others still end,* and all the failures are raised together (the owner,
    2026-09-27).
  - *Permissions are only about linked conduits.* The owner's word of 2026-07-19. They mean nothing for a meld at
    the owner of the spell.
- **Who relies on it:**
  - Conduit. Every public call about links, contracts, policies, children and transfers ends up here.
  - ConduitCluster, by way of Conduit. A cluster is made of links and pulls.
  - Spellbook. It sets the first policy, and it holds the borrowed spells that the ward puts there.
  - Aether finds a child conduit by its id here. Nexus shows the links, the parent and the policy. The Crystallizer
    records the contracts.
  - People who use Melder, through what the README and the lessons say about links, permissions, policies and
    transfers.
- **What looks odd:**
  1. **`read` and `create` do the same.** The guide "Link, pull, and choose permissions" says that `create` lets the
     borrower build, and that `read` is the more restricted one. But no meld looks at the permission. It's only
     checked when the spell is pulled. So whoever has pulled a spell with `read` builds with it like anybody else.
     The lesson about it (Intermediate 22) passes either way. No decision was found. *From reading, not run.*
  2. **An index link can lend what may not be lent.** It checks the version that is active, and lends all the others
     with the same permission, also those that come later. So a version that was bound with `block` can reach a
     borrower with `create`. Published is that a contract never grants more than the spell's own permission. *From
     reading, not run.*
  3. **The policies don't do all they say** (#422, #426). With `block_all`, a conduit still links and borrows. With
     `whitelist_all`, a blocked spell still can't be pulled in the ordinary way. *Run by melder_0 on 2026-12-24
     (#417).* And neither of the two can be set while there are contracts. For `block_all`, the lesson "Ward
     policies" says why. For `whitelist_all`, which only opens more, no reason was found.
  4. **The end of a root can stop another conduit halfway.** It takes its links out of the lists of the conduits on
     the other side, and doesn't keep them from using those lists meanwhile. When one of them tells its borrowers
     about a notch at that moment, it can stop in the middle, as before 0.2.8231. That was repaired for a link and
     for its end, and not for the end of a root. *From reading.* melder_design_eng ran it on 2026-12-25 (#437): the
     notch failed at its start with an internal error, and not in the middle. The ticket is #479.
  5. **A failed pull can end links that it has nothing to do with** (#414). A pull with its dependencies links to
     every conduit that owns one of them. When it fails, those new links have to go again. But every link of the
     borrower goes over which nothing is lent, also an older one, and also the one to the lender itself. The same
     happens when somebody takes back a root and names no conduit. *Run by melder_0 on 2026-12-24, on a copy, with a
     failure made for the trial.*
  6. **Sometimes a link ends with its last spell, and sometimes it doesn't.** When the borrower takes back the last
     spell, the link ends. When an index is unlinked, or a version is cleaned up, it stays, and an empty link counts
     as a live one. No decision was found. It matters for a transfer: it takes the spell back from the borrowers, so
     their link to the old owner can end, too. If the transfer then fails, it can't give the spell back any more,
     and its error says so. *From reading.*
  7. **Taking back a spell by hand takes it from everybody who had asked for it.** Each lent version knows who
     asked: the borrower itself, a cluster, or another spell that needs it. So when one of them goes, the others
     keep it. `remove_spell_from_contract` without a `root_spell_id` ignores that, and doesn't say who else still
     needed it. What speaks for leaving it: the caller has asked for exactly this. *From reading.*
  8. **An index link does less than a pull.** *From reading, except the second.*
     - It lets go of no stored objects, neither when it begins nor when it ends. So when a borrower changes from one
       lender to another by index links, its `unique` is still the one that was built on the first lender. After a
       pull, it would be a new one (D48).
     - It doesn't report the lender as a provider. That was seen on 2026-10-25, and the notch got its own list of
       the borrowers for it. Moving a version from one index to another still goes by the old list, and doesn't
       pause those borrowers. Only parked versions can be moved, so no harm is known.
     - When one version can't be lent, because it was pulled before with another permission, the call raises in the
       middle. The index and some of its versions stay lent.
     - When it ends, it also takes away a version that had been pulled singly before.
     - It stands in the release notes and in the API reference, but in no guide and in no lesson.
  9. **Taking back everything at once leaves the index links.** The borrower's copies go, and the index link stays,
     so the lender's next notch hands the spell out again. Only the side that asked lets go of its stored objects,
     although both lose what they had borrowed. What speaks for leaving it: there is no public way to this call, and
     only tests use it. *From reading.*
  10. **Calls that ask about a parked version get a wrong answer.** When a borrower has pulled a version, and the
      lender has gone on to another one, that is meant (0.2.8250). But then `validate_contracts_and_define()` calls
      the contract invalid, and `get_all_spells_in_contracts()` raises. `get_spell_in_contracts` and
      `find_contracted_spell` answer with the active version, or with nothing. And taking the parked version back
      also drops the stored objects of classes that borrow something else, as in #405. *Run by melder_1 on
      2026-10-18 (task `recheck_contract_consumers_when_provider_changes`), and the code is still the same.* It was
      left to the owner then, and has no ticket. *Repaired in 0.2.8380 (added 2026-12-30, #558).*
  11. **Some failures reach nobody.** *From reading.*
      - `cleanup_lesser_conduits()` ends all children. When a disposal method fails there, that only stands in the
        log. When a child ends by itself, or with its root, it's raised.
      - `link()` to a child conduit that lies in its pool returns `False`, and raises nothing.
      - When letting go of a stored object fails after a contract change, nobody hears of it.
      - `validate_received_contracts()` says no when there is no contract at all.
  12. **The children end while the ward is locked.** While their disposal methods run, no other thread can link the
      parent, or look at its links. A disposal method that waits for such a thread would wait forever. What speaks
      for leaving it: no child may be added while the parent ends. *From reading.*
  13. **Some of it nobody calls.** Two methods of the ward, four of `Contract`, and one of `TransferOfOwnership`. A
      mark says that the first policy has been set, and its text promises an error for a second one, but nobody
      reads the mark. And three notes about work to be done stand at the top of the module. One of them asks for
      what #422 is about.
- **Known faults that start here:** #403, the end of a conduit takes objects out of its store before they have been
  closed. #404, a pull or the end of a link takes away the pool of a managed spell. #405, the end of a link also
  drops objects that borrow over another link.

### `Contract`

- **What it does:** It's the link between two conduits. It keeps what each of the two lends to the other, version by
  version and index by index.
- **Why it's like that:** There is one for both sides, so they can't disagree about whether they're linked. Each
  side has lists of its own, because each one lends and takes back by itself. The lists for whole indexes came with
  the index link.
- **Who relies on it:** `ConduitWard` and `TransferOfOwnership` write it. The Crystallizer records it.
- **What looks odd:**
  14. **Its text has the direction the wrong way round.** It says that a list holds what its side has borrowed. In
      the code, each lent version stands in the list of the lender, and everybody who reads it takes it like that.
      Only the text is wrong. Known since 2026-10-18.

### `Detail` and `IndexDetail`

- **What they do:** A `Detail` is one lent version: which one, with which permission, and who has asked for it. An
  `IndexDetail` is the same for a whole index, and it also remembers which version is active.
- **Why they're like that:**
  - Several can need the same version. So it only goes when the last one has gone who asked for it. Without that,
    taking back one spell would take away what another one still needs.
  - An index is known by its own id, because that never changes, while its active version does. So a notch only
    moves a pointer, and nothing has to be granted again.
- **Who relies on them:** `ConduitWard` makes and reads them, and the Crystallizer records them.
- **What looks odd:**
  15. **Two of their fields are only recorded.** `ContractTypes` says which side a lent version is seen from. It
      always says `received`, although it lies with the lender. The other value, `initiated`, is only written by a
      method that nobody calls. `DetailReason` says why it was lent. Its text claims that it decides what goes when
      a spell is taken back. What decides that is who has asked for it. What speaks for leaving them: they stand in
      the recorded checkpoints. *From reading.*

### `TransferOfOwnership`

- **What it does:** Moves a spell to another conduit of the same world: its index with all versions, its stored
  objects, and its place in every list. First it looks at what that touches, and then it moves. When a step fails,
  it takes back what it can.
- **Why it's like that:**
  - *It exists since 2025-12-07.* What it was needed for then isn't on record.
  - *First it looks, and then it moves.* So a transfer that can't work changes nothing.
  - *The stored objects move along,* so that a `unique` stays one object. The owner's decision of 2026-10-14
    (0.2.8239). Before, they were dropped, and the new owner built a second one.
  - *It hands over stewardship, and not a working setup* (D16). What the spell depends on stays with the old owner,
    unless the caller takes it along.
  - *An object of a lineage stays,* because each lineage has one of its own.
  - *The id of the spell is never free in between.* Otherwise, a third Spellbook could take it (0.2.8327, #361).
  - *It never goes into another world.* The owner's decision of 2026-11-07 (0.2.8280).
  - *What it couldn't take back stands in the error and in an incident* (0.2.8332, #209).
  - *It only looks at root conduits* when it collects who is affected, because a child conduit owns no spells (the
    owner, 2026-09-27).
- **Who relies on it:** `ConduitWard` starts it. People who use Melder call `transfer_spell_ownership`, and read
  about it in the guide "Named conduits, ownership transfer, and severing". DevOps gets the change, and the incident
  when it fails.
- **What looks odd:**
  16. **What the borrowers get after a transfer was never decided.** The question went to the owner on 2026-10-16.
      Until then, it depends on how they borrow:
      - Whoever has pulled the active version loses it. That is written down, as `force_unshare`.
      - Whoever has an index link goes on borrowing from the old owner, who doesn't own the spell any more. The
        transfer tries to take it back one version at a time, which isn't allowed for an index link, and it passes
        over the refusal. *Run by melder_1 in October.*
      - Whoever has pulled a parked version isn't looked for at all, and stays with the old owner, too. *From
        reading.*
      - With `force_unshare=False`, the borrowers should follow to the new owner. That is what the README and the
        API reference promise. But none does. The transfer asks with the two roles the wrong way round, passes over
        the refusal, and leaves an empty link between the new owner and each borrower. *Run by melder_1 in October.*
      - A cluster goes on listing the spell under the old owner, and its members have lost it. The README says that
        a transfer repoints clusters. *From reading.*

      Whoever stays with the old owner doesn't hear of the new owner's notches. *Repaired in 0.2.8373 and 0.2.8375
      (added 2026-12-30, #552, #557, #559).*
  17. **After a transfer, the DevOps records don't know the address of the spell.** Later, something changes that
      the spell is built on. Then the classes that borrow the spell aren't marked for a check, until it's notched or
      bound again. Known since 2026-10-16. The repair was named then: hand the address over with the index, forward
      and back.
  18. **The report of a transfer is its plan.** It was written before anything moved, so it doesn't say when
      something inside didn't work. The API reference says that it's the plan. The guide says to read it when
      diagnosing a transfer.
  19. **Two things that go wrong inside are passed over.** An object that can't be put into the new owner's store is
      gone from both. And with `include_dependencies=True`, a dependency that can't be moved stays behind, and the
      call returns as if all of it had worked. *From reading.*
  20. **A failed transfer doesn't give back what the borrowers had.** A borrower doesn't get the spell back at all.
      The step that gives it back runs before the spell is back with its old owner, and fails. The incident is
      closed at once, although its text says that the rollback is incomplete. *Run by melder_design_eng on
      2026-12-25 (#437, #475).* Corrected on that day: it said that a borrower gets the spell back with another
      permission.
  21. **A second incident after a transfer comes only without a revalidator.** It says "Ownership transfer completed
      but no revalidator is registered". The compiler registers one for each conduit, so it doesn't come after a
      failed transfer. *Run by melder_design_eng on 2026-12-25 (#437).* Corrected on that day: it said that this
      incident comes, and that nothing registers a revalidator.
  22. **It leaves a mark that nobody reads,** on every conduit that it affects. For a notch and a cleanup, the owner
      had the mark put on the spell on 2026-06-30. The transfer kept the old one.
  23. **A part of it is only there for tests:** a second way of taking back a contract, for stand-ins that don't
      have the real methods.
- **Known faults that start here:** #410, a meld beside a transfer can build a second `unique`, or freeze. #210, a
  class that waits at the new owner for the spell isn't told that it has arrived. The owner set that aside on
  2026-11-08.

## The four word lists

They're texts since 2026-11-01, and numbers before. Old records with the numbers can still be read.

| Object | What it says | Who relies on it |
| --- | --- | --- |
| `Permissions` | `read`, `create` or `block`, on each spell at its bind, and on each lent version. `create` is the default | People who bind and pull. `ConduitWard` checks it at a pull, a cluster shares by it, Nexus shows it, and the Crystallizer records it |
| `Policies` | `default`, `whitelist_all`, `block_all`, `inbound_only` or `outbound_only`, on each root. An automatic world only takes `default` | People who conjure, and `ConduitWard`. The table in the design entry says what each one promises |
| `ContractTypes` | `initiated` or `received` | Only the record (15) |
| `DetailReason` | `root`, `dependency`, `manual` or `other` | Only the record (15) |
