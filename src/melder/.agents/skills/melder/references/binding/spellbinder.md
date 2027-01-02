# Binding with SpellBinder, the fluent form

Read this when a bind has many options and you would rather chain them.
Level: intermediate.

Surface: `md.SpellBinder`, `md.Spellbook`, `md.Conduit` (`meld`, `create_lesser_conduit`), `md.Existence`

`md.SpellBinder(book)` wraps `book.bind`: one chain per registration, sent by `finalize()`.

## Intermediate: One chain per registration

`finalize()` registers, returns the spell_id and leaves the binder ready for the next chain.

```python
import melder as md


class TelemetrySink:
    """Bound under a name."""


class AuditTrail:
    """A new one each time."""


def main() -> None:
    """Register two classes with one binder."""
    book = md.Spellbook()
    binder = md.SpellBinder(book)
    sink_id = binder.bind(TelemetrySink).as_unique().named("sink").finalize()
    binder.bind(AuditTrail).as_many().finalize()
    print(len(sink_id))  # prints: 64
    conduit = book.conjure()
    sink = conduit.meld(TelemetrySink, binding_name="sink")
    print(conduit.meld("TelemetrySink", binding_name="sink") is sink)  # prints: True
    print(conduit.meld(AuditTrail) is conduit.meld(AuditTrail))  # prints: False
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Every step of the chain

```python
import melder as md


class HttpClient:
    """Takes its address at meld time."""

    def __init__(self, base_url: str = "") -> None:
        """Keep the address."""
        self.base_url = base_url

    def close(self) -> None:
        """Nothing to release here."""


class RetryPolicy:
    """One per conduit."""


def main() -> None:
    """Use every chain step, reusing one binder."""
    book = md.Spellbook()
    binder = md.SpellBinder(book)
    (
        binder.bind(HttpClient)
        .with_existence(md.Existence.unique)
        .with_permissions("create")
        .under_spellframe("network")
        .named("payments")
        .with_kwargs(disposal_method_names=["close"], owner="billing")
        .finalize()
    )
    binder.bind(RetryPolicy).as_unique_per_conduit().under_spellframe("network").finalize()

    conduit = book.conjure()
    url = {"base_url": "https://pay.example"}
    client = conduit.meld(spellframe="network", binding_name="payments", override=url)
    print(client.base_url)  # prints: https://pay.example
    policy = conduit.meld(spellframe="network")
    print(type(policy).__name__)  # prints: RetryPolicy
    print(conduit.create_lesser_conduit().meld(spellframe="network") is policy)  # prints: False
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `bind(...)` starts a chain and drops an unfinished one. Nothing is registered until `finalize()`.
- A chain that does not say otherwise is `unique` with permissions `"create"`.
- Existence steps: `as_unique()`, `as_many()`, `as_unique_per_conduit()` or `with_existence(...)`. The other
  existences have their own steps (`as_unique_per_conduit_lineage()`, `as_unique_per_conduit_cluster()`,
  `as_unique_per_spell_space()`, `as_managed_spell_quantity(...)`).
- `with_kwargs` passes any `bind` keyword: disposal names, hooks, your own metadata. Constructor arguments do not go
  here; give them at the meld with `override=` ([overrides](../resolving/overrides.md)).
- Hooks have their own steps: `with_pre_hook`, `with_activation_hook`, `with_post_hook` ([hooks](hooks.md)).
- `finalize()` without `bind` raises `RuntimeError: SpellBinder.finalize() called with no active spell. ...`.
- After `book.cleanup()` the binder raises `RuntimeError: Spellbook has already been cleaned.`

## Next

- [Binding](bind.md)
- [Names, frames and addresses](names-and-frames.md)
- [Hooks](hooks.md)
