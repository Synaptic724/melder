# Overrides: pass values into a meld

Read this when a meld needs runtime values, or a test swaps one object deep inside a graph.
Level: intermediate to expert.

Surface: `md.Conduit.meld` (`override=`), `md.Spellbook` (`bind`, `conjure`), `md.MeldExecutionError`

Pass `override=` a dictionary: its keys name the constructor parameters to fill for this meld.

## Intermediate: The melded class's own parameters

```python
import melder as md


class SmtpMailer:
    """Takes a host and a port."""

    def __init__(self, host: str = "localhost", port: int = 25) -> None:
        """Keep both."""
        self.host = host
        self.port = port


def main() -> None:
    """Override both for one meld."""
    book = md.Spellbook()
    book.bind(spell=SmtpMailer, existence="many")
    conduit = book.conjure()
    mailer = conduit.meld(SmtpMailer, override={"host": "smtp.test.local", "port": 1025})
    print(mailer.host, mailer.port)  # prints: smtp.test.local 1025
    print(conduit.meld(SmtpMailer).host)  # prints: localhost
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Parameters deeper in the graph

A path of parameter names joined with `>` names one parameter below the melded class. `*name` finds the single one of
that name anywhere below; `**name` fills every one. An exact path wins over `**`.

```python
import melder as md


class Credentials:
    """A secret."""

    def __init__(self, source: str = "vault") -> None:
        """Keep the source."""
        self.source = source


class Transport:
    """Needs credentials."""

    def __init__(self, credentials: Credentials) -> None:
        """Keep them."""
        self.credentials = credentials


class Archive:
    """Needs credentials too."""

    def __init__(self, credentials: Credentials) -> None:
        """Keep them."""
        self.credentials = credentials


class Backup:
    """Has two credentials parameters below it."""

    def __init__(self, transport: Transport, archive: Archive) -> None:
        """Keep both."""
        self.transport = transport
        self.archive = archive


def main() -> None:
    """Replace credentials by path, by wildcard and both together."""
    book = md.Spellbook()
    for cls in (Credentials, Transport, Archive, Backup):
        book.bind(spell=cls, existence="many")
    conduit = book.conjure()
    fake = Credentials(source="fake")
    by_path = conduit.meld(Backup, override={"archive>credentials": fake})
    print(by_path.transport.credentials.source, by_path.archive.credentials.source)  # prints: vault fake
    print(conduit.meld(Transport, override={"*credentials": fake}).credentials.source)  # prints: fake
    try:
        conduit.meld(Backup, override={"*credentials": fake})
    except md.MeldExecutionError as error:
        print("matched 2 sockets; expected exactly one" in str(error))  # prints: True
    backup = conduit.meld(Backup, override={"**credentials": fake})
    print(backup.transport.credentials.source, backup.archive.credentials.source)  # prints: fake fake
    cold = Credentials(source="cold")
    mixed = conduit.meld(Backup, override={"**credentials": fake, "archive>credentials": cold})
    print(mixed.transport.credentials.source, mixed.archive.credentials.source)  # prints: fake cold
    print(conduit.meld(Backup).archive.credentials.source)  # prints: vault
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Swap a dependency in a test

Keep the application's wiring as it is and override in the test. A new world per test means the override lands before
anything is built.

```python
import melder as md


class Mailer:
    """Sends mail."""

    def send(self, to: str) -> None:
        """Send one mail."""


class Signup:
    """Uses the mailer."""

    def __init__(self, mailer: Mailer) -> None:
        """Keep the mailer."""
        self.mailer = mailer


class Api:
    """What the test melds."""

    def __init__(self, signup: Signup) -> None:
        """Keep the signup."""
        self.signup = signup


class FakeMailer:
    """Records instead of sending."""

    def __init__(self) -> None:
        """Start with nothing sent."""
        self.sent: list = []

    def send(self, to: str) -> None:
        """Record one mail."""
        self.sent.append(to)


def build_world() -> md.Conduit:
    """The application's own wiring."""
    book = md.Spellbook()
    for cls in (Mailer, Signup, Api):
        book.bind(spell=cls, existence="unique")
    return book.conjure()


def main() -> None:
    """One test."""
    fake = FakeMailer()
    with build_world() as conduit:
        api = conduit.meld(Api, override={"**mailer": fake})
        api.signup.mailer.send("ada@example.com")
        assert api.signup is conduit.meld(Signup)
    print(fake.sent)  # prints: ['ada@example.com']


if __name__ == "__main__":
    main()
```

## Expert: An override into a shared object stays

An override shapes the object it helps build. If that object is `unique`, the value lives as long as it does.

```python
import melder as md


class Credentials:
    """A secret."""

    def __init__(self) -> None:
        """Use the vault."""
        self.source = "vault"


class Transport:
    """Shared by everyone."""

    def __init__(self, credentials: Credentials) -> None:
        """Keep them."""
        self.credentials = credentials


class MailPipeline:
    """A new one at every meld."""

    def __init__(self, transport: Transport) -> None:
        """Keep the transport."""
        self.transport = transport


def main() -> None:
    """The override builds the unique Transport, so it keeps the fake."""
    book = md.Spellbook()
    book.bind(spell=Credentials, existence="unique")
    book.bind(spell=Transport, existence="unique")
    book.bind(spell=MailPipeline, existence="many")
    conduit = book.conjure()
    fake = Credentials()
    fake.source = "test"
    conduit.meld(MailPipeline, override={"transport>credentials": fake})
    print(conduit.meld(Transport).credentials.source)  # prints: test
    print(conduit.meld(Credentials).source)  # prints: vault
    try:
        conduit.meld(MailPipeline, override={"transport>credentials": fake})
    except md.MeldExecutionError as error:
        print("already exists" in str(error))  # prints: True
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- An override can replace what Melder would inject, and can fill a parameter nothing provides.
- What you replace is never built. Values aren't type-checked: the constructor gets exactly what you pass.
- A key that matches nothing raises `md.MeldExecutionError`: `No sockets found for override path 'x'.` (or `unique
  override '*x'`, `broadcast override '**x'`). `*x` must match exactly one parameter, `**x` at least one.
- Overriding a shared object that already exists raises `md.MeldExecutionError`: `Overrides were supplied for a spell
  instance that already exists. Shared instances cannot be overridden after creation.`
- For test fixtures that must not outlive one meld, bind the classes on the path `many`.

## Next

- [Constructor injection](injection.md)
- [Melding](meld.md)
- [Errors from meld and cleanup](../errors/meld-and-cleanup.md)
