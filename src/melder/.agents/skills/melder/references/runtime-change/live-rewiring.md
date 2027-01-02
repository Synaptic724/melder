# Live rewiring

Read this when a running dynamic world must change: lend a spell, take it back, swap an implementation, or hold
agents out meanwhile.

Level: beginner to expert.

Surface: `link()`, `add_spell_to_contract()`, `transaction()`, `remove_spell_from_contract()`, `sever_link()`,
`bind_inactive()`, `notch_spell()`, `meld(spell_index_id=)`, `md.Nexus.disable_rift_gate()`, `close_and_wait_rift()`

Change happens through ordinary calls on live conduits. What is already built keeps what it was built with.

## Beginner: lend a spell across a link, then take it back

```python
"""Goal: lend one spell across a link while the world runs, then take it back."""

from functools import partial
from typing import Callable, Type

import melder as md


class Service:
    """The owner's spell."""


def refused(call: Callable[[], object], kind: Type[BaseException], expected: str) -> None:
    """Assert that the call raises this error type with this text."""
    try:
        call()
    except kind as error:
        assert expected in str(error), error
    else:
        raise AssertionError(f"expected {kind.__name__}")


def main() -> None:
    """Two dynamic conduits in one frame: link, pull, meld, take back."""
    owner_book = md.Spellbook(aetheric_frame="rewire")
    service_id = owner_book.bind(spell=Service, existence="unique", permissions="create")
    owner = owner_book.conjure(dynamic=True, name="owner")
    borrower = md.Spellbook(aetheric_frame="rewire").conjure(dynamic=True, name="borrower")
    pull = partial(borrower.add_spell_to_contract, spell_id=service_id, conduit=owner, permissions="create")

    refused(pull, RuntimeError, "Please link to this conduit")  # a contract needs a link first
    owner.link(borrower)
    # The BORROWER pulls: the conduit you name must own the spell. An owner cannot push.
    push = partial(owner.add_spell_to_contract, spell_id=service_id, conduit=borrower, permissions="create")
    refused(push, RuntimeError, "not owned by this conduit")
    assert pull()
    borrowed = borrower.meld(Service)
    assert borrowed is owner.meld(Service)  # one unique object, lent and not copied

    # Taking it back needs a link transaction that names both ends.
    give_back = partial(borrower.remove_spell_from_contract, spell_id=service_id, conduit=owner)
    refused(give_back, RuntimeError, "requires an active link transaction")
    with borrower.transaction("link", conduits=[borrower, owner]):
        assert give_back()
    refused(partial(borrower.meld, Service), KeyError, "No spell found")
    assert owner.meld(Service) is borrowed  # the object that was lent is untouched
    assert owner.sever_link(borrower) and borrower.get_links() == []
    borrower.cleanup()
    owner.cleanup()

    # A static world cannot be rewired at all.
    left = md.Spellbook(aetheric_frame="fixed").conjure(name="left")
    right = md.Spellbook(aetheric_frame="fixed").conjure(name="right")
    refused(partial(left.link, right), RuntimeError, "Linking is disabled for the current frame posture.")
    right.cleanup()
    left.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: swap a live implementation

```python
"""Goal: replace a live implementation: stage it, promote it, and know who still holds the old one."""

from typing import Protocol

import melder as md


class Pricing(Protocol):
    """The frame every version is bound under."""

    rate: int


class PricingV1:
    """The version that starts live."""

    rate = 100


class PricingV2:
    """The next version."""

    rate = 250


class PricingLoop:
    """A version that depends on itself."""

    def __init__(self, inner: Pricing) -> None:
        """Keep the inner price."""
        self.inner = inner


class Invoice:
    """A consumer that is built once."""

    def __init__(self, pricing: Pricing) -> None:
        """Keep the price it was built with."""
        self.pricing = pricing


def main() -> None:
    """Stage, notch, roll back, then notch a faulty version."""
    book = md.Spellbook(aetheric_frame="hot-swap")
    v1 = book.bind(spell=PricingV1, spellframe=Pricing, existence="unique", permissions="create")
    book.bind(spell=Invoice, existence="unique")
    conduit = book.conjure(dynamic=True, name="hot-swap-root")
    index = conduit.get_spell_by_spell_id(v1).spell_index
    invoice = conduit.meld(Invoice)

    def stage(version: type) -> str:
        """Add a version to the index, bound exactly like the first one; it is not live yet."""
        return conduit.bind_inactive(
            spell=version, spell_index=index, spellframe=Pricing, existence="unique", permissions="create",
        )

    v2 = stage(PricingV2)
    assert conduit.meld(spellframe=Pricing).rate == 100  # staging changes nothing
    conduit.notch_spell(spell_index=index, spell_id=v2)
    assert conduit.meld(spellframe=Pricing).rate == 250
    assert conduit.meld(Invoice) is invoice and invoice.pricing.rate == 100  # built objects keep the old one
    assert conduit.meld(spell_index_id=index.id).rate == 250  # the index id follows every notch
    try:
        conduit.meld(spell_id=v1)  # a spell_id names one version, and this one is parked now
    except KeyError as error:
        assert "is a parked version of SpellIndex" in str(error)
    else:
        raise AssertionError("a parked version must not meld")
    conduit.notch_spell(spell_index=index, spell_id=v1)  # rolling back is another notch
    assert conduit.meld(spellframe=Pricing).rate == 100

    # A version that depends on itself goes live broken and the notch raises: notch back.
    loop = stage(PricingLoop)
    try:
        conduit.notch_spell(spell_index=index, spell_id=loop)
    except md.SpellbookValidationError as error:
        assert "stays active and broken" in str(error)
    else:
        raise AssertionError("a self-dependency must be reported")
    assert index.selected_spell_id == loop
    conduit.notch_spell(spell_index=index, spell_id=v1)

    assert conduit.meld(spellframe=Pricing).rate == 100
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: hold a room's agents at its gate

```python
"""Goal: keep a room's agents out while you change the world, then let them back in or close for good."""

import threading
import time
from typing import Dict, List

import melder as md


def main() -> None:
    """Disable, enable and close the gate of one codegen room."""
    book = md.Spellbook(aetheric_frame="gated")
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
    )
    conduit = book.conjure(name="gated-root")
    nexus = md.Nexus()
    settings = nexus.create_configuration()
    settings.with_allowed_target_frame_names(["gated"])
    nexus.activate(settings)
    configuration = nexus.create_rift_configuration().with_space_type("codegen")
    rift = nexus.create_rift(configuration=configuration, rift_name="gated-agent")
    rift.create_frame_link("gated")
    commands = rift.space.command_system
    answers: List[Dict[str, object]] = []

    def agent() -> None:
        """One command from an agent."""
        answers.append(commands.execute_codegen("result = 1\n"))

    # A disabled gate holds new calls. By default they WAIT until it is enabled.
    nexus.disable_rift_gate(rift.id)
    held = threading.Thread(target=agent, daemon=True)
    held.start()
    held.join(timeout=0.5)
    assert held.is_alive() and answers == []  # parked; change the world here
    nexus.enable_rift_gate(rift.id)
    held.join(timeout=10)
    assert answers[0]["result"] == 1

    # "raise" refuses at once. With one thread, "wait" would hang forever.
    nexus.set_rift_gate_entry_mode(rift.id, "raise")
    nexus.disable_rift_gate(rift.id)
    try:
        commands.execute_codegen("result = 1\n")
    except RuntimeError as error:
        assert str(error) == "RiftGate entry is disabled."
    else:
        raise AssertionError("a disabled gate must refuse")
    nexus.enable_rift_gate(rift.id)

    # Drain without closing: hold new calls, wait for those inside to leave, change, let them in again.
    nexus.disable_rift_gate(rift.id)
    deadline = time.monotonic() + 5.0
    while nexus.count_active_rift_threads(rift.id):
        assert time.monotonic() < deadline, "a call did not leave"
        time.sleep(0.001)
    nexus.enable_rift_gate(rift.id)  # change the world before this line

    # A mistyped id does nothing and says nothing: check it first.
    nexus.disable_rift_gate("no-such-rift")
    assert nexus.get_rift_gate("no-such-rift") is None

    # Disabling does not wait for calls already inside. Closing does, and is final: a return means the
    nexus.close_and_wait_rift(rift.id, timeout=5.0)  # room drained, a timeout raises RuntimeError.
    assert nexus.count_active_rift_threads(rift.id) == 0
    nexus.enable_rift_gate(rift.id)  # does not reopen a closed gate
    try:
        commands.execute_codegen("result = 1\n")
    except RuntimeError as error:
        assert str(error) == "RiftGate is closed."
    else:
        raise AssertionError("a closed gate must stay closed")
    rift.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `link`, `bind_inactive` and `notch_spell` need a dynamic world; a static one raises `RuntimeError`.
- A borrower can ask only for permissions the spell grants (`RuntimeError`). After a removal or `sever_link` it builds
  nothing new from the spell; what it built and keeps stays usable.
- `bind_inactive` needs the index's spellframe and binding name (`ValueError`); bare binds are addressed by class name,
  so bind versions under a Protocol or a category. The same code twice raises `md.SpellIdCollisionError`.
- `notch_spell` on a version outside this Book and index raises `ValueError`. A broken version stays active and raises
  `md.SpellbookValidationError`; notch back by the old spell_id.
- A version that needs something nobody bound passes the notch; its first meld raises `md.UnresolvedInputError`.
- The Rift gate holds the room's calls only. A direct `meld` on a conduit is not held by it.

## Next

- [Versions and notch](../runtime-change/versions-and-notch.md): the index of versions in full.
- [Transactions](../runtime-change/transactions.md): the `transaction()` window.
- [Nexus and rifts](../rooms/nexus-and-rifts.md): rooms and their gates.
