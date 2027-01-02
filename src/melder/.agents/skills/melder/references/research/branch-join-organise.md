# Branch, join and organise

Read this when you try changes on a side lane of the record and fold them back, or move the record elsewhere.

Level: beginner to expert.

Surface: `md.MutationResearch().research_set()`, `md.ResearchSet`: `create_lane()`, `register_spell()`, `join()`,
`attach()`, `detach()`, `archive()`, `heads()`, `lane_names()`, `get_lane()`, `walk()`, `snapshot_network()`,
`restore_network()`, `describe()`, `from_payload()`; `md.LaneState`

Lanes are the record's branches. A lane can be anchored on one version of another lane and joined into it later. It
is all bookkeeping: lanes never merge code, and no verb here changes what runs.

## Beginner: Branch from a version and join it back

```python
"""Cut a lane from the version in use, declare a draft on it, and join it back cleanly."""

import melder as md


class Pricing:
    """The version in use."""

    def quote(self) -> int:
        """Price it."""
        return 10


class PricingDraft:
    """A draft, bound in a frame that is not dynamic, so you place it yourself."""

    def quote(self) -> int:
        """Price it."""
        return 12


def main() -> None:
    """Branch, then join."""
    research = md.MutationResearch()
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="pricing")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    current = book.bind(spell=Pricing, existence="unique")  # declared on "default" by itself
    conduit = book.conjure(name="pricing-root")
    sandbox = md.Spellbook()
    draft = sandbox.bind(spell=PricingDraft, existence="unique")
    record = research.research_set()

    try:
        record.create_lane("try", attach_to="default")  # an anchor is a lane and a version
    except ValueError as half:
        assert "together" in str(half)
    try:
        record.create_lane("try", attach_to="default", attach_at_spell_id=draft)  # not on that lane
    except KeyError as wrong:
        assert "holds no identity" in str(wrong)
    lane = record.create_lane("try", attach_to="default", attach_at_spell_id=current)
    assert lane.anchor_spell_id == current and lane.node_count == 0  # it remembers, and copies nothing
    record.register_spell(draft, lane="try")

    record.join("try", into="default")  # clean: anchored on "default", whose tip is still the anchor
    assert [step["spell_id"] for step in record.walk("default")] == [current, draft]
    assert record.get_lane(record.residence_of(draft)).name == "default"  # the draft lives there now
    assert record.get_lane("try").state is md.LaneState.joined and "try" not in record.heads()
    try:
        record.register_spell("another-version", lane="try")  # a joined lane takes no more work
    except RuntimeError as closed:
        assert "is joined" in str(closed)
    sandbox.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: When the lane you join has moved

```python
"""A divergent join is refused; merge the code yourself, declare the result, then supersede."""

import melder as md


class Rate:
    """The version in use."""

    value = 10


class RaisedRate:
    """One idea."""

    value = 12


class RoundedRate:
    """Another idea."""

    value = 11


class MergedRate:
    """Both ideas, merged by hand."""

    value = 13


def main() -> None:
    """Two lanes from one version."""
    research = md.MutationResearch()
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="rates")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    current = book.bind(spell=Rate, existence="unique")
    conduit = book.conjure(name="rates-root")
    sandbox = md.Spellbook()
    raised, rounded, merged = (sandbox.bind(spell=spell, existence="unique")
                               for spell in (RaisedRate, RoundedRate, MergedRate))
    record = research.research_set()
    for name, version in (("raise", raised), ("round", rounded)):
        record.create_lane(name, attach_to="default", attach_at_spell_id=current)
        record.register_spell(version, lane=name)
    record.join("raise", into="default")

    try:
        record.join("round", into="default")  # "default" moved past the anchor
    except RuntimeError as diverged:
        assert "Divergent join" in str(diverged)  # the message names both tips
    # Nothing merges code for you. Declare your merged version with both parents, then supersede.
    node = record.register_spell(merged, lane="round", parent_spell_ids=[raised, rounded])
    assert node.parent_spell_ids == [raised, rounded]
    record.join("round", into="default", force=True, collapse=True)  # collapse: only the tip moves
    assert record.walk("default")[-1]["spell_id"] == merged
    assert [step["spell_id"] for step in record.walk("round")] == [rounded]  # the rest stays readable

    try:
        record.archive("default")  # every new bind is declared there, so it never closes
    except RuntimeError as guaranteed:
        print(guaranteed)
    sandbox.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Reorganise, and undo a mistake

```python
"""Anchor after the fact, undo a join from a snapshot, and retire a lane."""

import melder as md


class Policy:
    """The version in use."""


class PolicyDraft:
    """A draft placed on a lane."""


class PolicyLater:
    """Declared after the snapshot."""


def main() -> None:
    """Attach, snapshot, restore, detach, archive."""
    research = md.MutationResearch()
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="policy")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    current = book.bind(spell=Policy, existence="unique")
    conduit = book.conjure(name="policy-root")
    sandbox = md.Spellbook()
    draft = sandbox.bind(spell=PolicyDraft, existence="unique")
    later = sandbox.bind(spell=PolicyLater, existence="unique")
    record = research.research_set()
    record.create_lane("loose")  # no anchor
    record.register_spell(draft, lane="loose")

    record.attach("loose", onto="default", at_spell_id=current)  # anchoring after the fact
    before = record.snapshot_network()
    record.join("loose", into="default")
    record.restore_network(before)  # the join is undone
    assert record.get_lane("loose").state is md.LaneState.open

    record.detach("loose")  # forgets the anchor: joining it now needs force=True
    try:
        record.detach("loose")
    except RuntimeError as unanchored:
        assert "no anchor" in str(unanchored)
    record.create_lane("dead-end")
    record.archive("dead-end")  # out of heads(), still listed, still readable
    assert "dead-end" not in record.heads() and "dead-end" in record.lane_names()
    record.register_spell(later)

    record.restore_network(before)  # wholesale: lanes and declarations made after it are gone
    assert "dead-end" not in record.lane_names() and record.residence_of(later) is None
    assert record.journal.entries()[-1].describe()["act"] == "restored"  # the journal keeps everything
    try:
        record.restore_network("0" * 64)
    except KeyError as unknown:
        print(unknown)
    sandbox.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: Move a record as text

```python
"""Turn a set into JSON and build it again, identity and undo history included."""

import json

import melder as md


class Account:
    """A declared version."""


def main() -> None:
    """Describe, dump, rebuild."""
    research = md.MutationResearch()
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="accounts")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    account = book.bind(spell=Account, existence="unique")
    conduit = book.conjure(name="accounts-root")
    record = research.research_set()
    record.create_lane("later", attach_to="default", attach_at_spell_id=account)
    snapshot = record.snapshot_network()

    text = json.dumps(record.describe())  # plain values only, so no default= is needed
    rebuilt = md.ResearchSet.from_payload(json.loads(text))
    assert rebuilt.set_id == record.set_id  # the same set, not a copy with a new id
    assert rebuilt.lane_names() == record.lane_names()
    rebuilt.restore_network(snapshot)  # the undo history travelled with it
    assert rebuilt.walk("default")[0]["spell_id"] == account
    rebuilt.cleanup()  # a rebuilt set is yours: research does not hold it
    rebuilt.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `RuntimeError`: a divergent join without `force=True`; a type-mixing join with enforcement on; joining or
  archiving `default`; joining or anchoring a lane onto itself; work on a joined or archived lane; `detach` of a
  lane with no anchor.
- `KeyError`: an unknown lane (the message lists the known ones), an anchor version its lane doesn't hold, or a
  snapshot that is unknown or has aged out.
- `ValueError`: half an anchor, a parent the set doesn't hold.
- A dynamic `bind` is declared on `default` by itself and a version lives in one lane, so bind drafts in a frame
  that is not dynamic. `md.MutationResearch().load_recorded_composition({name: payload})` replaces every set.

## Next

- [Research sets and lanes](../research/sets-and-lanes.md): sets, lane types and ancestry staging.
- [Diffs and recorded code](../research/diffs-and-recorded-code.md): compare what is on two lanes.
- [Codegen room](../codegen/codegen-room.md): the `research_*` room commands for the same verbs.
