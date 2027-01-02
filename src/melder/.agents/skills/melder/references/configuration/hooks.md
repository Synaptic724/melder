# Hooks from a configuration

Read this when a Spellbook, or every Spellbook built from one policy, should trace melds and conduits.
Level: intermediate to advanced.

Surface: `md.SpellbookConfiguration` (`add_hook`, `with_hook`, `with_defaults`), `md.Spellbook`
(`configuration=`, `get_configuration`, `id`), `md.Conduit` (`create_lesser_conduit`), `md.Spell`,
`md.HookExecutionError`

A configuration carries hooks for melds, conduits, links and loans, keyed by Spellbook id, or by None for every
Spellbook built on it. Add them before conjure. Spell and bind hooks are on [binding hooks](../binding/hooks.md).

## Intermediate: Meld and conduit hooks for one Spellbook

```python
from typing import List

import melder as md


class Tracer:
    """Collects events."""

    def __init__(self) -> None:
        """Start empty."""
        self.events: List[str] = []

    def melding(self, spell: md.Spell) -> None:
        """Before a meld."""
        self.events.append(f"meld {spell.spell_name}")

    def started(self, conduit: md.Conduit) -> None:
        """A conduit is ready."""
        self.events.append(f"up {conduit.name}")

    def ending(self, conduit: md.Conduit) -> None:
        """A conduit is being torn down."""
        self.events.append(f"down {conduit.name}")


class Job:
    """Melded in the root and in a child."""


def main() -> None:
    """Trace one Spellbook from conjure to cleanup."""
    tracer = Tracer()
    book = md.Spellbook()
    configuration = book.get_configuration()
    configuration.add_hook(book.id, "on_meld_pre_resolve", tracer.melding)
    configuration.add_hook(book.id, "on_conduit_activated", tracer.started)
    configuration.add_hook(book.id, "on_conduit_cleanup_start", tracer.ending)
    book.bind(spell=Job, existence="many")
    root = book.conjure(name="root")
    root.meld(Job)
    scope = root.create_lesser_conduit(name="scope")
    scope.meld(Job)
    scope.cleanup()  # back to the pool: no cleanup hook yet
    root.cleanup()
    print(tracer.events)  # prints: ['up root', 'meld Job', 'up scope', 'meld Job', 'down root', 'down None']


if __name__ == "__main__":
    main()
```

## Advanced: Default hooks for a whole policy

Register with id None for every Spellbook built on the configuration. A Spellbook's own hooks replace the defaults of
that event.

```python
from typing import List

import melder as md


class Audit:
    """Collects meld names."""

    def __init__(self) -> None:
        """Start empty."""
        self.events: List[str] = []

    def shared(self, spell: md.Spell) -> None:
        """Default hook."""
        self.events.append(f"policy:{spell.spell_name}")

    def own(self, spell: md.Spell) -> None:
        """One Spellbook's hook."""
        self.events.append(f"own:{spell.spell_name}")


class Invoice:
    """Bound in the first Spellbook."""


class Refund:
    """Bound in the second Spellbook."""


def traced(audit: Audit) -> md.SpellbookConfiguration:
    """Build one Spellbook's copy of the traced policy."""
    return md.SpellbookConfiguration().with_defaults().with_hook(None, "on_meld_pre_resolve", audit.shared)


def main() -> None:
    """One default hook, one override."""
    audit = Audit()
    first = md.Spellbook(configuration=traced(audit))
    first.bind(spell=Invoice, existence="many")
    second = md.Spellbook(configuration=traced(audit))
    second.get_configuration().add_hook(second.id, "on_meld_pre_resolve", audit.own)
    second.bind(spell=Refund, existence="many")
    one = first.conjure(name="one")
    two = second.conjure(name="two")
    one.meld(Invoice)
    two.meld(Refund)
    print(audit.events)  # prints: ['policy:Invoice', 'own:Refund']
    two.cleanup()
    one.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Events: `on_meld_pre_resolve`, `on_meld_post_resolve`, `on_conduit_pre_created`, `on_conduit_activated`,
  `on_conduit_post_created`, `on_conduit_cleanup_start`, `on_conduit_cleanup_complete`, `on_conduit_post_link`,
  `on_conduit_post_unlink`, `on_contract_created`, `on_contract_removed`.
- Meld hooks run for the spell you meld, not for its dependencies, and also when the meld builds nothing.
- Meld hooks get the `md.Spell`; conduit hooks get conduits. A lesser conduit's `on_conduit_post_created` gets the
  parent and the child; a root's gets only the root.
- An unknown name raises `ValueError`, a non-callable `TypeError`, and adding after conjure `RuntimeError`
  (`Cannot modify hooks after configuration is frozen.`).
- A raising meld hook surfaces `md.HookExecutionError`; raising conduit, link and contract hooks are only logged.
- Root teardown also runs `on_conduit_cleanup_start` for its pooled lesser conduits, whose name is None.
- `on_conduit_cleanup_complete` gets a cleaned conduit: reading its `name` or `id` raises `RuntimeError`.

## Next

- [conduit-hooks](conduit-hooks.md) to add hooks to a running conduit.
- [spellbook-configuration](spellbook-configuration.md) for the rest of a configuration.
