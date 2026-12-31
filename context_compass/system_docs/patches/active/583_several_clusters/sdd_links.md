<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# SDD: links between conduits, and what holds them

- **Signed off:** The rule under "The rule", by the owner on 2026-12-31 (#598). The rest says how things are today, and
  needs no sign-off (melder_architect). It changes no code.
- **Comes from:** #583, and point 4 of #598.
- **Built:** the link rule (0.2.8400) and a borrower's parts (0.2.8401), worked into the component design on
  2026-12-31 as D97 to D99. The two sections "today" below describe links before 0.2.8400. Open: #604.
- **Checked at:** commit e1f936e84. "Run" means that a script did it. "Read" means that the code says so.

## What a link is

One record for each pair of conduits, shared by both sides. It carries what each side lends:

| On the link | What it is |
| --- | --- |
| Loans of versions | One entry per version, with its permission and who asked: your own borrow, a dependency, a cluster |
| Index links | One entry per borrowed index. The borrower follows the lender from version to version |
| Borrow all | A switch per way of borrowing everything |
| Share-everything switch | One per cluster that shares everything |
| Two marks | Which one cluster made the link, and whether only a borrow with dependencies made it |

Nothing on it says that you made it with `link()`. A link with neither mark is one that no cluster ends by itself.

## Who makes a link today

| Path | Mark it gets | Known by |
| --- | --- | --- |
| `link()`, on a conduit or in a room | None. On a link that's there, it takes both marks off | Read |
| A borrow with its dependencies, to a conduit that owns one | Made by a borrow | Read |
| A join into a share-everything cluster, where no link is there | That cluster's name | Run |
| A transfer, to give a loan back or to lend a cluster's spell from the new owner | None | Read |
| A load | The saved marks | Run |
| A plain cluster | It never makes one. It lends over links that are there | Run |

## Who severs a link today

A link counts as empty when it has no loan of a version, no borrow-all switch and no share-everything switch.
Index links aren't counted (fault 1).

| Path | Severs the link | Asks who made it | Known by |
| --- | --- | --- | --- |
| `sever_link()`, and the end of a root | Always | No | Read |
| Giving loans back by hand | When that empties it | No | Run |
| Releasing a root spell's loans | When it took the last one | No | Read |
| A leave from a plain cluster | When taking back the cluster's loans empties it | No | Run |
| Deleting a plain cluster | When empty and made by a borrow | Yes | Read |
| A leave or a deletion, share-everything | When empty and made by that cluster | Yes | Read, run |
| `stop_borrowing_all`, unlinking an index, cleaning up a version | Never | No | Read |

When a share-everything cluster leaves a link that still has something on it, the cluster's mark comes off, and the
link stays from then on as if you had made it (run).

**What was there before a join,** after the member leaves again (run):

| Before the join | Share-everything cluster | Plain cluster |
| --- | --- | --- |
| A link with nothing of the cluster's over it | Stays | Stays |
| A link that the cluster lent over | Stays | Severed, unless something else is on it. The guide says so |

## What a leave undoes, and what it keeps (run)

| What a member did or got while it was in the cluster | After it leaves |
| --- | --- |
| A link that it made with `link()` | Stays, with the rule below. Today a plain cluster can sever it |
| A spell that it borrowed by hand | Stays |
| What the cluster lent it | Taken back |
| An object of its own built with a lent spell, share-everything | Not handed out again today. The rule says it should be |
| The same, plain cluster | Handed out again, as the rule says. With a `SpellContract` parameter it isn't today |
| An object that its code already holds | Keeps working |
| What the store of a cluster with a leader holds | Stays there until it's purged (#598) |

## What a borrower keeps when a loan ends (run, 2026-12-31, #603)

The rule is under "Settled". This is what the code does today. After every way a loan ends, a meld of the lent spell
raises `KeyError`, and nothing new is built from it (`UnresolvedInputError`). What the borrower stored before (`unique`, `unique_per_conduit`,
`unique_per_conduit_lineage`, `unique_per_spell_space`), a child scope's stored objects and what a cluster's shared
store holds while the conduit is in it stay. The end of a loan closes nothing of the borrower's, but a kept object
can hold one closed since: a deleted cluster's shared object (run), or the lender's at its end (D48).

| The loan ends by | A stored object that takes it by type | A `SpellContract` consumer | A spell space's |
| --- | --- | --- | --- |
| Give-back by hand, borrow all ending, severed link, lender's end, plain leave or deletion | Handed out | Not handed out | Handed out |
| A borrowed index removed, a released root, the lender cleaning up the spell | Handed out | Handed out | Handed out |
| Leaving or deleting a share-everything cluster (deletion read) | Not handed out | Not handed out | Handed out |

Two places differ from the rule today: a `SpellContract` consumer after the ways in the first row, and a
share-everything cluster's leave or deletion (#604).

**As a part of something new** (run, 2026-12-31): after the loan ends, a new class that needs the borrower's own stored
object is built with that object, whether it was bound before the end or after. A new class that needs the lent spell
itself isn't built (`UnresolvedInputError`), also where the borrower has stored a copy of it. Where a stored object
isn't handed out today (the two differences above), what needs it fails as well.

## Faults found

1. **An index link doesn't keep its link** (run, #601). A borrower follows an index, and no version of it may be
   lent right now: the active one was bound with `block`, and the old one was cleaned up. Giving any other loan on
   that link back severs the link and drops the index link, with no error. Without the give-back, the borrower gets
   the next lendable version. With it, it gets nothing, and isn't told. Every path that asks "is it empty" does the
   same (read).
2. **A give-back can sever a link that a plain cluster counts on** (run). Two members, linked by you. One borrows a
   spell by hand and gives it back, and the link is severed. The cluster's next share says nothing and doesn't arrive.
3. **With several clusters, one name isn't enough** (melder_1's trials on #583, on a copy). Leaving one cluster can
   sever a link that the other needs before it has lent over it. A link made by the first cluster stays empty for good
   when that one is left first.
4. **Not a fault** (#588, closed as not planned on 2026-12-31). A conduit builds a class of its own that takes a
   borrowed spell by its type, the loan goes, and the next meld hands out the same object again. The owner wants
   that, as melder_1 reported it. A `SpellContract` parameter is let go of, and so is everything in a
   share-everything cluster (run). The guides still say that such an object isn't handed out again.

Faults 2 and 3 go away with the rule below. Fault 1 is a repair of its own.

## The rule (the owner, 2026-12-31): a link knows who holds it

- **You** hold a link from your `link()` until your `sever_link()`.
- **A cluster** holds the link between two of its members. A share-everything cluster makes it when it has to. A plain
  one holds a link that is there, also before it has lent anything over it.
- **A borrow** that had to make the link holds it while something of it is on it.
- A link is severed when its last holder lets go and nothing is on it, index links included. `sever_link()` and the
  end of a root sever it whoever holds it, as today.

How it's kept (melder_architect): a link that only a transfer made isn't yours. It's held by whoever held the one that
it replaces, or by the cluster that it was made for.

| Case | Today | With the rule |
| --- | --- | --- |
| You link, borrow, give back | Severed | Stays |
| You link, a plain cluster lends, you leave | Severed | Stays |
| You link, join a share-everything cluster, leave | Stays | Stays |
| A cluster made it, you leave | Severed | Severed |
| Two clusters hold it, you leave one | Can be severed under the other | Stays |

**What gets better:** one sentence answers every case. Your link stays until you sever it, and a cluster's link goes
when no cluster needs it.

**What could break, and for whom**

- A program that counted on a give-back or a leave to sever its link. The link stays in `get_links()`, and the two can
  borrow from each other again without a new `link()`.
- `block_all` is refused while a conduit has any link, an empty one too. A program that gave everything back has to
  call `sever_link()` first (read).
- A saved world records one cluster name and one mark for a link. If the rule needs more than that, the record changes,
  and Melder migrates nothing (D69). The plan says which: a cluster's hold can be worked out from who is a member.

**How we'd notice:** a check for each row of the two tables, that reads the links afterward and that a later share
arrives.

**Way back:** the rule sits where a link is severed. The changed saved record is the part that can't simply be taken
back.

**Smallest step first:** count index links as something on a link (fault 1). It needs no new rule.

## Settled

- A link that you made with `link()` stays until you call `sever_link()` (the owner, 2026-12-31).
- What a conduit has in its own creations stays usable after a loan ends, in every kind of cluster and however the
  class took what was lent. An error comes only when something new would have to be made from it (the owner,
  2026-12-31). *Differs today:* after a share-everything cluster's leave, and with a `SpellContract` parameter, it
  isn't handed out. Both need a code change. That replaces the line accepted on #527 (D85) and row 6 of #518.
- A loan that ends takes away the lent spell as a part: it can't be asked for and isn't built into anything new,
  also where the borrower holds a copy. The borrower's own objects stay usable, also as parts. Passing an object that
  you still hold as an `override` is fine (the owner, 2026-12-31; run in all three kinds of setup).
