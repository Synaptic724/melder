# Named conduits, ownership transfer, and severing

Prerequisite: [links and permissions](permissions.md). Names make dynamic conduits
discoverable through their frame's cloud. They also make a useful application
vocabulary: `platform`, `services`, and `workflows` can identify independently
owned parts of a system.

## Find the owner

The cloud lessons show lookup of already-created named conduits. Choose a distinct
name for each root in the same frame. A fresh root still comes from a fresh book;
lookup does not create a second root for an existing book.

## Transfer stewardship

`transfer_spell_ownership(...)` moves stewardship to the target conduit and returns
a report. By default (`move_creations=True`, since 0.2.8239) the objects the old
owner's creations hold for the spell move with it: a `unique` stays one object,
served by the new owner and disposed when the new owner is cleaned up. The
`many` dependencies a moved object was built with do not move: they belong to
the conduit or spell space that built them and are disposed when it ends. With
`move_creations=False` those objects leave the old owner's
creations without being moved or disposed, and the new owner builds its own. A managed
spell can't be transferred like that while one of its objects is out. A
transfer disposes nothing, with one exception for a
[managed pool that was left behind](managed-spells.md#change-settings-or-move-a-pool).
The saved lesson requests `move_creations=True`,
inspects the report, and resolves from the new home. Read that report when
diagnosing a transfer; sharing and moving ownership have different lifecycle
consequences.

**The target has to be another root conduit.** Only a root owns spells, so a
transfer to a child conduit is refused, and so is one to the owner itself.

**What borrowers get.** A transfer decides the loans too. By default
(`force_unshare=True`) every loan made by hand ends: a loan of a version, of a
parked version or of the whole index, and the borrower has to link to the new
owner and borrow it again. With `force_unshare=False` every borrower holds it
from the new owner afterward, with the same permission, over a link made the way
the old one was, and what it has built stays. A borrower that the new owner
couldn't lend to refuses the whole transfer before anything changes: the new
owner is `block_all`, or the policies refuse the link (`inbound_only` starts no
link, `outbound_only` takes none). The error names each such borrower.

A cluster's loan follows the spell in both modes: the cluster lends it again from
the new owner when that one is a member, and lists it as who shares it; otherwise
its members no longer have it, and the report's `cluster_members_without_it`
names them. In both modes the new owner keeps no loan of its own spell.

**A transfer never replaces an object.** The new owner's own `many` objects stay
beside the ones that arrive. When both conduits have built their own object of a
`unique_per_conduit` spell, there is room for only one, so the transfer raises a
`RuntimeError` and nothing has changed. The error names your ways out:

- Purge one of the two with `purge(spell_id=...)`, which disposes it, and transfer
  again.
- Transfer with `move_creations=False`. The new owner keeps its own object, and
  nobody disposes the old owner's any more. Purge that one first if it has
  something to close.

A transfer hands over stewardship, not a working setup. The spells the
transferred spell depends on stay with the old owner unless
`include_dependencies=True` moves the direct ones, so expect the new owner to
start out broken once the old owner tears down: its moved objects can hold
dependencies that were just disposed. That is normal in a runtime agents
iterate in. The new owner purges what it does not want, binds the dependencies
it needs (a meld without them raises `UnresolvedInputError` naming each
missing input) and builds its own version, while the old owner cleans up
after itself.

**Don't meld a spell while it's being transferred.** Until
`transfer_spell_ownership(...)` returns, hold back every meld of that spell, and of
the spells that are built on it: at the old owner, at the new one, and at every
borrower. Otherwise a `unique` can be built a second time, and nobody ever disposes
that second object. Other melds can fail with an internal error.

The same goes for the dependencies that `include_dependencies=True` takes along. When a
meld builds the new owner's object of one while it moves, that dependency stays with the
old owner, and the spell moves without it. The call returns as usual, and its report
lists the dependency all the same. Only an open `ownership_transfer_failed` incident at
the old owner tells you.

## End the relationship

`sever_link(...)` removes the relationship and the contracts carried by it. The
sever lesson attempts another borrower meld, then checks the owner's live object.
This distinguishes the borrower's resolution rights from the owner's retained
creation. Application references you already hold still need their own lifecycle policy.

### What a borrower keeps when a loan ends

A loan ends when you give it back, stop borrowing all or a borrowed index, release a
root spell, sever the link, leave or delete a cluster, or when the lender ends or cleans
up the spell. After any of them:

- **The lent spell is gone.** A meld of it raises `KeyError`, and nothing new is built
  from it: a `many`, or a first object of a class that takes it, raises
  `UnresolvedInputError`.
- **What the borrower built and keeps stays usable.** Its stored objects that took the
  spell are still handed out: `unique`, `unique_per_conduit`,
  `unique_per_conduit_lineage` and `unique_per_spell_space` ones, also to new objects
  that take them. An object in a cluster's shared store is served while you're in that
  cluster, and a child scope keeps what it has stored.
- **The end of a loan closes nothing of the borrower's.** Whoever stores an object closes
  it at its own end. A kept object can still hold one that was closed since, such as the
  lender's once the lender ends, or a cluster's shared object once the cluster is deleted.

Two cases stop handing such objects out, without closing them:

- A class that takes the spell through a `SpellContract` raises after a give-back,
  borrow all ending, a severed link, the lender's end, or leaving or deleting a
  cluster, until the spell is lent again.
- Leaving or deleting a cluster that shares everything drops the conduit's own objects
  built on what the cluster lent. A spell space's objects stay while the space lasts.

Finish with the [connected-subsystem walkthrough](connected-subsystems.md).
