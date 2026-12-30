<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: borrow all, two ways (#565)

- **From:** commit 9da47874c (Melder 0.2.8382). Not built.
- **Built from:** part 2 of #565 with the architect's check, approved by the owner on 2026-12-30 with its choices; the
  design patch beside this one. One landing with #568 and #572.

## Behavior (`src_components.md`: "ConduitWard and Contracts", "ConduitWard Contract Graph", "Spellbook Core",
"Ownership Transfer", the restore; `src_architecture.md`: borrowing)
- A borrower borrows all from a conduit it is linked to: `borrow_all_indexes(conduit=, permissions=)`, the one for
  general use, or `borrow_all_spell_ids(...)`; `stop_borrowing_all(conduit=)` ends it. A lender can't switch it on.
- Switching it on records it on the link and lends what the lender owns then, every version, active or not (never what
  the lender has borrowed), through the ordinary loans, each marked as borrow all's. Borrow all records itself before it
  lists the lender's spells and a bind publishes before it announces, so a bind beside it arrives exactly once.
- A later `bind`, `ensure_bound` or `scan` lends the new spell before the bind returns; `bind_inactive` lends the new
  version, not active; a transfer into the lender lends it. A borrower that can't be given it doesn't undo the bind: the
  bind raises an error that names each one and why.
- Each spell comes with the permission asked for, or its own when that is lower. A blocked version never comes; an index
  whose active version is blocked is taken and holds nothing until an allowed one is active.
- By index the borrower follows notches and index moves; by spell id it keeps what it holds, gets every new version and
  melds the one active at the lender.
- Stopping, or the link's end, takes back exactly what borrow all marked; what was borrowed by hand stays. A spell
  transferred away with its loans kept is an ordinary loan afterwards.
- Saved with the world: the link keeps which ways are on and their permission, and so does the saved record of the
  contract; a load switches it on again. A loan's reasons gain `borrow_all:indexes` or `borrow_all:spell_ids`, which
  hold no ids, so a load translates nothing in them; an index borrowed by hand now carries its own id as its reason, to
  tell it apart.

## Interface and failure modes
new: the three calls; `on_contract_added` / `on_contract_removed` fire at switch-on and at stop, not for each later
loan; `remove_all_spells_from_contract` ends borrow all; removing one spell by hand while borrow all is on is refused
with an error that says to stop borrowing all first. Only a late bind of a conduit that somebody borrows all from does
extra work; no warm meld. Not here: blocking a whole index (#569) and clusters (#518).
