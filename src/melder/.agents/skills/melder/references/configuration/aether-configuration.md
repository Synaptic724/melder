# Aether configuration: process-wide settings

Read this when you set rules for the whole process: logging, the scope of spell ids, or where Melder stores files.
Level: beginner to intermediate.

Surface: `md.Aether()`, `create_configuration()`, `create_configuration_builder()`, `activate()`, `configure()`,
`md.AetherConfiguration`, `with_process_wide_unique_spell_ids()`, `with_melder_home()`, `storage_folders`

## Beginner: finalize or build, activate the configuration, then activate Aether

```python
"""Goal: climb the three rungs: frozen configuration, activated configuration, activated Aether."""

import melder as md


def main() -> None:
    """Both doors to a configuration, and the order Aether insists on."""
    aether = md.Aether()
    assert not aether.configured and not aether.activated
    # Door 1: the object. finalize() freezes it; activate() freezes it and puts it in force.
    config = aether.create_configuration().with_defaults().finalize()
    assert config.frozen and not config.activated
    try:
        aether.activate(config)
    except RuntimeError as error:
        assert "must be activated" in str(error)
    else:
        raise AssertionError("expected a refusal")
    assert aether.configured and not aether.activated  # the refused call still installed it
    try:
        config.with_process_wide_unique_spell_ids(False)
    except RuntimeError as error:
        assert "after freeze" in str(error)
    else:
        raise AssertionError("expected a refusal")
    aether.activate(config.activate())
    assert aether.activated

    # Door 2: the builder, single use. build() hands you a frozen configuration, not an activated one.
    builder = aether.create_configuration_builder()
    built = builder.with_defaults().build()
    assert built.frozen and not built.activated
    try:
        builder.with_defaults()
    except RuntimeError as error:
        assert "cleaned" in str(error)
    else:
        raise AssertionError("expected a refusal")


if __name__ == "__main__":
    main()
```

## Intermediate: spell-id scope and home, sealed by the first frame

```python
"""Goal: move Melder's folders and make spell ids per frame, before the first frame seals both."""

import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Set, use, then try to change."""
    with tempfile.TemporaryDirectory() as folder:
        home = Path(folder).resolve()
        aether = md.Aether()
        policy = aether.create_configuration()
        policy.with_process_wide_unique_spell_ids(False)
        policy.with_defaults()  # resets every setting: call it first
        assert policy.process_wide_unique_spell_ids
        policy.with_process_wide_unique_spell_ids(False).with_melder_home(home)
        aether.activate(policy.activate())
        assert aether.storage_folders.data_folder.parent == home

        conduit = md.Spellbook(aetheric_frame="sealed").conjure()  # the first frame seals both
        for changed, words in (
            (aether.create_configuration().with_defaults(), "sealed"),
            (aether.create_configuration().with_defaults().with_process_wide_unique_spell_ids(False),
             "home can't change"),
        ):
            try:
                aether.configure(changed.activate())
            except RuntimeError as error:
                assert words in str(error)
            else:
                raise AssertionError("expected a refusal")
        conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `aether.activate()`: `RuntimeError` "not configured", or "must be activated" for a configuration that isn't.
- `RuntimeError` on a frozen configuration's setters, and on another id scope or home while a frame exists.
- `with_melder_home()` wants an absolute path (`ValueError` otherwise). Data goes to `<home>/data`, rebuildable
  files to `<home>/cache`; `MELDER_HOME` does the same from the environment.
- Frames appear with the first Spellbook (and with a conduit lookup of `"default"`), so configure before either.
- Logging settings are on the same object: see logging.

## Next

- [Logging](logging.md)
- [Frames](../frames/frames.md)
- [Storage folders](../persistence/storage-folders.md)
