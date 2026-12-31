<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitWard and Contracts, what a lender blocks

- **Signed off:** 2026-12-30, #569, by the owner in the architect's chat. Lines marked (the owner) are answers of
  that day; lines marked (signed) were the architect's proposals. Rows 15 and 16 were agreed after the sign-off, the same day.
- **Worked in:** Nothing yet.
- **Comes from:** #569, D90, D91, and the owner's answers of 2026-12-30.
- **Builds on:** `565_borrow_all` and the repair of #568.

## Where a block is said

A block is the lender's, and the lender chooses how much it covers: one spell id, several, or a whole index (the
owner). An index is a group of spells under one address, of which one is active: versions of one class, or
different classes to choose from. Today a block covers one spell, and it's said once, when it's registered.

| Where it's said | One spell, today | A whole index, new |
| --- | --- | --- |
| `bind`, on a Spellbook or a conduit | `permissions="block"` | an option beside it (the owner) |
| `ensure_bound`, on a Spellbook or a conduit | `permissions="block"` | the same (the owner) |
| `bind_inactive`, on a Spellbook or a conduit | `permissions="block"` | the same (the owner); it stops the older versions being lent, too |
| `SpellBinder.with_permissions` | `"block"` | the same (the owner) |
| `scan_bind`, for a scan | `permissions="block"` | the same (the owner) |
| A call on the conduit, at any time | new: block one spell id or several, and nothing else (the owner) | block the whole index of any of its ids (the owner) |

The names of the option and of the calls aren't chosen yet.

## Where a block is checked

One check decides what may go over a link, and every way of lending goes through it: one spell, a list, an index with
its later versions, a pull with its dependencies, borrow all, a cluster, a transfer that keeps loans, and a load.

## The one rule

The narrower setting wins (the owner): a spell's own setting beats its index's, and an index's beats the whole
conduit's policy.

- `block_all` lends nothing, except what is whitelisted.
- `whitelist_all` lends everything, except what is blocked. Today it lends blocked spells too; that changes, also
  for borrow all (#565, row 2).
- The same spell, or the same index, is never both blocked and whitelisted: the second call raises.

## What changes, for a part that has an entry

New statements under "Promises".

| # | It will say | Whose |
| --- | --- | --- |
| 1 | A lender can block a whole index: no member of it is lent, by its id or by the index, also one added later. | the owner (D91) |
| 2 | It can be said where a version is registered, and by a call on the conduit at any time. | the owner |
| 3 | Blocking takes the access away at once from every borrower that holds it, also one that borrows all, and a meld there says that the lender blocks it. | the owner |
| 4 | When the block is taken off, every borrower that had it has it again by itself, with no new borrow. | the owner |
| 5 | A blocked index stays blocked after a transfer, and in a saved world. | signed |
| 6 | Only the conduit that owns the spell can block its index. | signed |
| 7 | A lender can also block one spell id, or several, by a call at any time. The rest of the index is still lent. | the owner |
| 14 | What a borrower gave up while it was blocked, by removing it or ending the link, doesn't come back. | signed |

**Stays:** blocking one version works as today. A lender's own melds are never touched by a block. Taking an index
by hand while the lender's active version is blocked is refused, and borrow all takes it and waits (run on
0.2.8386).

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New, changed or gone |
| --- | --- | --- |
| 1 | The lender blocks an index. A borrow of any version of it, by id or by index, is refused; borrow all leaves it out; a version bound later isn't lent. | New |
| 3 | A borrower holds it, and the lender blocks the index. The borrower's meld is refused and says why. The lender's works. | New |
| 4 | The block is taken off. The borrower's next meld works, with no new borrow. | New |
| 7 | The lender blocks two spells of an index. A borrower of the index gets the others, and those two not. | New |
| 5 | The spell is transferred, and the world is saved and loaded. The index is still blocked. | New |
| 14 | A borrower has it, the lender blocks it, the borrower ends the link, and the block is taken off. The borrower has nothing. | New |

## Whitelisting single spells

There is none today: only the policy `whitelist_all`, for a whole conduit.

| # | It will say | Whose |
| --- | --- | --- |
| 8 | A lender can whitelist single spells. Under `block_all`, those can be borrowed, and nothing else of it. | the owner |
| 9 | A spell is blocked or whitelisted, never both. Blocking a whitelisted spell raises, and so does whitelisting a blocked one; the error says to take the other off first. | the owner |
| 10 | A whole index can be whitelisted the same way, by any of its ids. | signed |
| 11 | A whitelist only opens lending: the conduit can be linked for what it lends, and otherwise stays `block_all`. | signed |
| 12 | `whitelist_all` doesn't lend what is blocked. | the owner |
| 13 | A whitelisted spell is lent also when its index is blocked. The rest of the index isn't: while another of its spells is active, a borrower of the index has nothing. | the owner |
| 15 | A whitelist is saved with the world, as a block is. | the owner |
| 16 | A whitelist moves with a transfer, as a block does. | the owner |

| Promise | The check that fails when it's broken, with the expected results | New, changed or gone |
| --- | --- | --- |
| 8 | A `block_all` lender whitelists one spell. A borrower can borrow that one, and no other. Borrow all gives it alone. | New |
| 9 | Whitelist a blocked spell, or block a whitelisted one. Each raises, and nothing changes. | New |
| 12 | A `whitelist_all` lender blocks a spell. A borrower can't borrow it, one at a time or by borrow all. | Changed |
| 13 | Whitelist one spell and block its index. A borrower of the index has that spell while it's active, nothing while another is, and it again after a notch back. | New |
| 15 | A `block_all` lender whitelists a spell, a borrower takes it, and the world is saved and loaded. The spell is still whitelisted, and the borrower has it. | New |
| 16 | The whitelisted spell is transferred. The new owner lends it under `block_all`. | New |

## Why

- Blocking a version at a time can't keep a borrower away from what comes later in an index.
- Turned down: that one blocked version blocks its index. Then a version couldn't be blocked by itself (D91).
