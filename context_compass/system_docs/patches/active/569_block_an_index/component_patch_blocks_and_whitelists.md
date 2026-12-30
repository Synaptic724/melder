<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: what a lender blocks and whitelists (#569)

- **From:** commit caf02ea52 (Melder 0.2.8386). Not built.
- **Built from:** part 2 of #569, approved by the owner on 2026-12-30 with its four choices; the design patch beside
  this one.

## Behavior (`src_components.md`: "ConduitWard and Contracts" with its Contract Graph and Ownership Transfer, "Spellbook
Core", the restore, "Meld Resolution Runtime"; `src_architecture.md`: borrowing)
- A spell and its index each carry a rule: none, blocked or whitelisted, never both on one. One function answers "may
  this go over a link": the spell's rule, then its index's, then the conduit's policy. Every way of lending uses it
  (borrow, list, index and later versions, pull with dependencies, borrow all, cluster, transfer keeping loans, load).
- A block takes each borrower's copy out of use at once: the borrower's Book keeps it aside, held back, with the loan on
  record, and a meld there says the lender blocks it. An unblock puts the copies back and lends what an index link,
  borrow all or a cluster is now owed. A loan given up meanwhile (removed, borrow all stopped, cluster left, link ended)
  takes the held-back copy with it. A lender's own melds are never touched, and nothing new is checked at a meld.
- A version moved to another index takes that index's rule; one split off from a blocked or whitelisted index keeps it.
- A `block_all` conduit with something whitelisted can be linked and lends only that; it still borrows nothing and joins
  no cluster.
- The rules are saved with the world: a load applies whitelists before the links and blocks after the loans. A transfer
  moves the rules, and held-back loans as held back.

## Interface and failure modes
new, on the conduit that owns the spell: `block_spells(spell_ids=)` / `unblock_spells`, `block_spell_index(spell_id=)` /
`unblock_spell_index`, `whitelist_spells` / `unwhitelist_spells`, `whitelist_spell_index` / `unwhitelist_spell_index`;
`block_index=True` on `bind`, `ensure_bound` (an already bound spell stays as it is), `bind_inactive` and `scan_bind`,
and `SpellBinder.with_blocked_index()`. Blocking what is whitelisted, or the reverse, raises; `unblock_spells` refuses a
spell bound with `permissions="block"`; only the owner can block or whitelist. No whitelisting at registration.
Breaking: `whitelist_all` no longer lends a blocked spell, borrow all included; a saved world with such a loan loads
without it and says so.
