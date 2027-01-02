# Lending control: block and whitelist

Read this when a conduit must stop lending a spell while loans stand, or lend one although it takes no links.
Level: intermediate to expert.

Surface: `md.SpellBinder` (`with_blocked_index`), `md.Spellbook` (`bind(block_index=True)`), `md.Conduit`
(`link`, `add_spell_to_contract`, `block_spells`, `unblock_spells`, `block_spell_index`, `unblock_spell_index`,
`whitelist_spells`, `unwhitelist_spells`, `whitelist_spell_index`, `unwhitelist_spell_index`,
`set_new_policy`)

Only the owner blocks and whitelists, in a dynamic world. A block takes effect on every borrower at once; the loan
stays and unblocking gives it back. The owner's own melds never change.

## Intermediate: Block a spell while it is on loan

```python
import melder as md


class Pricing:
    """On loan while the owner maintains it."""


def main() -> None:
    """Withdraw a loan for a while, then restore it."""
    owner_book = md.Spellbook()
    pricing_id = owner_book.bind(spell=Pricing, existence="unique")
    owner = owner_book.conjure(dynamic=True, name="owner")
    client = md.Spellbook().conjure(name="client")
    owner.link(client)
    client.add_spell_to_contract(spell_id=pricing_id, conduit=owner)
    shared = client.meld(Pricing)

    owner.block_spells(spell_ids=[pricing_id])
    try:
        client.meld(Pricing)
    except KeyError:
        print("blocked for the borrower")  # prints: blocked for the borrower
    assert owner.meld(Pricing) is shared  # the owner is not affected

    owner.unblock_spells(spell_ids=[pricing_id])
    print(client.meld(Pricing) is shared)  # prints: True
    client.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Block a whole index, from the start

Bind a spell blocked with `block_index=True` (`with_blocked_index()` on a `md.SpellBinder`). Blocking the index covers
every version, also versions added later.

```python
import melder as md


class Experiment:
    """Not ready to be lent."""


def main() -> None:
    """Bind a spell blocked, release it, block it again."""
    owner_book = md.Spellbook()
    experiment_id = md.SpellBinder(owner_book).bind(Experiment).as_unique().with_blocked_index().finalize()
    owner = owner_book.conjure(dynamic=True, name="owner")
    client = md.Spellbook().conjure(name="client")
    owner.link(client)

    try:
        client.add_spell_to_contract(spell_id=experiment_id, conduit=owner)
    except RuntimeError as error:
        print(error)  # prints: Cannot contract spell 'Experiment': its lender blocks it.
    owner.unblock_spell_index(spell_id=experiment_id)
    client.add_spell_to_contract(spell_id=experiment_id, conduit=owner)
    assert client.meld(Experiment) is owner.meld(Experiment)

    owner.block_spell_index(spell_id=experiment_id)
    try:
        client.meld(Experiment)
    except KeyError:
        print("blocked again")  # prints: blocked again
    client.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: Lend one spell from a closed conduit

A `block_all` conduit takes no links until it whitelists something; then it lends only what is whitelisted.

```python
import melder as md


class Status:
    """The one thing this conduit lends."""


class Keys:
    """Stays inside."""


def main() -> None:
    """Open one door in a closed conduit, then close it."""
    vault_book = md.Spellbook()
    status_id = vault_book.bind(spell=Status, existence="unique")
    keys_id = vault_book.bind(spell=Keys, existence="unique")
    vault = vault_book.conjure(dynamic=True, name="vault", policy="block_all")
    client = md.Spellbook().conjure(name="client")

    try:
        vault.link(client)
    except RuntimeError:
        print("closed")  # prints: closed
    vault.whitelist_spells(spell_ids=[status_id])
    print(vault.link(client))  # prints: True
    client.add_spell_to_contract(spell_id=status_id, conduit=vault)
    assert client.meld(Status) is vault.meld(Status)
    try:
        client.add_spell_to_contract(spell_id=keys_id, conduit=vault)
    except RuntimeError as error:
        print(str(error).split(",")[0])  # prints: Cannot contract spells when policy is set to block_all

    vault.unwhitelist_spells(spell_ids=[status_id])
    try:
        client.meld(Status)
    except KeyError:
        print("Status withdrawn")  # prints: Status withdrawn
    client.cleanup()
    vault.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Blocking or whitelisting a spell you do not own raises `RuntimeError` (`Spell '...' is not owned by this conduit:
  only the owner blocks or whitelists a spell.`).
- A spell bound with `permissions="block"` stays blocked: unblocking or whitelisting it raises `RuntimeError`.
- A blocked spell is never lent, not even by `whitelist_all`, and borrow-all skips it.
- Under `block_all`, `whitelist_spells` lets a spell be lent and `whitelist_spell_index` every version of it.
- In an automatic world these raise `RuntimeError` (`Dynamic environment is not enabled. ...`).

## Next

- [permissions](permissions.md) for permissions and policies.
- [borrowing-by-index](borrowing-by-index.md) for borrow-all and index loans.
