# Late binding with SpellContract

Read this when a class needs a dependency that another conduit will provide.
Level: beginner to advanced.

Surface: `md.SpellContract`, `md.Spellbook`, `md.Conduit` (`conjure(dynamic=True)`, `link`, `add_spell_to_contract`,
`meld`), `md.UnresolvedInputError`

A `md.SpellContract` default is a socket: "a spell at this address, lent to me". Only a borrowed spell fills it,
never your own binding (a `md.SpellMap` default takes either). It needs a dynamic world.

## Beginner: A socket that a linked conduit fills

Order: conjure both, link, borrow, meld.

```python
from typing import Protocol

import melder as md


class Store(Protocol):
    """The shape the consumer depends on."""

    def get(self, key: str) -> str:
        """Return a value."""
        ...


class PlatformStore:
    """Lives in the platform's Spellbook."""

    def get(self, key: str) -> str:
        """Return a value for the key."""
        return f"{key} from platform"


class Reports:
    """Asks for a Store named "platform", whoever provides it."""

    def __init__(self, store: Store = md.SpellContract(spellframe=Store, binding_name="platform")) -> None:
        """Keep the store."""
        self.store = store


def main() -> None:
    """Fill the socket across a link and use it."""
    platform_book = md.Spellbook()
    store_id = platform_book.bind(spell=PlatformStore, existence="unique", spellframe=Store, binding_name="platform")
    reports_book = md.Spellbook()
    reports_book.bind(spell=Reports, existence="unique")

    platform = platform_book.conjure(dynamic=True, name="platform")
    reports = reports_book.conjure(name="reports")  # the open socket is not an error
    platform.link(reports)
    reports.add_spell_to_contract(spell_id=store_id, conduit=platform)
    print(reports.meld(Reports).store.get("region"))  # prints: region from platform
    reports.cleanup()
    platform.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: While the socket is open

Melding before the loan raises `md.UnresolvedInputError`. An override fills the socket for one object.

```python
from typing import Protocol

import melder as md


class Notifier(Protocol):
    """What the alerter depends on."""

    def send(self, text: str) -> str:
        """Send a message."""
        ...


class MailNotifier:
    """The provider."""

    def __init__(self, sender: str = "mail") -> None:
        """Remember the sender."""
        self.sender = sender

    def send(self, text: str) -> str:
        """Send a message."""
        return f"{self.sender}: {text}"


class Alerter:
    """One per request, with a socket for the notifier."""

    def __init__(self, notifier: Notifier = md.SpellContract(spellframe=Notifier, binding_name="mail")) -> None:
        """Keep the notifier."""
        self.notifier = notifier


def main() -> None:
    """Meld with the socket open, fill it by hand, then borrow the provider."""
    alerts_book = md.Spellbook()
    alerts_book.bind(spell=Alerter, existence="many")
    alerts = alerts_book.conjure(dynamic=True, name="alerts")
    try:
        alerts.meld(Alerter)
    except md.UnresolvedInputError:
        print("no notifier yet")  # prints: no notifier yet
    by_hand = alerts.meld(Alerter, override={"notifier": MailNotifier("by hand")})
    print(by_hand.notifier.send("disk"))  # prints: by hand: disk

    mail_book = md.Spellbook()
    mail_id = mail_book.bind(spell=MailNotifier, existence="unique", spellframe=Notifier, binding_name="mail")
    mail = mail_book.conjure(name="mail")
    mail.link(alerts)
    alerts.add_spell_to_contract(spell_id=mail_id, conduit=mail)
    print(alerts.meld(Alerter).notifier.send("disk"))  # prints: mail: disk
    alerts.cleanup()
    mail.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Chain sockets through several conduits

Name conduits after layers and lend each layer to the next. A socket can also name a class bound without a frame:
`md.SpellContract(Settings)`. Meld a class in its owner before lending it on: that builds it with the owner's loans.

```python
import melder as md


class Settings:
    """Platform layer."""

    def region(self) -> str:
        """Return the region."""
        return "eu"


class ReportService:
    """Services layer; its settings arrive from the platform."""

    def __init__(self, settings: Settings = md.SpellContract(Settings)) -> None:
        """Keep the settings."""
        self.settings = settings

    def report(self) -> str:
        """Report on the region."""
        return f"report for {self.settings.region()}"


class Workflow:
    """Workflows layer; its service arrives from the services layer."""

    def __init__(self, service: ReportService = md.SpellContract(ReportService)) -> None:
        """Keep the service."""
        self.service = service


def main() -> None:
    """Build three layers, one edge at a time."""
    platform_book = md.Spellbook()
    settings_id = platform_book.bind(spell=Settings, existence="unique")
    services_book = md.Spellbook()
    service_id = services_book.bind(spell=ReportService, existence="unique")
    workflows_book = md.Spellbook()
    workflows_book.bind(spell=Workflow, existence="unique")
    platform = platform_book.conjure(dynamic=True, name="platform")
    services = services_book.conjure(name="services")
    workflows = workflows_book.conjure(name="workflows")

    platform.link(services)
    services.add_spell_to_contract(spell_id=settings_id, conduit=platform)
    service = services.meld(spell_id=service_id)  # build it where its loan is
    services.link(workflows)
    workflows.add_spell_to_contract(spell_id=service_id, conduit=services)
    assert workflows.meld(Workflow).service is service
    print(service.report())  # prints: report for eu
    workflows.cleanup()
    services.cleanup()
    platform.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- A contract is never filled from your own Spellbook, only by a borrowed spell at its `spellframe` and `binding_name`.
- One active spell per address in a world: no second Spellbook can bind the provider's address.
- An automatic world refuses the socket at conjure: `md.SpellbookValidationError` (`... has a SpellContract default,
  but this frame is automatic and contracts only resolve in a dynamic frame ...`).
- A socket needs `spell` or `spellframe`: `md.SpellContract()` raises `ValueError`.
- A borrowed class with a socket: when a borrower has to build it, both its owner and the borrower need the provider
  on loan; otherwise meld raises `md.UnresolvedInputError` or `md.SpellbookValidationError`.
- When the loan ends, built objects keep their provider; a new one raises `md.UnresolvedInputError`.

## Next

- [linking](linking.md) for link, borrow and sever.
- [permissions](permissions.md) for what a borrow may ask.
