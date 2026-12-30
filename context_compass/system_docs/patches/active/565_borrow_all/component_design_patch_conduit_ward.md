<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitWard and Contracts, borrow all

- **Signed off:** 2026-12-30, #565, by the owner in the architect's chat, with the lines on blocking added (rows 11
  and 12). Rows marked (the owner) are answers of that day; rows marked (signed) were the architect's proposals.
  The section "Every way a spell comes into a lender" was added later, and is a draft where it says (*proposed*).
- **Worked in:** Nothing yet.
- **Comes from:** #565, and the owner's answers there of 2026-12-30.
- **Builds on:** Nothing. The same option for a cluster is #518, and comes after this.

## What changes, for a part that has an entry

All of these are new statements under "Promises". No line that is there today changes.

| # | It will say | Whose |
| --- | --- | --- |
| 1 | A borrower can **borrow all** from a conduit that it's linked to: every spell that the lender has, and every spell that it gets later. The borrower asks. A lender can't switch it on. There are two ways, as for one spell: borrow all **indexes**, which the guides tell people to use, or borrow all **spell ids** (D33). | the owner |
| 2 | Borrow all gives what asking for each spell would give. A spell that the lender blocks stays out (rows 11 and 12). A lender that is `whitelist_all` lends its blocked spells as well, as today. | the owner |
| 3 | Each spell comes with the permission that was asked for, or with its own when that one is lower. | signed |
| 4 | With indexes, a borrowed spell follows its notches: the borrower gets the new version (D33). With spell ids, every version is lent, active or not, also one added later, and a version is melded only while it's the active one. | the owner |
| 5 | Only what the lender owns is lent, not what it has borrowed itself. | signed |
| 6 | A spell that the lender binds after conjure is lent before the bind returns, and a class of the borrower that waits for it is told. | signed |
| 7 | When a borrower can't be given such a spell, the bind stands, and its error says who didn't get it. | signed |
| 8 | Only a late bind of a conduit that somebody borrows all from does extra work. No other bind changes, and no warm meld. | the owner (late binds); D18 |
| 9 | When the borrower ends borrow all, or the link ends, everything that came by it goes back. What was asked for one at a time stays. | signed |
| 10 | A spell that is transferred to such a lender is lent like a late bind. One that is transferred away follows D86 and D87, like any loan. | signed |
| 11 | A lender chooses what it blocks: one version, by its spell id, or a whole index, with every version of it, now and later. `block_all` still blocks a whole conduit. More ways may follow. | the owner (D91), #569 |
| 12 | A borrowed index hands over no version that the lender blocks. While such a version is active, the borrower has nothing in its place, and the error says why. | the owner (D90), #568 |
| 13 | Removing one spell by hand while borrow all is on is refused, with an error that says to stop borrowing all first. | the owner, #565 |
| 14 | Borrow all is saved with the world, and a load switches it on again. | the owner, #565 |

**Stays:** the lender cleans up its spells as today, and each one leaves every borrower, without an error for it
(row 13 is about the borrower's own removal). A link by itself lends nothing. Borrowing one spell or a list works as today, and an index too, but for row 12. An address still
has one active spell in a world (D84), so what arrives can't clash with a name.

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New, changed or gone |
| --- | --- | --- |
| 1 | The lender has two spells. After borrow all, the borrower melds both. It binds a third after conjure, and the borrower melds that one too. | New |
| 2 | The lender has a spell bound with `block`. The borrower can't meld it. With a `whitelist_all` lender, it can. | New |
| 4 | The lender notches. The borrower's next meld gives the new version. | New |
| 5 | The lender has borrowed a spell from a third conduit. The borrower of all doesn't get it. | New |
| 6 | A class of the borrower needs a spell that isn't bound yet. The lender binds it. The next meld of the class works. | New |
| 9 | Ask for one spell by hand, then borrow all, then end borrow all. The one asked for by hand still melds; the others don't. | New |
| 11 | The lender blocks an index. No version of it can be borrowed, by id or by index, also one that is bound later. | New |
| 12 | The borrower takes an index, and the lender notches to a blocked version. The borrower's meld is refused, and says why. After a notch back, it works. | New |

## Every way a spell comes into a lender

Read in the code on 2026-12-30. A spell gets into a Book only by a bind, by `bind_inactive`, or by a transfer. The
other calls move or select what is there. A blocked version never comes (row 12).

| What happens at the lender | Borrow all indexes | Borrow all spell ids |
| --- | --- | --- |
| Switching borrow all on | every index | every version of each spell, active or not (the owner) |
| A bind after conjure: `bind`, `ensure_bound`, `scan`, from a conduit or a room | lent | lent |
| `bind_inactive`: a new version of a spell, not active | comes with the index, not active | lent, not active (the owner) |
| A transfer into the lender | lent | every version is lent (the owner) |
| `add_to_spell_index`: a version moves to another index | follows: it goes from one and comes with the other | nothing changes: what is held stays held |
| `remove_from_spell_index`: a version gets an index of its own | the new index is lent; nothing of it is active | nothing changes: what is held stays held |
| `notch_spell`: another version becomes active | follows the notch | melds the new active version too, since it holds every version |

A load isn't in the table: it builds the lender again, and then switches borrow all on.

**Not settled:** how a lender says that an index is blocked. It stands in `src_architecture_design.md`, under
"Open questions: ConduitWard", and is needed before row 11 is built.

## From which day it counts

Nothing that exists changes: a link without borrow all behaves as today.

## Why

- A root that registers things while it runs can't be shared with today, unless somebody lends each new one by hand.
- The borrower asks, because sharing is a pull: a conduit holds only what it asked for (the owner, 2026-12-30).
- Turned down: the lender switching it on, which would give a conduit spells that it never asked for.
