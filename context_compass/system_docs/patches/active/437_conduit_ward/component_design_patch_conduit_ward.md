<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitWard

- **Signed off:** 2026-12-30, #552 (D86) and #559 (D87): the two lines under "Promises" on what a transfer does
  for borrowers and clusters. The rest is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** Its canvas is `canvases/conduit_ward.md`, and the numbers below that begin with "canvas" are from
  there.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Says which conduit borrows which spell from which other one, and carries the links and the contracts. It
  also knows the parent and the children of its conduit. It builds no object, and it closes none itself. How a spell
  gets another owner stands in an entry of its own, "Ownership Transfer", at the end of this document.
- **Promises:**
  - Sharing is a pull: the borrower asks, and names the owner (*published*).
  - Two root conduits of the same dynamic world can link (*published*). Linking the same two once more changes
    nothing (*recovered*).
  - There are two ways to borrow, one version or a whole index. The second table below says how they differ (D33).
  - With `force_unshare=False`, whoever borrowed a spell, or its index, holds it from the new owner after a
    transfer, with the same permission. When the new owner can't lend to one of them, the transfer is refused
    before anything changes (the owner, 2026-12-30, D86).
  - After a transfer, with or without `force_unshare`, a cluster lends the spell from the new owner when the new
    owner is a member, and otherwise its members no longer have it (the owner, 2026-12-30, D87). *Not built yet*
    for the default (#559).
  - A policy says what a conduit takes part in. The first table below has all five.
  - With `create`, a borrower can build with the spell. With `read`, it can only use an object that is there already
    (*published*). *Not kept today:* `read` does the same as `create` (canvas 1).
  - After a failed link, pull, removal or sever, nothing has changed (*recovered*). *Not kept today* for a pull with
    dependencies, and for an index link (canvas 5 and 8).
  - Whoever asks about a version gets the answer for that version, also when it's parked (*proposed*). *Not kept
    today* (canvas 10).
- **What people see:** After a pull, a removal or a sever, the next meld of a class that takes what has changed
  builds a new object. It is refused when nothing provides it any more, and also while the version that was pulled
  is parked at its lender. A child conduit that has stored such an object goes on handing it out, also when what it
  was built on has been closed (D48). A link or a pull that a policy forbids is refused, and the error names the
  conduit and its policy. *Not kept today:* it names the policy, and not the conduit (run by melder_design_eng on
  2026-12-25, #437).
- **Always holds:**
  - A link is there for both sides, or for neither (*recovered*).
  - Every borrower hears of a change at its lender, whoever links, unlinks or ends at that moment (*proposed*). *Not
    kept today* when a root ends (canvas 4, #479).
  - A version that is cleaned up leaves every contract first (D15). *Not kept today* while a linked root ends
    (#415).
  - A pull, a removal and a sever drop the stored objects whose class takes what has changed. The end of a lender
    counts like a sever. They are taken out of the borrower's store, and aren't disposed. Whoever works in the world
    cleans them up (D48). Only the store of the borrower itself is touched. Its child conduits keep theirs (D48),
    and so do its spell spaces and its cluster (*recovered*). An index link does the same when it begins and when it
    ends (*proposed*). *Not kept today* (canvas 8).
  - They drop no other object than those: the end of a link, whether by a sever, by the end of its lender or by
    taking back a version, drops only what was borrowed through that link (the owner, 2026-12-29, #405). A
    managed spell keeps its pool (#404). An object of it that somebody holds while the link ends goes back into
    the pool, and the next pull lets go of it (the owner, 2026-12-29).
  - A borrower never gets more than the spell's own permission, except under `whitelist_all` (*published*). `block`
    is nothing that somebody can ask for, so a pull that asks for it is refused (*proposed*). *Not kept today:*
    #422, and under `default` too, for a spell whose own permission is `create` or `read` (run, #437). An index link
    lends no version whose own permission is too small (*proposed*). While such a version is active, the borrower
    has nothing in its place, and the error says why. *Not kept today* (canvas 2).
  - When a conduit ends, letting go of its links takes nothing out of its store before it has been disposed
    (D11). At the end of a frame, a borrower ends before its lender, so each consumer is closed while what it
    uses is still open. In a ring of borrowers, one of them ends after what it uses (the owner, 2026-12-29,
    #403).
  - A child conduit stands in its parent's list for as long as it's in use (*recovered*, #354). When a parent ends,
    all its children end, and all their failures are raised together (*published*). *Not kept today* by the call
    that ends only the children: their failures stand in the log (canvas 11).
- **Used by, and uses:** Used by Conduit, for every public call about links, contracts and children, and by
  Spellbook, Aether, Crystallizer and Nexus. Uses Spellbook, DevOps Control Plane, AethericFrame and Crystallizer.
  It writes a borrowed spell into the borrower's Spellbook, and the link into the lender's. A transfer writes into
  both ("Where the borders leak" in `hld.md`). It may take an object out of Creations only for the lines above that
  say so.
- **Threads** (D62, D63): any thread may link, lend, take back and end a link, while others meld. A ward takes its
  own lock first, and a link's lock after it.
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference
  that it holds, and to end what it owns. **Used:** its conduit calls it, as the conduit itself ends. A second
  cleanup does nothing. It holds the links, the contracts and the list of children of its conduit. At the end,
  the children end first. A conduit that is ending, or whose frame is ending, takes nothing out of its store
  when a link of it ends (*proposed*).

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The ward: what its conduit has lent and borrowed, and the list of its child conduits | Its conduit | One for all, with its own lock | As the conduit ends |
  | A link between two conduits | The conduit that opened it (*proposed*). Either side may end it | One for all, with its own lock | When it's ended, or when either conduit ends |
  | A share in a link: which spell, with which permission | The link | One for all, with its own lock | When it's taken back, or with the link |
  | A borrowed spell | The lender's Book | See Binding Pipeline | The borrower only lets go of it |
- **How we'll know:** "Its checks", below
- **State:** Built. Known differences: #415, #422 and #426. melder_design_eng found more on 2026-12-25 (#437): a
  lookup of borrowed spells that doesn't take the ward's lock, and a pull with dependencies that follows only
  what a class takes by its type. Without a ticket yet: canvas 1, 2, 4, 8, 10 and 11.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D11, D15, D33 and D48. The runs stand on #399, in melder_0's comment of 2026-12-24.
- **Still open:** 3 questions, at the end of `src_architecture_design.md`, under "Open questions: ConduitWard".

**The five link policies** (*published*, in the API reference and the lesson "Ward policies"):

| Policy | Starts a link | Is linked to | Borrows | Lends |
| --- | --- | --- | --- | --- |
| `default` | yes | yes | yes | by the spell's own permission |
| `whitelist_all` | yes | yes | yes | every spell, a blocked one as `create` |
| `block_all` | no | no | no | nothing |
| `inbound_only` | no | yes | yes | by the spell's own permission |
| `outbound_only` | yes | no | yes | by the spell's own permission |

- *Not kept today:* `block_all` only refuses to lend, and `whitelist_all` still refuses a blocked spell in the
  ordinary way (#422).
- `inbound_only` and `outbound_only` say who may start a link, and nothing about what flows afterward (*recovered*).
  With that reading, the reference, the lesson and the code agree. The text of the class `Policies` reads them as
  limits on borrowing and lending, so it changes with the texts. Read as limits on borrowing and lending, the
  reference contradicts itself: `outbound_only` would lend, and refuse everybody who asks. The texts have to say it
  plainly (#426).
- *Proposed*, where the texts are silent: a link with a `block_all` conduit is refused from both sides, because a
  link is one contract between the two. It joins no cluster. And a blocked spell counts as `create` under
  `whitelist_all`, because that is the widest mode.
- While there are contracts, also a link over which nothing is lent, `block_all` can't be set, because it would
  contradict what is lent (*published*). `whitelist_all` can't be set either (*recovered*). *Proposed:* it can,
  because it only opens more.

**The two ways to borrow** (D33; the rest is *recovered*):

| | A pull | An index link |
| --- | --- | --- |
| What is lent | One version | All versions of the index, also those that come later |
| The lender notches away | The borrower keeps its version. While it's parked, the borrower can't meld it | The borrower has the new version in the same step |
| The lender notches back | The borrower can meld it again | As with every notch |
| The permission | One for each version | One for the whole index |
| What the spell depends on | Comes along when the caller asks for it, from whoever owns it | Doesn't come along |
| Taking it back | Each version alone, or together with the spell that needed it | Only the whole index |

## How it works

This is part of the design, and not a separate account of today (the owner, 2026-12-28): the part works like this,
and the design keeps it. Where this and a line of the entry above differ, the entry counts, because it names what
the code doesn't keep. The words come from the part's canvas, which was written by reading the code at source
0.2.8346, and which the owner hasn't signed off. What stands under "What looks odd", or as still to work out, isn't
agreed as meant. It stays here to be gone over later (the owner, 2026-12-28). A number in brackets, such as (7), is
one of those points, as the canvas `canvases/conduit_ward.md` numbers them.

A *lender* owns a spell, and a *borrower* gets it over a link. With a *pull*, the borrower asks for one version of a
spell. With an *index link*, it asks for all versions, and follows the lender from one to the next. A version is
*parked* when it isn't the active one.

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
      left to the owner then, and has no ticket.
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
- **Known faults that started here,** repaired in 0.2.8358: #403, #404 and #405.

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

### The four word lists

They're texts since 2026-11-01, and numbers before. Old records with the numbers can still be read.

| Object | What it says | Who relies on it |
| --- | --- | --- |
| `Permissions` | `read`, `create` or `block`, on each spell at its bind, and on each lent version. `create` is the default | People who bind and pull. `ConduitWard` checks it at a pull, a cluster shares by it, Nexus shows it, and the Crystallizer records it |
| `Policies` | `default`, `whitelist_all`, `block_all`, `inbound_only` or `outbound_only`, on each root. An automatic world only takes `default` | People who conjure, and `ConduitWard`. The table in the design entry says what each one promises |
| `ContractTypes` | `initiated` or `received` | Only the record (15) |
| `DetailReason` | `root`, `dependency`, `manual` or `other` | Only the record (15) |

## Its checks

For **"a pull, a removal and a sever drop the objects that they concern, and don't dispose them"** (D48). A world
with a lender, a borrower, and a class of the borrower that takes something through a `SpellContract` and has
`close` as its disposal method:

1. Meld the class, then sever. `close` hasn't run, neither then nor after both conduits have ended. The next meld is
   refused.
2. Meld the class, then pull another version of what it takes. `close` hasn't run on the old object. The next meld
   gives a new one. When the borrower ends, `close` runs on the new one, once. As today since 0.2.8358 (#403).

For **"they drop no other object"** (*proposed*, not kept today):

3. The borrower has two lenders, and one class for each. Sever one link. The next meld of the other class gives the
   same object as before.

For **"a transfer takes the stored objects along"** (D16):

4. Two roots, and a `unique` that is built already. Hand the spell back and forth, while several threads meld it at
   both roots. There is one object in the end, and it's closed once. No meld fails with an internal error, and a
   refused one says that the spell is being transferred. *Today* a second object can appear, and nobody closes it.
   Melds of the spell can also freeze for good.
5. As in 4, and the constructor of the `unique` creates a child conduit. Both the transfer and the meld come to an
   end. *Today* they can wait for each other forever.
6. A class at the new owner waits for the spell, and the spell arrives by a transfer. The next meld of the class
   works, as it does after a bind. *Today* it goes on raising `UnresolvedInputError`, until `validate_resolution()`
   has run.

For **"`block_all` takes part in no contract"** and **"`whitelist_all` lends every spell"** (*published*, not kept
today: #422). Two roots, A and B:

7. A has `block_all`. `A.link(B)` and `B.link(A)` are both refused, and each error names A and its policy. A can't
   join a cluster. With `default`, all three work. *Today*, only lending is refused.
8. A has `whitelist_all`, and `Vault` is bound there with `block`. B links, and pulls `Vault` with `create`. The
   meld at B gives A's `Vault`. With `default` at A, the pull is refused. *Today* it's refused both times.
9. B pulls a spell from A, and asks for `block`. It's refused, whatever policy A has. *Today*, B gets a blocked
   spell that way under `whitelist_all`. Under `default`, the request is accepted for a spell that was bound with
   `create` or `read`. In both, B can meld it (run, #437).
10. A has `inbound_only`. `A.link(B)` is refused, and `B.link(A)` works. After that, both can borrow from each
    other. With `outbound_only`, it's the other way around. As today (#426).
11. A child conduit of the borrower has melded the class. Sever, link again, and pull again. The child conduit hands
    out the same object as before, and the borrower itself builds a new one. As today (D48).
12. The lender ends, and the borrower goes on. The borrower's object isn't closed, neither then nor at the
    borrower's end. As today (D48).

melder_design_eng ran 13 to 19, 22, 26 and 27 on 2026-12-25 (#437). 15, 16, 26 and 27 came out otherwise than read,
and stand corrected below. 25 couldn't be checked.

For **"with `read`, a borrower can only use what is there"** (*published*, not kept today):

13. The borrower pulls a `unique` and a `many` with `read`. Until the lender has built the `unique`, its meld at the
    borrower is refused, and the error names the permission. Then the borrower gets the lender's object. The `many`
    is refused every time. With `create`, all of it works. *Today*, all of it works with `read`, too. *Open,* until
    the owner has answered.

For **"an index link lends no version whose own permission is too small"** (*proposed*):

14. An index has an active version that was bound with `create`, and a parked one with `block`. The borrower links
    the index with `create`, and the lender notches to the second one. The borrower's next meld is refused, and the
    error says why. The lender's own meld works. After a notch back, the borrower can meld again. *Today*, it gets
    the blocked version.

For **"every borrower hears of a change at its lender"** (*proposed*):

15. One lender, and four borrowers by index link. The lender notches back and forth, while borrowers end and new
    ones link. After each notch, every borrower that is still there has the new version, and no notch fails with an
    internal error. *Today*, a notch can fail with an internal error at its start when a borrower ends (#479). That
    it can stop in the middle is from reading only.

For **"after a failed pull, nothing has changed"** (*recovered*, not kept today):

16. The borrower has a link to A and one to B, and nothing is lent over the one to A. It pulls a spell from B
    with its dependencies, and it holds one of those already, with another permission. The call is refused. Both
    links are still there, and nothing new is lent. As today since 0.2.8358 (#414). With a blocked dependency,
    the call is refused before anything has changed, as it should be.
17. One version of an index was pulled with `read`. The borrower links the whole index with `create`. The call is
    refused. The version that was pulled is still lent, and nothing else of the index is. *Today*, a part of the
    index stays lent.

For **"an index link does the same as a pull"** (*proposed*):

18. The borrower links the index of a first lender, and melds a `unique` that is built on it. It ends that index
    link, and links the index of a second lender. The next meld gives a new object, built on the second lender's.
    *Today*, it's the old one.
19. One version is pulled by itself. Then its index is linked, and the index link ends again. The version that was
    pulled is still lent. *Today*, it's gone.

For **"whoever asks about a version gets the answer for that version"** (*proposed*). The borrower has pulled a
version, and the lender has notched to another one:

20. The check of the contract says that it's valid. The list of all borrowed spells comes without an error. Asking
    for the pulled version gives that version. *Today*, the first says no, the second raises, and the third gives
    the active version or nothing (run on 2026-10-18).
21. The borrower takes the pulled version back. A class that borrows something else still gives the same object.
    *Today*, it's a new one (run on 2026-10-18).

For **"when a parent ends, all its children end, and all failures are raised together"** (*published*):

22. Two children, each with an object whose `close` raises. End only the children. Both have ended, and one error
    has both failures. *Today*, the call says nothing, and only the log has them. When the parent itself ends, both
    are raised, as today.

For **what the borrowers get after a transfer** (with `force_unshare=False`, signed on 2026-12-30, D86; by
default, it's #557). Three borrowers: one has pulled the active version, one a parked version, and one has linked
the index:

23. Hand the spell over. None of the three borrows it any more, the next meld of each is refused, and the call names
    all three. *Today*, the second and the third stay with the old owner.
24. The same with `force_unshare=False`. All three borrow from the new owner now, in the same way and with the same
    permission, and hear of its next notch. A borrower that the new owner can't lend to makes the call refuse
    before anything changes. *Today*, all three stay with the old owner.
25. The spell is shared in a cluster that both owners are in. With `force_unshare=False`, the members have it from
    the new owner afterward. When the new owner isn't a member, they no longer have it. *Today*, they stay with
    the old owner. Without that option, they've lost it, and the
    cluster still lists it under the old owner.

For **"after a failed transfer, everything is as it was"** (D16) and **"the call says what it has done"**
(*proposed*):

26. A transfer fails after the borrowers have lost the spell. Each one has it back with the permission that it
    had, and the share of a cluster still counts as one. One incident is open. As today since 0.2.8355 (#475).
27. `include_dependencies=True`, and one of the dependencies can't be moved. The spell has moved, and the call names
    the dependency that stayed. *Today*, the call names nothing. When the dependency's own transfer fails inside the
    move, that one opens an incident of its own. Only a failure in its first check leaves no trace (run, #437).

For **"a transfer marks every spell that it affects"** (*proposed*):

28. The moved spell is built on another one. The new owner lends it to a borrower, and then the other one is
    notched. The next meld at the borrower checks again. *Today*, it doesn't, until the moved spell is notched or
    bound again (from the record of 2026-10-16).

For **"two root conduits of the same dynamic world can link"** (*published*):

29. Link two conduits, and link them again. The second call changes nothing. Then link one to itself, to a child
    conduit, and to a conduit of another world. All three are refused, and nothing has changed. As today.

For **"everything releases its references"** (D64), *proposed*:

30. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
    that it held. The weak reference is dead: nothing in Melder holds it. Not run.
