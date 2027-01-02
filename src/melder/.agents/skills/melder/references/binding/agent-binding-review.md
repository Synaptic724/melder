# Review what agents bind

Read this when objects or classes proposed by an agent are bound into your Book.
Level: intermediate.

Surface: `Conduit.add_bind_hooks()`, `clear_bind_hooks()`, `md.HookExecutionError`, `md.Spell.metadata`

Three hook stages run on every bind: `pre` sees the reference, `activation` sees the new Spell before it is published,
`post` sees it once registered.

## Intermediate: refuse, annotate, audit

```python
"""Goal: refuse bad proposals, annotate accepted ones, and know which stage tells the truth."""

from typing import List

import melder as md


class Tool:
    """A tool that an agent proposes."""

    def __init__(self, version: int = 1) -> None:
        """Keep the version."""
        self.version = version


class OtherTool:
    """A second proposal."""


class Review:
    """The policy of one Book, with its own audit lists."""

    def __init__(self) -> None:
        """Start both lists empty."""
        self.activated: List[str] = []
        self.registered: List[str] = []

    def check(self, reference: object) -> bool:
        """Refuse by RAISING: the returned False is ignored."""
        if isinstance(reference, Tool) and reference.version != 1:
            raise ValueError("version 1 only")
        return False

    def annotate(self, spell: md.Spell) -> None:
        """Check the bind keywords and mark the Spell; the bind can still be refused after this."""
        if spell.metadata.get("submitted_by") != "agent":
            raise PermissionError("unknown submitter")
        spell.metadata["reviewed"] = True
        self.activated.append(spell.spell_name)

    def record(self, spell: md.Spell) -> None:
        """Runs only once the spell is registered."""
        self.registered.append(spell.spell_name)


def unavailable(spell: md.Spell) -> None:
    """A later post hook that fails."""
    raise RuntimeError("audit sink down")


def main() -> None:
    """Send good and bad proposals through the hooks."""
    book = md.Spellbook()
    conduit = book.conjure(dynamic=True, name="review")
    review = Review()
    conduit.add_bind_hooks(pre=[review.check], activation=[review.annotate], post=[review.record])

    for proposal, sender, phase, cause in (
        (Tool(2), "agent", "pre_bind", ValueError),
        (Tool(), "stranger", "bind_activation", PermissionError),
    ):
        try:
            conduit.bind(spell=proposal, existence="unique", submitted_by=sender)
        except md.HookExecutionError as error:
            assert error.phase == phase and isinstance(error.original_exception, cause)
        else:
            raise AssertionError("the proposal was registered")
    assert book.describe_spells_in_spellbook() == [] and review.registered == []

    tool = Tool()
    tool_id = conduit.bind(spell=tool, existence="unique", submitted_by="agent")
    assert book.find_spell_by_spell_id(tool_id).metadata == {"submitted_by": "agent", "reviewed": True}

    # The hooks belong to the Book, so `book.bind` runs them too. `activation` also runs for a bind
    # that is refused right after it: count registrations in `post` only.
    try:
        book.bind(spell=tool, existence="unique", submitted_by="agent")
    except md.SpellIdCollisionError:
        assert len(review.activated) == 2 and len(review.registered) == 1
    else:
        raise AssertionError("one object registers once")

    # A failing post hook reports, but the spell is already registered.
    conduit.add_bind_hooks(post=[unavailable])  # appended after `record`
    other = OtherTool()
    try:
        conduit.bind(spell=other, existence="unique", submitted_by="agent")
    except md.HookExecutionError as error:
        assert error.phase == "post_bind"
    else:
        raise AssertionError("the hook failure must reach the caller")
    assert conduit.meld(OtherTool) is other

    try:
        conduit.create_lesser_conduit().add_bind_hooks(pre=[review.check])
    except RuntimeError as error:
        assert "Only normal conduits" in str(error)
    else:
        raise AssertionError("a lesser must not set the Book's hooks")
    conduit.clear_bind_hooks()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- A hook refuses by raising; return values are ignored. The first failure stops its stage.
- `md.HookExecutionError` carries `phase` (`pre_bind`, `bind_activation`, `post_bind`), `hook_name` and
  `original_exception`.
- Only `post` means registered. A `post` failure does not undo the registration.
- `add_bind_hooks` appends; a non-callable raises `TypeError` and adds nothing; `clear_bind_hooks` removes all.
- Extra keywords of `bind` arrive as `spell.metadata`.
- A lesser conduit cannot set hooks (`RuntimeError`).

## Next

- [Hooks](hooks.md)
- [Scanning](scanning.md)
- [Errors from bind and conjure](../errors/bind-and-conjure.md)
