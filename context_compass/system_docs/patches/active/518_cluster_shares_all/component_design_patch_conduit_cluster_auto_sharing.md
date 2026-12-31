<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: ConduitCluster Auto-Sharing, a cluster that shares everything

- **Signed off:** 2026-12-30, #518, by the owner in the architect's chat. Lines marked (the owner) are what the owner
  said that day; lines marked (signed) were the architect's proposals.
- **Worked in:** Nothing yet.
- **Comes from:** #518.
- **Builds on:** `565_borrow_all`, `569_block_an_index`, and the part's entry as `436_conduit` drafts it.

## The job

Conduits in a sharing cluster have what each other registers, without anybody linking them or writing contracts, for
as long as they are members. Today a join makes no link, and shares only the spells that are unique per cluster,
between members that were linked by hand.

## Promises

| # | It will say | Whose |
| --- | --- | --- |
| 1 | Sharing everything is an option of a cluster, and not the default: a cluster made without it works as today. | the owner |
| 2 | A newcomer gets every spell that each member owns, and each member gets every spell of the newcomer, also one bound later. Nobody writes or keeps a contract. | the owner |
| 3 | What a member blocks stays with it, by the rules of borrow all and blocking: the narrower setting wins. | the owner |
| 4 | It's the index that is shared, so members follow a notch and a transfer. | signed |
| 5 | A member that leaves loses what it got, and the others lose what it gave. A deleted cluster takes it all back. | the owner |
| 6 | What two members had shared by hand stays. What was built with a spell that is gone isn't handed out again, and Melder doesn't close it (D48, D85). **Replaced by the owner on 2026-12-31, once built:** what is in your own creations stays usable (`583_several_clusters/sdd_links.md`, Settled). | signed, as clusters do today |
| 7 | A request that names no binding, with two to choose from, is a validation error, as today (D9). Whoever wants one names it, with a `SpellMap`. | the owner |
| 8 | Meld catches it: when sharing leaves a member's class with two to choose from, the next meld of that class raises and names both (D9, D13). Conjure needn't. | the owner |
| 9 | A `block_all` conduit may join, and gives only what it whitelisted. Today it can't join. | the owner |
| 10 | A join honours each member's link policy and leaves it as it is: a pair is linked only in a direction that both allow. So two `inbound_only` members, or two `outbound_only` ones, get nothing from each other. The policies say who may start a link: a linked member gives as well as takes. | the owner |
| 11 | In this design a conduit is in one cluster at most, as today. More than one is wanted, and is designed after this has landed. | the owner |
| 12 | A saved world keeps the kind of the cluster and its members, and a load shares again (D30). | the owner |

Agreed with the plan of the build (#584), the same day:

| # | It will say | Whose |
| --- | --- | --- |
| 13 | Meld raises for two providers on any borrowed copy: from a sharing cluster, borrow all or a loan by hand. | the owner |
| 14 | On a sharing cluster, `add_and_share_spell` and `remove_and_strip_spell` are refused, and say to block instead. | the owner |
| 15 | A single spell that the cluster shares can't be given back, as under borrow all. | the owner |
| 16 | The room command that creates a cluster keeps making the kind of today. | the owner |

**Lifetimes across members,** as they work over links today: a `unique` is its owner's one object for everybody; a
`unique_per_conduit` is one for each member; a `many` is new every time; a unique per cluster is one for the cluster,
with a leader, as today.

**What people see:** a join gives everything, or raises at its end and names who didn't get what. The newcomer is a
member all the same.

## How it's kept

The cluster links the newcomer with each member where no link is there, and switches borrow all by index on, both
ways, as its own. So a leave takes back only what the cluster brought, and late binds, notches, blocks and transfers
need nothing new.

A link that the cluster starts is marked as its own and saved with the world, so that a leave cuts only what the
cluster made. In a load, a join makes no link that the saved world didn't have: a load holds some link policies back
until the clusters have joined (#575), and a join must not link what the running program refused.

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New, changed or gone |
| --- | --- | --- |
| 2 | Five conduits join, none linked. A class of one that needs two others' spells builds. A spell bound later reaches all. | New |
| 3 | A member blocks a spell. No other member can meld it. | New |
| 5 | A member leaves. It can't meld what it got, the others can't meld what it gave, and all their own still work. | New |
| 8 | A member's class that asks without a name was melded before the share brought a second provider. Its next meld raises. With a `SpellMap` that names one, it melds. | New |
| 9 | A `block_all` member with one whitelisted spell joins. The others can meld that one only, and it melds theirs. | New |
| 10 | Two `inbound_only` members and a default one join. The two get the default one's spells and not each other's, and the join names them. | New |
| 12 | The world is saved and loaded. Every member melds what it could before. | New |

## What was run

At 0.2.8386, by hand, with links and borrow all by index in place of a cluster:

- Five conduits, linked and borrowing from each other both ways, worked: needs across members were met, a blocked
  spell stayed out, a late bind reached the others, and a member that cut its links had nothing of theirs.
- 20 members with 20 spells each: all the joins took 0.27 s together, the last one 0.03 s, a late bind 3 ms. Nothing
  larger was measured.
- **Two providers (rows 7 and 8).** A member had a consumer of a Protocol that one spell of its own answered. Another
  member shared a second one. The consumer went on working until the next recheck, and from then on it was broken. A
  consumer bound afterwards was broken at once.
- **Link policies (row 10),** every pair of the five, at 0.2.8387: only two `inbound_only`, two `outbound_only`, and
  any pair with `block_all` can't be linked. Once linked, both sides can borrow. A policy set after the link leaves
  the link, and late binds still flow over it.

## Why

- Turned down: that the cluster goes on lending spell by spell, as it does today. Then a notch and a later bind
  would need their own repair each (the two known differences of the part).
