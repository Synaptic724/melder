<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Spellbook

- **Signed off:** Not yet. This is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** Its canvas is `canvases/spellbook.md`, and the numbers below that begin with "canvas" are from
  there.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Holds the spells of one part of a program: the active ones, the parked ones, and those that it borrows.
  It opens and closes the windows in which something is bound, and conjures its one root conduit. When a conduit
  asks for it, it carries out a notch, a move between indexes and a cleanup. What a spell is, the Binding Pipeline
  decides, and whether it's right, SpellCompiler finds out.
- **Promises:**
  - `bind` registers one thing at one address with one lifetime, and gives back its id (*published*). The same
    object registers once (D6). An address has one active spell in its world, and a second bind there is refused,
    and names it (the owner, 2026-06-20).
  - `ensure_bound` binds what isn't registered yet, in one step, and says which of the two it was (*published*).
    *Not kept today* when two objects get the same id (#411, #462). What is registered can also stand in another
    Book, or in another world, as long as ids count for the whole process, as they do by default. When each world
    has ids of its own, `ensure_bound` binds it there again (run by melder_design_eng on 2026-12-25, #440).
  - `conjure` checks every spell once, and gives back the root (*published*). When a spell is broken, it raises the
    report, and there is no conduit (D5). The Book can conjure again once the cause is gone (*recovered*). *Not kept
    today* when it fails at its very end (canvas 4).
  - The first conjure settles which kind of world it is, and every later one inherits that (D3).
  - In an automatic world, nothing can be bound after the conjure (D4). In a dynamic one, a late bind is registered
    first, and checked in the same call. When it fails, it stays, broken, and the call raises (D13).
  - Several binds can go into one window, and get their check at its end. When something raises in the middle, what
    was bound stays, and gets no check (the owner, 2026-12-20).
  - `cleanup_spell` retires one version, and leaves the others (the owner, 2026-12-25). It does that only in a
    dynamic world, and only where something can be bound (D15). The active version of several is refused, because an
    index always has one (D56). The error says to notch to another one first (*published*). A version that is alone
    goes together with its index, and a parked one can always go.
  - A Book ends with its root, and all its spells end with it: the active ones, and every parked version (the owner,
    2026-12-25). It can't end before it (*proposed*). *Not kept today* (canvas 1).
- **What people see:** A call that isn't allowed here is refused with its reason, before anything has changed
  (*recovered*). *Not kept today* by `configure_aether_frame` (canvas 3), and by `bind_inactive` on the Book in an
  automatic world. It runs the caller's hooks and claims an id before it refuses, and then gives the id back (run,
  #440). A lookup that finds nothing gives back nothing, and doesn't raise (*proposed*). *Not kept today* by three
  of them (canvas 6). When a Book takes over the settings that its world shares, it says so, and leaves alone what
  somebody else holds (*proposed*). *Not kept today* (canvas 2).
- **Always holds:**
  - The id, the address, the index and the mark for "active" never say different things about a spell (D1). *Not
    kept today* when somebody calls an index directly (canvas of the Binding Pipeline, 12).
  - No meld builds or hands out a parked version (the owner, 2026-06-20). A purge, and the calls that look for live
    objects by id, reach it on purpose.
  - An id belongs to one Book, from its bind until that Book gives it up (D7).
  - The settings of a Book are final from its conjure on (*published*). *Not kept today* for the Book's own bind
    hooks, which can still be added then (run, #440).
    - Each window checks exactly what it has bound itself (*recovered*). *Not kept today* after an interrupt inside
      a window: it stays open, and the next bind on that thread joins it without a check (#483).
  - A cache that can't be read or written stops nothing (the owner, 2026-10-24). *Not kept today* for a cache that
    is whole outside and broken inside the part of one spell: conjure raises, after the Book counts as conjured
    already (run, #440, #484).
- **Used by, and uses:** Used by AethericFrame, Conduit, ConduitWard, Meld, Binding Pipeline, SpellCompiler, DevOps
  Control Plane, Crystallizer and Nexus. Uses Aether, AethericFrame, Binding Pipeline, SpellCompiler, Conduit,
  ConduitWard, Meld, DevOps Control Plane and Transaction Admission Plane. It tells Nexus, Crystallizer and
  MutationResearch. It writes into Meld, Conduit, ConduitWard and its spells ("Where the borders leak" in `hld.md`).
  Aether only keeps the settings that a world shares, and calls nothing on a Book.
- **Threads** (D62, D63): any thread may use a Book, and it changes its own lists under its lock. A bind window
  belongs to the thread that opened it.
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** the end of its root ends the Book, and not before (*proposed*). A second
  cleanup does nothing. It holds its spells and their indexes, its windows, its plans, and its one root conduit.
  When the Book ends, its root ends first, then its spells and their indexes, and its own fields last (*proposed*).
  The settings that its world shares, it only lets go of. *Not kept today:* `cleanup()` takes the spells from under
  a root that goes on (canvas 1).

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The Book | Its root conduit, which ends it when the root ends | One for all, with its own lock | When its root ends: everything below, and its logger last |
  | Its spells and their indexes, the parked versions too | The Book | See Binding Pipeline | Each spell, then its index, after the binder and the workers have ended |
  | What it has borrowed from other Books | The lender | One for all, under the Book's lock | The Book only clears its record |
  | Its open bind windows | The Book | One thread each: the one that opened it | When the window's session ends, or with the Book |
  | The worker threads that check and build | The Book | One pool for the Book | Before the spells. Each worker is told to stop, and waited for, up to 5 seconds. By reading, one that is still busy then goes on |
  | Its settings | The Book, unless its world shares one set | One for all | Ended with the Book. Shared ones are only let go of |
  | Its cache of plans | The Book | One for all | Ended with the Book |
- **How we'll know:** "Its checks", below
- **State:** Built. Known differences: #294, #391, whose cause lies in SpellCompiler, and #402. Without a ticket
  yet: canvas 1 to 4, 6, 7, 9 and 11. #388 may be the one for canvas 1. melder_design_eng found four more on
  2026-12-25 (#440): the broken part of a cache (#484), `bind_inactive` on the Book, the Book's own bind hooks after
  conjure, and conjure hooks that run while the Book is locked. Three tests pin the lookups that raise today (canvas
  6), and change with them. What a bind tells the others, and what happens when one of them fails, is question 1 on
  #398.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D1, D3 to D7, D13 to D15, D33, D36 and D56. The other decisions stand with their
  day in the canvas.
- **Still open:** 4 questions, at the end of `src_architecture_design.md`, under "Open questions: Spellbook".

## Its checks

What stands as *today* in 5, 11, 12 and 14 to 16 is from reading the code (#440). Nobody has run it yet.

For **"the same object registers once"** (D6, D7), and **"an address has one active spell in its world"**:

1. Two Books bind the same class at the same moment, on two threads. One of them has it, and the other one is
   refused. The one that has it cleans it up, and then the other one can bind it. As today.
2. Two Books of one world bind two classes at one address. The second one is refused, and the error names who has
   the address. In two worlds, both can. As today.
3. 16 threads call `ensure_bound` with the same class. One hears that it has bound it, the others that it was there,
   and all of them get the same id. As today.

For **"when a spell is broken, it raises the report, and there is no conduit"** (D5):

4. In a world that is set to dynamic, conjure a Book in which one spell has two providers for one parameter. It
   raises, and names both. Clean one of them up, and conjure again. It works. As today.
5. Make Nexus raise when it hears of the new conduit. *Today*, the call raises, a second one says that the Book has
   conjured already, and `book.conduit` has the conduit. What has to come out: the conduit is given back, or nothing
   of it is left (*proposed*).

For **"the first conjure settles which kind of world it is"** (D3):

6. The first Book conjures dynamic, and the second one says nothing. Both are dynamic. In another world, the first
   one conjures automatic, and the second one asks for dynamic. Both are automatic, and nothing raises. As today.

For **a late bind** (D13), and **windows** (*recovered*):

7. Bind something late that has two providers for one parameter. The call raises, the spell stays, broken, and an
   incident is open. Take one provider away, and meld it. It works, and the incident is closed. *Today*, the meld
   still raises the old report, and the incident stays open until `validate_resolution()` has run (run, #440).
8. One window binds A, B and C, and B raises. A stays, and C was never there. A has had no check until somebody
   melds it, or runs `validate_resolution()`. As today.
9. Two threads bind late, each in a window of its own, one right after the other. Each call reports on its own
   spell, and afterward no spell is marked as being bound. As today.

For **"retires one version"** (D15):

10. Clean up the only version of an index, a parked one, and an active one that has others parked beside it. The
    first two are gone, and the third is refused, and the error says how to go on. In an automatic world, all three
    are refused. As today.

For **"a Book ends with its root"** (*proposed*), *open*:

11. End a Book whose root still lives. It's refused, and the root goes on melding. *Today*, the Book ends, and the
    next meld of the root fails with an internal error (run on 2026-12-24, #398).

For **the settings**:

12. Two Books are made in a world that shares one configuration, and the second one has a hook of its own. Both
    conjure. The second one says that it has taken over the shared settings, and that its own don't count. Its own
    configuration can still be read. *Today*, it says nothing, and its own is emptied.
13. Conjure with the Crystallizer active, after a bind that came before the settings were final. It's refused, says
    why, and the world isn't settled yet. As today.
14. `configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=["close"])` on a Book that
    was made without a configuration. *Today*, it raises, and the world is dynamic already. *Open,* until the owner
    has answered.

For **"a lookup that finds nothing gives back nothing"** (*proposed*):

15. Ask for something that isn't there, with each of the seven lookups. All of them give back `None`. *Today*, three
    of them raise. And go through `book.spells` while another thread binds. The loop ends without an error, and has
    what was there at its beginning. *Today*, it can raise.

For **a permission that changes** (*open*):

16. Lend a spell, and set `spell.permissions` to `block`. *Today*, that works. The borrower keeps the spell, and the
    record says the old permission.

For **"a cache that can't be read or written stops nothing"** (the owner, 2026-10-24):

17. Make the folder of the cache read-only, conjure, and meld. Both work, and the log has one line about it. Put a
    broken file there, and conjure again. It works. As today for a file that is broken as a whole. A file that is
    whole outside, and broken inside the part of one spell, stops conjure today (run, #440, #484).

For **"a plan from an earlier run is only used when everything that it was made from is still the same"**
(*proposed*):

18. `Report` asks for `Storage`, which is another name for `SqlStorage`. `FileStorage` is bound as well. Conjure,
    and end the program. Let `Storage` mean `FileStorage`, and conjure again. `Report` gets a `FileStorage`.
    *Today*, by reading, it gets a `SqlStorage` (#464).

For **"everything releases its references"** (D64), *proposed*:

19. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
    that it held. The weak reference is dead: nothing in Melder holds it. Not run.
