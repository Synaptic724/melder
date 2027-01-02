# Research sets and lanes

Read this when you keep a record of which versions of your code exist, where each belongs, and who declared it.

Level: beginner to expert.

Surface: `md.MutationResearch`, `activate()`, `research_set()`, `create_research_set()`, `list_research_set_names()`,
`record_world_entry()`, `stage_ancestry()`, `residency_view()`, `ResearchSet.register_spell()`, `create_lane()`,
`lane_names()`, `heads()`, `walk()`, `history()`, `residence_of()`, `get_lane()`, `set_lane_type_enforcement()`,
`md.MutationResearchConfigurationBuilder`, `md.LaneType`, `md.LaneState`, `md.Crystallizer().create_profile()`

MutationResearch records declared versions (spell ids). A research set is one whole record: lanes, and a journal of
every change. It describes your world and never changes it. Lanes are the lines of versions inside a set.

## Beginner: Turn research on and read what a bind recorded

```python
"""Activate research, bind in a dynamic frame, and read what was declared."""

import melder as md


class Report:
    """A spell whose version research records."""


def main() -> None:
    """Bind once and read the record."""
    research = md.MutationResearch()  # the Aether built it; this looks it up
    # The configuration is activated first, then the root.
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())

    book = md.Spellbook(aetheric_frame="lab")
    # Only binds in a dynamic frame are declared, so set the posture before binding.
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    report_id = book.bind(spell=Report, existence="unique")
    conduit = book.conjure(name="lab-root")

    record = research.research_set()  # the "default" set
    lane_id = record.residence_of(report_id)  # a lane id, not a name; None when never declared
    assert record.get_lane(lane_id).name == "default"
    assert [step["spell_id"] for step in record.walk("default")] == [report_id]
    assert record.history(report_id)["transitions"][0]["act"] == "registered"
    assert record.heads() == {"default": report_id}  # the newest declared version of each open lane

    # A version lives in one lane. The same code gives the same id, so declaring it again is refused...
    try:
        record.register_spell(report_id)
    except RuntimeError as again:
        assert "Rediscovery" in str(again)
    assert research.record_world_entry(report_id) is False  # ...or skipped, with this verb
    try:
        record.history("never-declared")
    except KeyError as unknown:
        print(unknown)
    print("declared:", report_id[:12], "on lane default")
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Lanes, further sets and ancestry

```python
"""Add lanes, keep a second investigation apart, and record where a new version came from."""

import melder as md


class Invoice:
    """The running version."""


class InvoiceDraft:
    """A draft, bound in a frame that is not dynamic."""


class InvoiceNext:
    """The version that grows out of Invoice."""

    def total(self) -> int:
        """Add up."""
        return 0


def main() -> None:
    """Lanes, sets, then ancestry."""
    research = md.MutationResearch()
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="billing")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    invoice = book.bind(spell=Invoice, existence="unique")
    conduit = book.conjure(name="billing-root")
    sandbox = md.Spellbook()  # not dynamic: nothing is declared, so you place the draft yourself
    draft = sandbox.bind(spell=InvoiceDraft, existence="unique")
    record = research.research_set()

    lane = record.create_lane("candidate")
    assert lane.lane_type is md.LaneType.experiment and lane.state is md.LaneState.open  # the default type
    record.register_spell(draft, lane="candidate", reason="first draft")
    assert record.heads() == {"candidate": draft, "default": invoice}
    assert research.residency_view(draft)["runtime"] == "declared_only"  # declared, but not in a live world
    assert research.residency_view(invoice)["runtime"] == "active"
    for refused in (lambda: record.create_lane("candidate"), lambda: record.create_lane("x", lane_type="prod")):
        try:
            refused()
        except ValueError as refusal:  # a name is taken once, and the types are a fixed list
            print(refusal)

    audit = research.create_research_set("security-audit")  # its own lanes and journal
    assert audit.residence_of(invoice) is None  # each set holds only what was declared in it
    audit.register_spell(invoice, reason="to review")
    assert research.list_research_set_names() == ["default", "security-audit"]
    try:
        research.research_set("security-adit")
    except KeyError as typo:
        assert "security-audit" in str(typo)  # the error lists the sets that exist

    try:
        research.stage_ancestry(["nobody"])  # every parent must be declared already
    except ValueError as refusal:
        assert "not resident" in str(refusal)
    research.stage_ancestry([invoice])  # taken by the next new declaration, once
    successor = book.bind(spell=InvoiceNext, existence="unique")
    assert record.history(successor)["node"]["parent_spell_ids"] == [invoice]
    assert research.staged_ancestry is None
    sandbox.cleanup()
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: The research settings

```python
"""The two research settings, and what sealing and re-activating them does."""

import melder as md


class Core:
    """A version for the type rule."""


def main() -> None:
    """Configure, seal, activate, re-activate."""
    research = md.MutationResearch()
    builder = md.MutationResearchConfigurationBuilder().with_defaults()
    configuration = builder.with_lane_type_enforcement(True).activate()
    try:
        builder.build()  # a builder hands its configuration over once
    except RuntimeError as consumed:
        print(consumed)
    try:
        configuration.with_lane_type_enforcement(False)
    except RuntimeError as frozen:
        assert "after freeze" in str(frozen)
    research.activate(configuration)
    try:
        research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    except RuntimeError as active:
        assert "while it is active" in str(active)

    book = md.Spellbook(aetheric_frame="rules")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    core = book.bind(spell=Core, existence="unique")
    conduit = book.conjure(name="rules-root")
    record = research.research_set()
    # Enforcement: joining lanes of different types needs force=True.
    record.create_lane("release", lane_type="production", attach_to="default", attach_at_spell_id=core)
    try:
        record.join("release", into="default")  # "default" is a development lane
    except RuntimeError as mixed:
        assert "Type-mixing join" in str(mixed)
    assert research.create_research_set("other").lane_type_enforcement  # every set gets the setting
    record.set_lane_type_enforcement(False)  # one set can differ
    record.join("release", into="default")

    research.deactivate()  # keeps the configuration
    research.activate()
    assert research.research_set() is record  # what was declared is kept
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

- `with_lane_type_enforcement` is read by joins only. `with_unrestricted_module_mutations` is accepted and stored,
  but nothing reads it: do not rely on it.

## Expert: Separate records per profile

The Crystallizer stores what it records under a profile. Use one per body of work that must stay apart.

```python
"""Record into named profiles: what a checkpoint holds, what switching does, and what cannot be deleted."""

import melder as md


class Stock:
    """A spell recorded under "default"."""


def main() -> None:
    """Create, checkpoint, switch, clear and delete."""
    crystallizer = md.Crystallizer()
    try:
        crystallizer.list_profile_names()
    except RuntimeError as inactive:
        assert "not activated" in str(inactive)
    crystallizer.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
    configuration = md.SpellbookConfiguration("stock").with_defaults().finalize()
    book = md.Spellbook(aetheric_frame="stock", configuration=configuration)
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    book.bind(spell=Stock, existence="unique")
    conduit = book.conjure(name="stock-root")
    on_default = crystallizer.create_checkpoint()

    crystallizer.create_profile("staging")  # creates it and switches to it
    assert crystallizer.active_profile_name == "staging"
    on_staging = crystallizer.create_checkpoint()
    # A profile holds only what was recorded while it was active, and a checkpoint only its profile.
    assert "spell_crystal" not in crystallizer.describe_checkpoint(on_staging)["captured_counts"]
    assert "spell_crystal" in crystallizer.describe_checkpoint(on_default)["captured_counts"]
    crystallizer.set_active_profile("default")  # moves the pointer; copies nothing
    assert crystallizer.list_checkpoint_ids() == [on_default, on_staging]  # one ledger for all profiles
    assert crystallizer.describe_profile("staging")["spell_crystal_count"] == 0

    crystallizer.clear_profile("staging")  # empties it
    assert "staging" in crystallizer.list_profile_names()
    crystallizer.delete_profile("staging")  # removes it
    try:
        crystallizer.delete_profile("default")
    except ValueError as guaranteed:
        print(guaranteed)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `RuntimeError`: activating research with a configuration that is not activated, reconfiguring it while active,
  changing a sealed configuration, declaring an already declared version, type-mixing joins with enforcement on.
- `KeyError`: an unknown set or lane (the message lists the known ones), or history of an undeclared version.
- `ValueError`: a taken set or lane name, an unknown lane type, or an undeclared ancestry parent.
- `set_active_campaign(name)` stamps later declarations with a campaign: see compositions.

## Next

- [Branch, join and organise](../research/branch-join-organise.md): anchoring lanes and joining them.
- [Diffs and recorded code](../research/diffs-and-recorded-code.md): reading and comparing versions.
- [Compositions and impact](../research/compositions-and-impact.md): versions grouped as one subsystem.
- [Research views](../research/views.md): reading the record from a room.
