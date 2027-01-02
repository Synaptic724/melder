# Transactions

Read this when a call says it needs a link transaction, or several changes must act as one step.

Level: beginner to expert.

Surface: `Conduit.transaction()`, `begin_transaction()`, `end_transaction()`,
`configure_aether_frame(max_transaction_wait_time_in_seconds=...)`, `md.SpellbookValidationError`,
`md.MeldExecutionError`

A change to a live dynamic world (bind, link, loans, lending rules, notch, index moves, clusters) is admitted as a
transaction that claims what it touches. Changes that claim the same things take turns; the rest run side by side.
Melds take no transaction. Each of those calls opens its own, so you open one yourself only for the cases below.

## Beginner: give loans back inside a link transaction

```python
"""Goal: borrow without a window of your own, and give back inside one."""

import melder as md


class Database:
    """Lent by the owner."""


class Secret:
    """Bound with "block": it is never lent."""


def main() -> None:
    """Borrow, try to give back without a window, then give back inside one."""
    owner_book = md.Spellbook()
    database = owner_book.bind(spell=Database, existence="unique")
    secret = owner_book.bind(spell=Secret, existence="unique", permissions="block")
    owner = owner_book.conjure(dynamic=True, name="owner")
    borrower = md.Spellbook().conjure(dynamic=True, name="borrower")
    owner.link(borrower)  # link() and add_spell_to_contract() open their own transactions
    borrower.add_spell_to_contract(spell_id=database, conduit=owner)
    try:
        borrower.remove_spell_from_contract(spell_id=database, conduit=owner)
        raise AssertionError("expected RuntimeError")
    except RuntimeError as error:
        assert "requires an active link transaction" in str(error)
    # The window names the borrower and every peer whose loans change in it.
    with borrower.transaction("link", conduits=[borrower, owner]):
        assert borrower.remove_spell_from_contract(spell_id=database, conduit=owner)
        # The bulk call reports each id; a refused one is False, not an exception.
        report = borrower.add_spells_to_contract([database, secret], conduit=owner)
        assert report == {database: True, secret: False}
        borrower.remove_spells_from_contract(spell_ids=[database], conduit=owner)
    borrower.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

- These need a link window you open: `remove_spell_from_contract`, `remove_spells_from_contract`,
  `add_spells_to_contract`, `remove_root_from_contracts`.
- These open their own, or join an open link window: `link`, `add_spell_to_contract`, `add_index_to_contract`,
  `remove_index_from_contract`, `borrow_all_indexes`, `borrow_all_spell_ids`, `stop_borrowing_all`.

## Intermediate: group late binds in one window

```python
"""Goal: bind several spells after conjure in one window: they are checked once, when it closes."""

import melder as md


class Store:
    """Bound under a frame, so a lookup by its class does not reach it."""


class Report:
    """Asks for the store by class: broken as bound."""

    def __init__(self, store: Store) -> None:
        """Keep the store."""
        self.store = store


class Summary:
    """A healthy class in the same window."""


def main() -> None:
    """A broken and a healthy bind in one window."""
    book = md.Spellbook()
    book.bind(spell=Store, existence="unique", spellframe="store")
    conduit = book.conjure(dynamic=True, name="root")
    try:
        with conduit.transaction("bind"):
            report = conduit.bind(spell=Report, existence="many")  # no error yet
            conduit.bind(spell=Summary, existence="unique")
            assert isinstance(conduit.meld(Summary), Summary)  # this thread may use what it bound
        raise AssertionError("expected SpellbookValidationError")
    except md.SpellbookValidationError as error:  # raised as the window closes
        assert [spell.spell_name for spell in error.broken_spells] == ["Report"]
    # A window is not a database transaction: nothing is rolled back. Take the broken class out yourself.
    assert conduit.check_if_bound(Report) and conduit.check_if_bound(Summary)
    conduit.cleanup_spell(spell_id=report)
    assert not conduit.check_if_bound(Report)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

- A late bind outside a window is checked at once, in a window of its own. An error inside your window body still
  leaves the binds in place.

## Advanced: what other threads may do while a window is open

```python
"""Goal: hold a bind window open on one thread and see what another thread may do meanwhile."""

import threading

import melder as md


class Early:
    """Bound before the window."""


class Late:
    """Bound inside the window."""


class Other:
    """The second thread's bind."""


class Elsewhere:
    """Bound into another Spellbook."""


def main() -> None:
    """One thread holds a window; the other melds and binds."""
    book = md.Spellbook()
    # How long a blocked change waits before it raises (a frame setting, 30 seconds by default).
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                max_transaction_wait_time_in_seconds=0.5)
    book.bind(spell=Early, existence="unique")
    conduit = book.conjure(dynamic=True, name="root")
    neighbour = md.Spellbook().conjure(dynamic=True, name="neighbour")
    opened, close = threading.Event(), threading.Event()

    def writer() -> None:
        """Bind inside a window and keep it open until told."""
        with conduit.transaction("bind"):
            conduit.bind(spell=Late, existence="unique")
            opened.set()
            close.wait(10)

    thread = threading.Thread(target=writer)
    thread.start()
    opened.wait(10)
    assert isinstance(conduit.meld(Early), Early)  # melds go on
    try:
        conduit.meld(Late)  # but not of what another thread is still late-binding
        raise AssertionError("expected MeldExecutionError")
    except md.MeldExecutionError as error:
        assert error.late_bind_open  # meld again once that window has closed
    neighbour.bind(spell=Elsewhere, existence="unique")  # another Spellbook: nothing overlaps
    try:
        conduit.bind(spell=Other, existence="unique")  # same Spellbook: waits, then gives up
        raise AssertionError("expected RuntimeError")
    except RuntimeError as error:
        assert "Timed out" in str(error)
    close.set()
    thread.join(10)
    assert isinstance(conduit.meld(Late), Late)

    # A window takes only its own kind of change: a link inside a bind window waits for itself, and fails.
    with conduit.transaction("bind"):
        try:
            conduit.link(neighbour)
            raise AssertionError("expected RuntimeError")
        except RuntimeError as error:
            assert "Timed out" in str(error)
    assert conduit.link(neighbour)  # fine once the window has closed
    neighbour.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: open and close a window by hand

```python
"""Goal: begin_transaction() and end_transaction() yourself, and meet the refusals."""

import threading

import melder as md


def main() -> None:
    """Open, fail to close from elsewhere, close, then try what is refused."""
    conduit = md.Spellbook().conjure(dynamic=True, name="root")
    child = conduit.create_lesser_conduit()
    refusals = []

    def close_from_elsewhere() -> None:
        """Only the thread that opened a window can end it."""
        try:
            conduit.end_transaction("bind")
        except RuntimeError as error:
            refusals.append(str(error))

    conduit.begin_transaction("bind")
    try:
        thread = threading.Thread(target=close_from_elsewhere)
        thread.start()
        thread.join()
        assert "No active change transaction" in refusals[0]
    finally:
        conduit.end_transaction("bind")  # always end it: an open window holds back changes to what it claims

    for refused in (conduit.end_transaction,  # nothing is open
                    lambda: conduit.begin_transaction("rebuild"),  # no such kind
                    lambda: child.begin_transaction("bind")):  # only normal (root) conduits
        try:
            refused()
            raise AssertionError("expected RuntimeError")
        except RuntimeError:
            pass
    child.cleanup()
    conduit.cleanup()

    sealed = md.Spellbook(aetheric_frame="sealed")
    sealed.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                  disable_all_transactions_after_conjure=True)
    for fixed in (sealed.conjure(dynamic=True, name="sealed_root"),
                  md.Spellbook(aetheric_frame="fixed").conjure(name="fixed_root")):  # automatic world
        try:
            fixed.begin_transaction("bind")
            raise AssertionError("expected RuntimeError")
        except RuntimeError as error:
            assert "disabled" in str(error)
        fixed.cleanup()


if __name__ == "__main__":
    main()
```

- `end_transaction(success=False)` marks a link window failed. A bind window ignores it: it fails only when an error
  is passing through. Neither rolls anything back.

## Rules and errors

- `RuntimeError`: a removal or bulk loan outside a link window; a window that does not name a peer; a change of
  another kind inside a window; a wait that ran out (the message names the holder); ending nothing; an unknown kind;
  a lesser conduit; an automatic world; a frame switch (`disable_bind`, `disable_linking`,
  `disable_contract_mutation`, `disable_all_transactions_after_conjure`). `TypeError`: a kind that is not a string.
- `md.SpellbookValidationError`: from the end of a bind window whose classes fail their check.
- `md.MeldExecutionError` with `late_bind_open`: another thread's bind window is still open; meld again later.
- A notch also holds back the melds of the conduits it changes while it switches.
- `cleanup_spell()` and cleaning a conduit up take no transaction: an open window does not hold them back.

## Next

- [Versions and notch](../runtime-change/versions-and-notch.md): the change that holds melds back while it runs.
- [Live rewiring](../runtime-change/live-rewiring.md): linking and hot swaps in a running world.
- [Incidents and validation](../introspection/incidents-and-validation.md): what a failed check leaves behind.
