# Logging

Read this when you want Melder's own log messages.
Level: beginner to intermediate.

Surface: `md.Spellbook(logger=...)`, `conjure(conduit_logger=...)`, `md.Aether().attach_logger()`, `enable_logging()`,
`with_channel_logger_activation_enabled()`, `with_default_logger()`, `with_channel_logger_resolver()`

Melder is silent until you give it a logger: a stdlib `logging.Logger`.

## Beginner: a logger for one world

```python
"""Goal: collect the messages of one Spellbook and its conduit."""

import logging

import melder as md


class Collect(logging.Handler):
    """Keeps the messages it gets."""

    def __init__(self) -> None:
        """Start empty."""
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        """Keep one message."""
        self.messages.append(record.getMessage())


def main() -> None:
    """Hand one logger to a Book and its conduit."""
    logger = logging.getLogger("app.melder")  # a logger of its own: Melder changes its level
    handler = Collect()
    logger.addHandler(handler)
    logger.setLevel(logging.ERROR)
    book = md.Spellbook(aetheric_frame="logged", logger=logger)
    assert logger.level == logging.INFO  # so filter with handler levels, not the logger's
    conduit = book.conjure(conduit_logger=logger, name="logged-root")
    try:
        book.conjure()
    except RuntimeError:
        assert any("Conjure denied" in message for message in handler.messages)
    else:
        raise AssertionError("expected a refusal")
    conduit.cleanup()
    assert "cleanup complete" in handler.messages
    logger.removeHandler(handler)


if __name__ == "__main__":
    main()
```

## Intermediate: one provider for the whole process

```python
"""Goal: route every world's messages through a resolver, one logger per kind of Melder object."""

import logging

import melder as md


class Names(logging.Handler):
    """Keeps the logger names it hears from."""

    def __init__(self) -> None:
        """Start empty."""
        super().__init__()
        self.names: set[str] = set()

    def emit(self, record: logging.LogRecord) -> None:
        """Keep the name."""
        self.names.add(record.name)


def by_owner(**request: object) -> logging.Logger:
    """Return a child logger for the Melder object that asks (registrant, channels, props)."""
    return logging.getLogger(f"app.melder.{type(request['registrant']).__name__}")


def main() -> None:
    """Configure before building: each object takes its logger when it is built."""
    handler = Names()
    logging.getLogger("app.melder").addHandler(handler)
    aether = md.Aether()
    config = aether.create_configuration().with_defaults()
    # Automatic logging is off by default. with_default_logger(logger) is the simple alternative to a resolver.
    config.with_channel_logger_activation_enabled(True).with_channel_logger_resolver(by_owner)
    aether.activate(config.activate())
    aether.enable_logging()  # Aether's own messages too
    assert aether.logger is not None and aether.logger.name == "app.melder.Aether"

    conduit = md.Spellbook(aetheric_frame="auto").conjure(name="auto-root")
    conduit.cleanup()
    assert "app.melder.Conduit" in handler.names
    aether.attach_logger(None)  # Aether's own logger only
    assert aether.logger is None
    try:
        aether.attach_logger("not a logger")
    except TypeError:
        print("attach_logger takes a logger or None")
    else:
        raise AssertionError("expected a refusal")


if __name__ == "__main__":
    main()
```

## Rules and errors

- `attach_logger()` sets Aether's own logger only, not the Books' and conduits'.
- `enable_logging()` without a logger raises `RuntimeError` until an activated `AetherConfiguration` turns channel
  logging on and gives a resolver or a default logger.
- Melder sets a stdlib logger to `INFO` each time one of its objects takes it, the root logger too if you pass it.
- Objects built before the provider was configured stay silent.

## Next

- [Aether configuration](aether-configuration.md)
- [Frames](../frames/frames.md)
