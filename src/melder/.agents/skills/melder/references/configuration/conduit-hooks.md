# Hooks on conduits, melds and links

Read this when you add or change hooks on a running conduit, or watch links and loans.
Level: advanced to expert.

Surface: `md.Spellbook`, `md.Conduit` (`register_conduit_hooks`, `set_conduit_hooks`, `create_lesser_conduit`,
`link`, `sever_link`, `add_spell_to_contract`, `remove_spell_from_contract`, `transaction`), `md.Spell`

`register_conduit_hooks` takes `{event: callable}` at any time. By default the hooks belong to that conduit only.

## Advanced: Hooks on one conduit, or on the whole family

```python
from typing import List

import melder as md


class Tracer:
    """Collects events."""

    def __init__(self) -> None:
        """Start empty."""
        self.events: List[str] = []

    def local(self, spell: md.Spell) -> None:
        """A hook for one conduit."""
        self.events.append("local")

    def family(self, spell: md.Spell) -> None:
        """A hook for the root and its lesser conduits."""
        self.events.append("family")


class Job:
    """A new one at every meld."""


def main() -> None:
    """Register for one conduit, then for the family, then replace."""
    tracer = Tracer()
    book = md.Spellbook()
    book.bind(spell=Job, existence="many")
    root = book.conjure(name="root")
    child = root.create_lesser_conduit()

    root.register_conduit_hooks({"on_meld_post_resolve": tracer.local})
    root.meld(Job)
    child.meld(Job)  # the child does not have the root's local hook
    print(tracer.events)  # prints: ['local']

    tracer.events.clear()
    root.register_conduit_hooks({"on_meld_post_resolve": tracer.family}, create_local_hooks=False)
    root.meld(Job)
    child.meld(Job)
    print(tracer.events)  # prints: ['family', 'family']

    tracer.events.clear()
    child.set_conduit_hooks({"on_meld_post_resolve": tracer.local})  # replaces what the child had
    child.meld(Job)
    print(tracer.events)  # prints: ['local']
    root.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: Link and contract hooks

Each runs on the conduit that acts: link and unlink on the caller, contract events on the borrower.

```python
from typing import Callable, List

import melder as md


class Audit:
    """Records sharing."""

    def __init__(self) -> None:
        """Start empty."""
        self.events: List[str] = []

    def note(self, event: str) -> Callable[[md.Conduit, md.Conduit], None]:
        """Return a hook that records one event and the conduit it ran on."""
        def hook(acting: md.Conduit, other: md.Conduit) -> None:
            """Record the event."""
            self.events.append(f"{event}:{acting.name}")
        return hook


class Feed:
    """Shared across the link."""


def main() -> None:
    """Link, borrow, give back and sever."""
    audit = Audit()
    book = md.Spellbook()
    feed_id = book.bind(spell=Feed, existence="unique")
    owner = book.conjure(dynamic=True, name="owner")
    client = md.Spellbook().conjure(name="client")
    owner.register_conduit_hooks(
        {"on_conduit_post_link": audit.note("link"), "on_conduit_post_unlink": audit.note("unlink")},
    )
    client.register_conduit_hooks(
        {"on_contract_created": audit.note("borrow"), "on_contract_removed": audit.note("return")},
    )

    owner.link(client)
    client.add_spell_to_contract(spell_id=feed_id, conduit=owner)
    with client.transaction("link", conduits=[client, owner]):
        client.remove_spell_from_contract(spell_id=feed_id, conduit=owner)
    owner.sever_link(client)
    print(audit.events)  # prints: ['link:owner', 'borrow:client', 'return:client', 'unlink:owner']
    client.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `sever_link` ends loans without `on_contract_removed`; that event fires when a loan is given back.
- A raising meld hook surfaces `md.HookExecutionError`; raising lifecycle, link and contract hooks are only logged.
- An unknown event raises `ValueError`; a value that is not a dictionary raises `TypeError`.
- Only a root conduit changes the family hooks: from a lesser, `create_local_hooks=False` raises `RuntimeError`.

## Next

- [hooks](hooks.md) for configuration hooks and the event list.
- [../binding/hooks](../binding/hooks.md) for hooks on spells and binds.
- [../sharing/linking](../sharing/linking.md) for links and loans.
