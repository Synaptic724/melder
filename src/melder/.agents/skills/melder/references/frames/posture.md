# Frame posture: a frame's mode and brakes

Read this when a frame must be dynamic, open to rifts or AI, or closed to structural changes.

Level: beginner to expert.

Surface: `configure_aether_frame()`, `conjure(dynamic=True)`, `md.Aether().find_frame(name).frame_configuration`,
`md.AethericFrameConfiguration`, `md.SystemState`

The posture is a frame's rule book. It is settled at the frame's first conjure and holds for every Spellbook of that
frame for as long as the frame lives. Set it before that.

## Beginner: set the mode before the first conjure

```python
"""Goal: make a frame dynamic before its first conjure, and see that the choice is final."""

import melder as md


class Service:
    """Anything bound."""


def main() -> None:
    """Configure, conjure, then try to change the mode."""
    book = md.Spellbook(aetheric_frame="ops")
    book.bind(spell=Service, existence="unique")
    # system_state, disposal and disposal_method_names must be passed; None leaves a value as it is.
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)

    # The first conjure settles the posture; later conjures in the frame inherit it without any flag.
    root = book.conjure(name="ops-root")
    peer = md.Spellbook(aetheric_frame="ops").conjure(name="ops-peer")
    assert root.link(peer) is True  # linking needs a dynamic frame

    for any_book in (book, md.Spellbook(aetheric_frame="ops")):
        try:
            any_book.configure_aether_frame(system_state="automatic", disposal=None, disposal_method_names=None)
        except RuntimeError as error:
            assert "frozen" in str(error)
        else:
            raise AssertionError("expected a refusal")

    # conjure(dynamic=True) settles a frame that nothing has settled yet...
    fast = md.Spellbook(aetheric_frame="fast").conjure(dynamic=True)
    # ...but on a settled frame the flag is ignored: the frame's mode wins.
    calm = md.Spellbook(aetheric_frame="calm").conjure(name="calm-1")
    late = md.Spellbook(aetheric_frame="calm").conjure(dynamic=True, name="calm-2")
    try:
        late.link(calm)
    except RuntimeError as error:
        assert "Linking is disabled" in str(error)
        print("a settled automatic frame stays automatic")
    else:
        raise AssertionError("expected a refusal")
    for conduit in (root, peer, fast, calm, late):
        conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: turn verbs off, and read what a frame allows

```python
"""Goal: refuse linking, binding and contract changes frame-wide, and read the posture back."""

import melder as md


class Cache:
    """A spell to lend."""


def refused(action_name: str, error: RuntimeError) -> None:
    """Check that a brake refused, and say which."""
    assert "disable" in str(error).lower()
    print(action_name, "refused")


def main() -> None:
    """Put one brake on each of three frames."""
    links = md.Spellbook(aetheric_frame="no-links")
    links.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                 disable_linking=True)
    one, two = links.conjure(name="one"), md.Spellbook(aetheric_frame="no-links").conjure(name="two")
    try:
        one.link(two)
    except RuntimeError as error:
        refused("link", error)
    else:
        raise AssertionError("expected a refusal")

    # disable_bind refuses bind and scan at any time, before conjure too.
    sealed = md.Spellbook(aetheric_frame="no-bind")
    sealed.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, disable_bind=True)
    try:
        sealed.bind(spell=Cache, existence="unique")
    except RuntimeError as error:
        refused("bind", error)
    else:
        raise AssertionError("expected a refusal")

    # Links stay, contracts don't change: you can link, but not borrow or take back a spell.
    fixed = md.Spellbook(aetheric_frame="fixed-loans")
    fixed.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                 disable_contract_mutation=True)
    cache_id = fixed.bind(spell=Cache, existence="unique")
    owner = fixed.conjure(name="owner")
    borrower = md.Spellbook(aetheric_frame="fixed-loans").conjure(name="borrower")
    assert borrower.link(owner) is True
    try:
        borrower.add_spell_to_contract(spell_id=cache_id, conduit=owner)
    except RuntimeError as error:
        refused("borrow", error)
    else:
        raise AssertionError("expected a refusal")

    frame = md.Aether().find_frame("fixed-loans")
    assert frame is not None
    posture = frame.frame_configuration
    assert posture.system_state is md.SystemState.dynamic and posture.frozen
    assert posture.disable_contract_mutation and not posture.disable_linking
    assert posture.disable_mutations  # the "mutation" transaction is opt-in: off by default
    for conduit in (one, two, borrower, owner):
        conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: rift consent, AI, and a refused value

```python
"""Goal: open a frame to rifts, and see what the other knobs refuse."""

import melder as md


def configuration(frame_name: str) -> md.AethericFrameConfiguration:
    """Return the posture of a live frame."""
    frame = md.Aether().find_frame(frame_name)
    assert frame is not None
    return frame.frame_configuration


def main() -> None:
    """Set rift consent, then the rules that fail."""
    book = md.Spellbook(aetheric_frame="observed")
    book.configure_aether_frame(
        system_state=None, disposal=None, disposal_method_names=None,
        rift_enabled=True,  # the frame's consent to be read by a rift
        max_transaction_wait_time_in_seconds=5.0,  # how long a change waits on a busy scope
    )
    root = book.conjure()
    posture = configuration("observed")
    assert posture.rift_enabled and posture.system_state is md.SystemState.automatic
    root.cleanup()

    # ai_native needs a dynamic frame. The rule is checked when the posture settles, at conjure.
    ai = md.Spellbook(aetheric_frame="ai")
    ai.configure_aether_frame(system_state=None, disposal=None, disposal_method_names=None, ai_native=True)
    try:
        ai.conjure()
    except ValueError as error:
        assert "requires system_state to be dynamic" in str(error)
    else:
        raise AssertionError("expected a refusal")
    ai.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    ai.conjure().cleanup()
    assert configuration("ai").ai_native_enabled

    # Values are written one by one: a refused one leaves the earlier ones in place. Call again, corrected.
    half = md.Spellbook(aetheric_frame="half")
    try:
        half.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None,
                                    max_transaction_wait_time_in_seconds=0)
    except ValueError:
        assert configuration("half").system_state is md.SystemState.dynamic
    else:
        raise AssertionError("expected a refusal")


if __name__ == "__main__":
    main()
```

## Expert: the posture object itself

```python
"""Goal: see how md.AethericFrameConfiguration checks, freezes and resets a posture."""

import melder as md


def main() -> None:
    """Build a posture object; Melder never takes one from you, so this only shows its rules."""
    # No empty constructor: four values are required, the rest have defaults.
    posture = md.AethericFrameConfiguration(
        origin_spellbook_id=None, system_state="automatic", ai_native_enabled=False, rift_enabled=False)
    # with_* changes this object and returns it; nothing is copied.
    assert posture.with_disable_linking(True) is posture
    posture.with_ai_native(True)
    try:
        posture.validate()  # raises; it never returns False
    except ValueError as error:
        assert "dynamic" in str(error)
    else:
        raise AssertionError("expected a refusal")

    # dynamic_defaults() and automatic_defaults() reset EVERY field first, your earlier choices included.
    posture.dynamic_defaults()
    assert posture.system_state is md.SystemState.dynamic
    assert posture.disable_linking is False and posture.ai_native_enabled is False

    assert posture.with_rift_enabled().finalize() is posture
    try:
        posture.with_system_state("automatic")
    except RuntimeError as error:
        assert "frozen" in str(error)
    else:
        raise AssertionError("expected a refusal")
    assert posture.rift_enabled  # freezing keeps the values
    posture.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `RuntimeError` "frozen": the posture settled at the first conjure. Configure before it, or use another frame.
- `ValueError`: `ai_native` on an automatic frame (at conjure), an unknown `system_state`, a wait of 0 or less, or an
  absolute `system_cache_root_path` (it names a folder inside Melder's cache folder).
- `TypeError`: a brake that isn't a bool, or `configure_aether_frame()` without its three required keywords.
- A brake refuses its verb with `RuntimeError`: `disable_linking`, `disable_bind`, `disable_conduit_cluster`,
  `disable_transfer_of_ownership`, `disable_contract_mutation` and `disable_all_transactions_after_conjure` (bind,
  link and the others, once conjured).
- `disable_mutations` is on by default. It refuses `transaction("mutation")` only: `bind_inactive()` and
  `notch_spell()` still work.
- The other knobs: `rift_enabled`, `ai_native`, `system_caching_enabled` (on), `system_cache_root_path`,
  `shared_framewide_spellbook_configuration`, `max_transaction_wait_time_in_seconds` (30.0).
- You can't pass an `AethericFrameConfiguration` to a Spellbook; `configure_aether_frame()` covers all of it.
- `disposal_method_names` can't be set on a finalized `SpellbookConfiguration` (`RuntimeError`): name them with
  `with_disposal_method_names()` before `with_defaults()`.

## Next

- [Frames](../frames/frames.md): what a frame keeps apart, and how to find and end one.
- [Attach your frame](../rooms/attach-your-frame.md): what a rift needs from the posture.
- [Transactions](../runtime-change/transactions.md): changing a dynamic world after conjure.
