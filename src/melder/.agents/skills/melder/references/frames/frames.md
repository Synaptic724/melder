# Frames: separate worlds in one process

Read this when parts of a program must not share objects, or when you must find a frame or conduit you didn't keep.

Level: beginner to expert.

Surface: `md.Spellbook(aetheric_frame=...)`, `conjure(name=...)`, `md.Aether()`, `find_frame()`, `get_frame()`,
`list_frame_names()`, `get_conduit_by_name()`, `get_conduit_by_id()`, `frame.cleanup()`, `md.SpellIdCollisionError`

A frame has its own registries, its own posture and its own `unique` objects. Every Spellbook joins one frame:
`"default"` unless you name another, and naming a frame creates it.

## Beginner: give each world its own frame

```python
"""Goal: two tenants in one process, each with its own `unique` object at the same address."""

import melder as md


class Cache:
    """The shape of every tenant's cache."""


class NorthCache(Cache):
    """North's cache: a different class, so it has its own spell_id."""


class SouthCache(Cache):
    """South's cache: a different class, so it has its own spell_id."""


def main() -> None:
    """Build two worlds that share nothing but the code of Cache."""
    north = md.Spellbook(aetheric_frame="north")
    south = md.Spellbook(aetheric_frame="south")
    # The address (spellframe + binding_name) is per frame, so both worlds may use the same one.
    north.bind(spell=NorthCache, existence="unique", spellframe="tenant", binding_name="cache")
    south.bind(spell=SouthCache, existence="unique", spellframe="tenant", binding_name="cache")
    north_root = north.conjure()
    south_root = south.conjure()
    north_cache = north_root.meld(spellframe="tenant", binding_name="cache")
    south_cache = south_root.meld(spellframe="tenant", binding_name="cache")
    assert type(north_cache) is NorthCache and type(south_cache) is SouthCache
    assert north_root.meld(spellframe="tenant", binding_name="cache") is north_cache

    # A frame walls off objects, not identity: a spell_id is the hash of the class's code, so one class
    # can't be bound in a second frame, whatever name you give it there.
    west = md.Spellbook(aetheric_frame="west")
    try:
        west.bind(spell=NorthCache, existence="unique", binding_name="west-cache")
    except md.SpellIdCollisionError as error:
        assert "already registered" in str(error)
        print("one class is one spell: subclass it per world")
    else:
        raise AssertionError("expected a refusal")
    north_root.cleanup()
    south_root.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: what the Books of one frame share

```python
"""Goal: Books in one frame share its addresses and conduit names, not their spells."""

import melder as md


class Ledger:
    """The first Book's class."""


class Audit:
    """The second Book's class."""


def main() -> None:
    """Take an address and a root name once each, then try to reach across."""
    sales = md.Spellbook(aetheric_frame="shared")
    sales.bind(spell=Ledger, existence="unique", spellframe="store", binding_name="main")
    audit = md.Spellbook(aetheric_frame="shared")
    # One active spell per (spellframe, binding_name) in a frame, whichever Book binds it.
    try:
        audit.bind(spell=Audit, existence="unique", spellframe="store", binding_name="main")
    except RuntimeError as error:
        assert "already active in this frame" in str(error)
    else:
        raise AssertionError("expected a refusal")
    audit.bind(spell=Audit, existence="unique")

    first = sales.conjure()  # an unnamed root is registered as "default"
    try:
        audit.conjure()
    except ValueError as error:
        assert "already exists" in str(error)
        print("name every further root of a frame")
    else:
        raise AssertionError("expected a refusal")
    second = audit.conjure(name="audit")
    # A root melds only what its own Book binds, or borrows over a link.
    try:
        second.meld(spellframe="store", binding_name="main")
    except KeyError:
        print("a sibling root doesn't see the ledger")
    else:
        raise AssertionError("expected a refusal")
    # Links work inside one frame only, even between two dynamic frames.
    near = md.Spellbook(aetheric_frame="near").conjure(dynamic=True)
    far = md.Spellbook(aetheric_frame="far").conjure(dynamic=True)
    try:
        near.link(far)
    except RuntimeError as error:
        assert "different AethericFrames" in str(error)
    else:
        raise AssertionError("expected a refusal")
    for conduit in (near, far, first, second):
        conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: find frames and conduits through `md.Aether()`

```python
"""Goal: look up frames and conduits by name or id, and know which lookups create a frame."""

import melder as md


class Service:
    """Anything bound."""


def main() -> None:
    """Walk the frame lookups, then the conduit lookups."""
    aether = md.Aether()  # the one runtime of the process

    # Frame lookups never create a frame, "default" included.
    assert aether.list_frame_names() == () and aether.find_frame("default") is None
    try:
        aether.get_frame("orders")
    except ValueError as error:
        assert "does not exist" in str(error)
    else:
        raise AssertionError("expected a refusal")
    assert aether.list_frame_names() == ()

    book = md.Spellbook(aetheric_frame="orders")  # a Spellbook creates its frame
    book.bind(spell=Service, existence="unique")
    root = book.conjure(name="orders-root")
    request = root.create_lesser_conduit(name="request-1")
    worker = root.create_lesser_conduit()  # no name
    assert aether.get_frame("orders").name == "orders"

    # Root lookups see conjured roots only. get_conduit_by_name also finds named lessers, and
    # get_conduit_by_id finds any live conduit. Each takes the frame's name.
    assert aether.list_root_conduit_names("orders") == ("orders-root",)  # lessers are not roots
    assert aether.get_root_conduit_by_name("orders-root", "orders") is root
    assert aether.get_conduit_by_name("request-1", "orders") is request
    assert aether.get_conduit_by_id(worker.id, "orders") is worker
    # A conduit lookup never creates a frame you named...
    try:
        aether.count_root_conduits("billing")
    except ValueError:
        assert aether.find_frame("billing") is None
    else:
        raise AssertionError("expected a refusal")
    # ...but without a frame argument it means "default", and creates that one if it is missing.
    try:
        aether.get_conduit_by_name("orders-root")
    except ValueError as error:
        assert "not found in frame 'default'" in str(error)
    else:
        raise AssertionError("expected a refusal")
    assert "default" in aether.list_frame_names()
    # A lookup lends a reference; once its owner ends the scope, it no longer resolves.
    request.cleanup()
    try:
        aether.get_conduit_by_name("request-1", "orders")
    except ValueError:
        print("a returned scope doesn't resolve")
    else:
        raise AssertionError("expected a refusal")
    worker.cleanup()
    root.cleanup()
    assert aether.count_root_conduits("orders") == 0


if __name__ == "__main__":
    main()
```

## Expert: one class in many frames, and ending a frame

```python
"""Goal: make spell ids per frame, then end frames and see their names come free."""

import melder as md


class Cache:
    """One class used by two worlds."""


class Catalog:
    """A read-only catalog that every tenant reads."""


def main() -> None:
    """Set the id regime before the first frame, then end both frames."""
    aether = md.Aether()
    # The regime is sealed when the first frame is created: set it before any Spellbook or lookup.
    policy = aether.create_configuration().with_defaults()
    policy.with_process_wide_unique_spell_ids(False)
    aether.activate(policy.activate())

    north = md.Spellbook(aetheric_frame="north")
    south = md.Spellbook(aetheric_frame="south")
    assert north.bind(spell=Cache, existence="unique") == south.bind(spell=Cache, existence="unique")
    # One ready object can serve both worlds: bind that same object in each frame.
    shared = Catalog()
    north.bind(spell=shared, existence="unique", spellframe="catalog")
    south.bind(spell=shared, existence="unique", spellframe="catalog")
    north_root = north.conjure()
    south_root = south.conjure()
    assert north_root.meld(Cache) is not south_root.meld(Cache)
    assert north_root.meld(spellframe="catalog") is south_root.meld(spellframe="catalog")

    # A frame outlives its roots, posture included. Ending it frees the name.
    north_root.cleanup()
    north_frame = aether.find_frame("north")
    assert north_frame is not None
    north_frame.cleanup()
    assert north_frame.cleaned and aether.find_frame("north") is None
    # Ending a frame also ends whatever still lives in it.
    aether.find_frame("south").cleanup()
    try:
        south_root.meld(Cache)
    except RuntimeError:
        print("south's conduits ended with their frame")
    else:
        raise AssertionError("expected a refusal")


if __name__ == "__main__":
    main()
```

## Rules and errors

- `md.SpellIdCollisionError` (a `RuntimeError`): the object is bound already, by default anywhere in the process,
  until the conduit that owns it is cleaned up. Subclass it per frame, or set
  `with_process_wide_unique_spell_ids(False)` before the first frame (then one spell per frame).
- `RuntimeError` "already active in this frame": another Book holds that `spellframe`/`binding_name`.
- `ValueError` "already exists": two roots of one frame need two names; an unnamed root is `"default"`.
- A Spellbook conjures once; a second `conjure()` raises `RuntimeError`.
- `RuntimeError` on `link()`: the other conduit is in another frame. Frames never share spells; to share one
  object, bind it in each frame with `with_process_wide_unique_spell_ids(False)`.
- Frames are no security boundary: `md.Aether()` finds every frame's root conduits from anywhere.
- `get_frame()` and the conduit lookups raise `ValueError` for what isn't there, and `TypeError` for a frame name
  that isn't a string; `find_frame()` returns None. A Spellbook refuses an empty frame name with `ValueError`.
- The conduit lookups and `get_conduit_cloud()` create `"default"` when asked about it and it is missing; as the
  process's first frame that also seals the Aether configuration. To only look, use `find_frame()`.

## Next

- [Frame posture](../frames/posture.md): a frame's mode and brakes, settled at its first conjure.
- [Attach your frame](../rooms/attach-your-frame.md): let a rift read a frame.
- [Checkpoints](../persistence/checkpoints.md): record a world and build it again.
