<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Ownership Transfer

- **Signed off:** Not yet. This is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** It's a part of ConduitWard, and stands on the same canvas.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Hands a spell over to another root conduit of the same world, which owns it from then on. It doesn't
  repair what the spell needs in its new place. A transfer's target has to be a root, and anything else is
  refused (the owner, 2026-12-29, #478).
- **Promises:**
  - The spell moves with all its versions, and keeps its id (*published*). Nobody else can take that id in between
    (*recovered*, #361).
  - The stored objects move along, so a `unique` stays one object (*published*, D16). *Not kept today* when
    somebody melds it at the new owner meanwhile (#410). An object of a lineage stays with its lineage
    (*published*).
  - When an arriving object needs a place that is taken, the transfer raises before anything changes (the owner,
    2026-12-29, D71). When the place is taken only while the spell moves, the transfer fails and takes back what
    it did. One exception (D72): a managed pool that was left behind at a transfer, and that nobody can lease
    from any more, is ended when the spell comes back; its idle objects are closed, and the arriving pool takes
    its place. An object that is still lent out then belongs to whoever has it, and giving it back at the end of
    its `with` block raises an error that says so.
  - When the caller leaves the objects behind, Melder doesn't know them any more, and the new owner builds its own
    (*published*, D16). A managed spell is refused that way while one of its objects is out (the owner,
    2026-12-29, D74).
  - What the spell depends on stays with the old owner, unless the caller takes it along (*published*, D16). So the
    new owner can start out broken, and it repairs that itself.
  - After a failed transfer, everything is as it was. What couldn't be taken back stands in the error and in an
    incident (D16).
  - The call says what it has done: who has lost the spell, and what couldn't be moved (*proposed*). A
    dependency whose place is taken while the spells move stays with the old owner, and the call doesn't name it
    (run by melder_1, #497). *Not kept today:* it gives back its plan (canvas 18 and 19).
- **What people see:** While it runs, a meld of the spell is refused, and the error says that it's being transferred
  (*proposed*). *Not kept today:* the error says that the check of the spell has failed, and names no reason.
  Afterward, the old owner can't meld it any more (*published*). A transfer disposes nothing (*published*). One into
  another world is refused before anything has moved, and the error says what to do instead (the owner, 2026-11-07).
- **Always holds:**
  - A transfer goes under the spell's own lock, and the objects can be found at both owners until the spell belongs
    to the new one. Whoever builds a `unique` looks up its owner once more when it has that lock (*proposed*, #410).
    The second half is in the meld path (D18), so it's the owner's.
  - A transfer takes the spell's lock before those of the conduits. Otherwise it and a constructor that creates a
    child conduit can wait for each other forever (*proposed*, #410).
  - A transfer marks every spell that it affects, at both owners, and the next meld of each reads the mark
    (*proposed*, D20, D35). *Not kept today:* nobody is marked at the new owner. A class that waits there for the
    spell goes on waiting, until somebody checks the whole Book (#210, set aside by the owner on 2026-11-08). The
    address of the spell gets lost in the records, too, so what changes below it later doesn't mark the classes that
    borrow it (canvas 17). The mark that a transfer leaves on a conduit is left over from June 2026. On 2026-06-30,
    the owner had the mark put on the spell instead, for a notch and a cleanup. The transfer kept the old one, and
    nothing reads it (*proposed:* it goes, once this entry is agreed).
- **Used by, and uses:** Used by ConduitWard, and by Conduit, which also builds one to know what a transfer will
  hold. Uses Aether, AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, Creations, DevOps Control Plane and
  Crystallizer. It writes into both Spellbooks and onto the spell ("Where the borders leak" in `hld.md`).
- **Threads** (D62, D63): one transfer is one call on one thread. Changes that touch the same things are let in one
  at a time (D23). *Not kept today* for melds that run beside it (#410).
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** the call that made the transfer does it before it returns, also when it
  fails. A transfer holds nothing after its call. Its steps for taking it back end with it, also when it fails
  (*proposed*).

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The transfer itself, with its checks and the steps to take it back | The call that made it | One thread | When the call returns. Its cleanup runs before the call returns, also when it fails, and so does that of each dependency's transfer (#490) |
  | The spell that moves | The new owner's Book, from the moment it moves | See Binding Pipeline | The old owner lets go of it |
  | The objects that move with it (D16) | The new owner's store | See Creations | When that scope ends |
- **How we'll know:** `component_design_patch_conduit_ward.md`, cases 4 to 6 and 23 to 28. And by the case under
  "Its checks".
- **State:** Built. Known differences: #210 and #410. Without a ticket yet: canvas 16 to 20 and 22.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D16, D18, D20 and D35. The runs stand on #410, and in the task
  `recheck_contract_consumers_when_provider_changes`.
- **Still open:** One question, at the end of `src_architecture_design.md`, under "Open questions: Ownership
  Transfer".

## How it works

This is part of the design, and not a separate account of today (the owner, 2026-12-28): the part works like this,
and the design keeps it. Where this and a line of the entry above differ, the entry counts, because it names what
the code doesn't keep. The words come from the part's canvas, which was written by reading the code at source
0.2.8346, and which the owner hasn't signed off. What stands under "What looks odd", or as still to work out, isn't
agreed as meant. It stays here to be gone over later (the owner, 2026-12-28). A number in brackets, such as (7), is
one of those points, as the canvas `canvases/conduit_ward.md` numbers them.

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
  16. **What the borrowers get after a transfer was never decided.** *Decided on 2026-12-30 and repaired in
      0.2.8373 and 0.2.8375 (D86, D87; #552, #557, #559).* The question went to the owner on 2026-10-16.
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

      Whoever stays with the old owner doesn't hear of the new owner's notches.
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
  20. **A failed transfer doesn't give back what the borrowers had.** A borrower doesn't get the spell back at
      all. The step that gives it back runs before the spell is back with its old owner, and fails. The incident
      is closed at once, although its text says that the rollback is incomplete. *Run by melder_design_eng on
      2026-12-25 (#437, #475).* Corrected on that day: it said that a borrower gets the spell back with another
      permission. *Repaired in 0.2.8355 (#475).*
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

## Its checks

For **"everything releases its references"** (D64), *proposed*:

1. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
   that it held. The weak reference is dead: nothing in Melder holds it. Not run.
