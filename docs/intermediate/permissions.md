# Link, pull, and choose permissions

Prerequisite: [dynamic mode and linking](dynamic-linking.md). A link creates the
relationship between two conduits. The borrower then requests a particular spell
from the conduit that owns it, using `add_spell_to_contract(...)`.

## The caller is the borrower

Keep these roles visible in your code:

1. The owner binds a spell and keeps its returned ID.
2. Both books conjure named conduits in the same dynamic world.
3. The conduits link.
4. The borrower names the owner and spell ID when it pulls the spell.
5. The borrower resolves through its own conduit.

An open link alone does not select the spells to share. The explicit pull is the
boundary where the request names both its target and permissions.

## A borrow brings the parts

A borrower builds only with what it holds. When you borrow a class, the parts that it's
built with come along:

```python
with borrower.transaction("link", conduits=[borrower, owner]):
    borrower.add_spell_to_contract(spell_id=report_id, conduit=owner)  # and the Database it takes
report = borrower.meld(Report)
```

A part that the owner blocks, or that can't be lent, refuses the borrow.
`link_dependencies` says how the parts come:

| `link_dependencies` | What the borrow does |
| --- | --- |
| `None`, the default | Brings the parts you don't hold. One you hold already stays as it is |
| `True` | The same, and refuses when you hold a part with another permission |
| `False` | Borrows the class or index alone, so a meld needs its parts borrowed or passed by name |

`add_index_to_contract` takes it too, and brings the parts of the active version only.

While you don't hold a part that a borrowed class would be built with, its meld is refused and
names the part: one that the owner bound or borrowed after your borrow, an item added to a list
that the class takes, a provider that the owner holds for a `SpellContract`, or a version that
the owner notched in. Borrow that part, by its id or its index, or pass the parameter by name
with `override=`. A borrow by id is that one version; to follow a part's notches, borrow its
index.

Giving a borrowed class or index back leaves the parts borrowed.
`remove_root_from_contracts(root_spell_id=...)` gives the class and its parts back together.
An object that's already there is handed out without building, so none of this stops it.

## Match access to the operation

The saved permission lessons compare `create`, `read`, and blocked sharing.
`create` allows construction through the contract; `read` is the more restricted
resolution path. Check whether the provider's instance exists before treating a
read request as permission to construct one. Follow the lesson's reported outcome
and refusal path rather than assuming every permission produces the same result.

Use [SpellContract](late-binding.md) when the object you are constructing declares
a dependency that will arrive over this relationship.

## Borrow a whole index

`add_index_to_contract(index=..., conduit=owner)` borrows every version of one spell,
and the borrower follows the owner's notches. The owner checks each version before it
goes over the link: one bound with `block`, or with less than the link asks, is not
handed over. While such a version is the active one, the borrower has nothing in its
place, and the meld says so. A notch back gives the earlier version again.

## Block or whitelist

The owner can say, at any time, what it lends:

```python
owner.block_spells(spell_ids=[spell_id])         # never lent, until unblock_spells
owner.block_spell_index(spell_id=spell_id)       # every version of the spell, also new ones
owner.whitelist_spells(spell_ids=[spell_id])     # lent even when the owner is block_all
owner.whitelist_spell_index(spell_id=spell_id)
```

A block takes the spell away from every borrower at once, and their meld says the
owner blocks it. `unblock_spells` or `unblock_spell_index` gives it back, with no new
borrow. `block_index=True` blocks a spell's index as it is bound. A spell bound with
`permissions="block"` stays blocked. What is said about one spell beats what is said
about its index, which beats the conduit's policy.

## Giving a loan back

`remove_spell_from_contract(...)`, `remove_index_from_contract(...)`,
`stop_borrowing_all(...)` and `sever_link(...)` end loans. What you've built from a
loan and keep stays usable, and nothing new is built from it. See
[what a borrower keeps when a loan ends](ownership.md#what-a-borrower-keeps-when-a-loan-ends).

Unlinking an index takes only what the index brought: a version that you also borrowed by
hand, or that a cluster or a dependency lends, stays until that loan ends.

## Borrow all

A borrower can take everything a linked conduit owns, and everything it binds later:

```python
borrower.borrow_all_indexes(conduit=owner)      # the one for general use
borrower.borrow_all_spell_ids(conduit=owner)    # every version, each by its spell_id
borrower.stop_borrowing_all(conduit=owner)      # gives back what borrow all brought
```

- It takes what the owner has at that moment, every version, and what it gets later: a
  bind after conjure, `bind_inactive`, or a transfer in. Only what the owner owns is
  lent, never what it borrowed itself.
- Each spell comes with the permission asked for, or with its own when that is lower. A
  blocked spell never comes.
- By index the borrower follows the owner's notches and index moves. By spell ID it
  holds every version and melds the one that is active at the owner.
- While it is on, single loans from that owner can't be given back. Stopping takes
  back exactly what borrow all brought, and what you borrowed by hand stays. Ending
  the link takes back everything.
- It is saved with the world, and a load switches it on again.
- A later bind that a borrower can't be given still binds, and raises an error that
  names each borrower and why.
