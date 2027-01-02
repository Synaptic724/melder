# Permissions and conduit policies

Read this when you decide who may borrow a spell, or which conduits may link.
Level: beginner to expert.

Surface: `md.Permissions`, `md.Policies`, `md.Spellbook` (`bind(permissions=...)`), `md.Conduit`
(`conjure(policy=...)`, `link`, `add_spell_to_contract(permissions=...)`, `get_spell_permissions`,
`set_new_policy`, `policy`)

A spell's `permissions` (`"create"` by default, `"read"` or `"block"`) limits what a borrow may ask for. A conduit's
policy says which links it takes and what it lends. Neither changes what the owner can meld.

## Beginner: create, read and block

```python
import melder as md


class Catalog:
    """Lent for create, the default."""


class Ledger:
    """Bound with permissions="read"."""


class Secrets:
    """Never lent."""


def main() -> None:
    """Borrow three spells with different permissions."""
    owner_book = md.Spellbook()
    catalog_id = owner_book.bind(spell=Catalog, existence="unique")
    ledger_id = owner_book.bind(spell=Ledger, existence="unique", permissions="read")
    secrets_id = owner_book.bind(spell=Secrets, existence="unique", permissions=md.Permissions.block)
    owner = owner_book.conjure(dynamic=True, name="owner")
    client = md.Spellbook().conjure(name="client")
    owner.link(client)

    client.add_spell_to_contract(spell_id=catalog_id, conduit=owner)  # asks for "create"
    try:
        client.add_spell_to_contract(spell_id=ledger_id, conduit=owner)
    except RuntimeError as error:
        print(str(error).split(",")[0])  # prints: Spell 'Ledger' does not have create permissions
    client.add_spell_to_contract(spell_id=ledger_id, conduit=owner, permissions="read")
    try:
        client.add_spell_to_contract(spell_id=secrets_id, conduit=owner, permissions="read")
    except RuntimeError as error:
        print(str(error).split(",")[0])  # prints: Spell 'Secrets' does not have read permissions
    print(owner.get_spell_permissions(ledger_id))  # prints: read
    assert isinstance(owner.meld(Secrets), Secrets)  # the owner melds it as usual
    client.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Which conduits may link

Set a policy at conjure or with `set_new_policy`. `block_all` takes no link, `inbound_only` cannot start one and
`outbound_only` takes none from others.

```python
import melder as md


def main() -> None:
    """Try links against the three restricting policies."""
    hub = md.Spellbook().conjure(dynamic=True, name="hub")
    closed = md.Spellbook().conjure(name="closed", policy="block_all")
    listener = md.Spellbook().conjure(name="listener", policy=md.Policies.inbound_only)
    caller = md.Spellbook().conjure(name="caller", policy="outbound_only")

    try:
        hub.link(closed)
    except RuntimeError as error:
        print(error)  # prints: Cannot link: conduit 'closed' has policy block_all, which takes part in no contract.
    try:
        listener.link(hub)
    except RuntimeError as error:
        print(error)  # prints: This conduit is inbound_only and cannot initiate outbound links.
    try:
        hub.link(caller)
    except RuntimeError as error:
        print(error)  # prints: Target conduit is outbound_only and rejects inbound link requests.
    print(hub.link(listener))  # prints: True
    print(caller.link(hub))  # prints: True
    for conduit in (caller, listener, closed, hub):
        conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Lend only to conduits you choose

Conjure the owner `outbound_only` and link to each partner yourself: borrowing needs a link. This shapes lending, not
access. Code that holds the owner conduit can meld from it, and a share-everything cluster links its members.

```python
import melder as md


class Ledger:
    """Lent to the chosen partner."""


def main() -> None:
    """Only a conduit the owner links to can borrow."""
    book = md.Spellbook()
    ledger_id = book.bind(spell=Ledger, existence="unique")
    owner = book.conjure(dynamic=True, name="owner", policy="outbound_only")
    partner = md.Spellbook().conjure(name="partner")
    stranger = md.Spellbook().conjure(name="stranger")
    try:
        stranger.link(owner)
    except RuntimeError as error:
        print(error)  # prints: Target conduit is outbound_only and rejects inbound link requests.
    owner.link(partner)
    print(partner.add_spell_to_contract(spell_id=ledger_id, conduit=owner))  # prints: True
    for conduit in (partner, stranger, owner):
        conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: whitelist_all lends beyond a spell's own permission

A `whitelist_all` conduit lends every spell for what the borrower asks, except blocked ones.

```python
import melder as md


class Ledger:
    """Bound with permissions="read"."""


class Secrets:
    """Bound with block."""


def main() -> None:
    """Widen what one conduit lends."""
    owner_book = md.Spellbook()
    ledger_id = owner_book.bind(spell=Ledger, existence="unique", permissions="read")
    secrets_id = owner_book.bind(spell=Secrets, existence="unique", permissions="block")
    owner = owner_book.conjure(dynamic=True, name="owner")
    client = md.Spellbook().conjure(name="client")
    owner.link(client)

    owner.set_new_policy(md.Policies.whitelist_all)
    assert owner.policy is md.Policies.whitelist_all
    print(client.add_spell_to_contract(spell_id=ledger_id, conduit=owner))  # prints: True
    try:
        client.add_spell_to_contract(spell_id=secrets_id, conduit=owner, permissions="read")
    except RuntimeError as error:
        print(error)  # prints: Cannot contract spell 'Secrets': its lender blocks it.
    client.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- A borrow asks for `create` unless you say `read`; a borrow cannot ask for `block`.
- An unknown value raises `ValueError` (`Invalid value 'write' for enum Permissions. Expected one of: ['read',
  'create', 'block'].`).
- Policies need a dynamic world; in an automatic one only the default is allowed (`RuntimeError`).
- `set_new_policy("block_all")` raises `RuntimeError` while the conduit has a link
  (`... Sever every link first.`).
- `block_all` conduits also join no cluster unless it shares everything.

## Next

- [lending-control](lending-control.md) to block or whitelist single spells while the program runs.
- [linking](linking.md) for link, borrow and sever.
