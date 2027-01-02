# Ward policies: who may link, and what is lent

Read this when a conduit must restrict who links with it and what it lends.
Level: intermediate to advanced.

Surface: `conjure(policy=...)`, `set_new_policy()`, `Conduit.policy`, `md.Policies`, `link()`, `sever_link()`,
`add_spell_to_contract()`, `whitelist_spells()`

Policy names: `default`, `whitelist_all`, `block_all`, `inbound_only`, `outbound_only` (`md.Policies`, a `StrEnum`).

## Intermediate: set and read a policy

```python
"""Goal: set a policy on a dynamic root, and meet the refusals."""

import melder as md


def main() -> None:
    """Writing needs a dynamic root; reading works on any conduit."""
    calm = md.Spellbook(aetheric_frame="calm").conjure(name="calm-root")
    assert calm.policy is md.Policies.default
    try:
        calm.set_new_policy("block_all")
    except RuntimeError as error:
        assert "Dynamic environment" in str(error)
    else:
        raise AssertionError("expected a refusal")

    root = md.Spellbook(aetheric_frame="live").conjure(dynamic=True, name="owner", policy="inbound_only")
    assert root.policy is md.Policies.inbound_only
    root.set_new_policy(md.Policies.default)  # a member or its name
    try:
        root.set_new_policy("locked")
    except ValueError as error:
        assert "Expected one of" in str(error)
    else:
        raise AssertionError("expected a refusal")
    lesser = root.create_lesser_conduit()
    try:
        lesser.set_new_policy("default")  # a lesser conduit has no policy of its own to set
    except RuntimeError as error:
        assert "lesser Conduit" in str(error)
    else:
        raise AssertionError("expected a refusal")
    lesser.cleanup()
    root.cleanup()
    calm.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: what each policy does to links and loans

```python
"""Goal: lend from one conduit under each policy."""

import melder as md


class Open:
    """Lent as usual."""


class ReadOnly:
    """Bound with permissions="read"."""


class Secret:
    """Bound with permissions="block": never lent."""


def refused(guest: md.Conduit, owner: md.Conduit, spell_id: str, words: str) -> None:
    """Check that a borrow is refused for the stated reason."""
    try:
        guest.add_spell_to_contract(spell_id=spell_id, conduit=owner)
    except RuntimeError as error:
        assert words in str(error)
    else:
        raise AssertionError("expected a refusal")


def main() -> None:
    """The borrower pulls: `conduit` names the owner."""
    book = md.Spellbook(aetheric_frame="ward")
    open_id = book.bind(spell=Open, existence="unique")
    read_id = book.bind(spell=ReadOnly, existence="unique", permissions="read")
    secret_id = book.bind(spell=Secret, existence="unique", permissions="block")
    owner = book.conjure(dynamic=True, name="owner")
    guest = md.Spellbook(aetheric_frame="ward").conjure(name="guest")

    # default: links both ways; each spell is lent by its own permission. A borrow asks for "create".
    assert guest.link(owner) and guest.add_spell_to_contract(spell_id=open_id, conduit=owner)
    assert guest.meld("Open") is owner.meld("Open")
    refused(guest, owner, read_id, "does not have create permissions")
    assert guest.add_spell_to_contract(spell_id=read_id, conduit=owner, permissions="read")
    try:
        owner.set_new_policy("block_all")  # nothing is cut behind your back
    except RuntimeError as error:
        assert "existing contracts" in str(error)
    else:
        raise AssertionError("expected a refusal")
    owner.set_new_policy("whitelist_all")  # only opens more: every spell but a blocked one, as asked
    guest.sever_link(owner)
    assert guest.link(owner) and guest.add_spell_to_contract(spell_id=read_id, conduit=owner)
    refused(guest, owner, secret_id, "lender blocks it")
    guest.sever_link(owner)

    # block_all: no links either way, except for what the conduit whitelists.
    owner.set_new_policy("block_all")
    try:
        guest.link(owner)
    except RuntimeError as error:
        assert "takes part in no contract" in str(error)
    else:
        raise AssertionError("expected a refusal")
    owner.whitelist_spells(spell_ids=[open_id])
    assert guest.link(owner) and guest.add_spell_to_contract(spell_id=open_id, conduit=owner)
    refused(guest, owner, read_id, "unless the lender whitelists them")
    guest.sever_link(owner)
    owner.unwhitelist_spells(spell_ids=[open_id])

    # inbound_only: can't start a link. outbound_only: can't be linked to. Lending is as under default.
    for policy, starter, target in (("inbound_only", owner, guest), ("outbound_only", guest, owner)):
        owner.set_new_policy(policy)
        try:
            starter.link(target)
        except RuntimeError as error:
            assert policy in str(error)
        else:
            raise AssertionError("expected a refusal")
    assert owner.link(guest)  # outbound_only may start one
    guest.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `set_new_policy`: `RuntimeError` on an automatic frame or a lesser conduit, and for `block_all` while the conduit
  has a link or is in a cluster; `ValueError` for an unknown name (the old numbers are not accepted).
- `conjure(policy=...)` takes only `default` unless the conjure is dynamic (`RuntimeError`).
- Links stay inside one frame.

## Next

- [Permissions](permissions.md)
- [Linking](linking.md)
- [Room access control](../rooms/access-control.md) (what rifts may see and do, which is separate from ward policies)
