# Compositions and impact

Read this when you treat several versions as one subsystem, ask what a change reaches, or tag work with its purpose.

Level: beginner to expert.

Surface: `md.MutationResearch()`: `register_group()`, `recompose_group()`, `compositions_of()`, `group_view()`,
`group_footprint_view()`, `group_impact_view()`, `group_drift_view()`, `group_history_view()`, `impact_view()`,
`diff_research()`, `set_active_campaign()`, `clear_active_campaign()`; `ResearchSet`: `create_lane()`,
`register_group()`, `campaign_view()`

A composition is a named roster of declared versions. It is a record only: it gates nothing and never runs.

## Beginner: Name a subsystem

```python
"""Pin versions together as one subsystem, grow it, and compare the two rosters."""

import melder as md


class Prices:
    """A billing version."""


class Tax:
    """A billing version."""


class Refunds:
    """Joins billing later."""


def main() -> None:
    """Register, evolve, compare."""
    research = md.MutationResearch()
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="shop")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    prices, tax, refunds = (book.bind(spell=spell, existence="unique") for spell in (Prices, Tax, Refunds))
    conduit = book.conjure(name="shop-root")
    research.research_set().create_lane("billing", lane_type="production")  # one lane per subsystem

    billing = research.register_group([prices, tax], lane="billing", reason="billing core")
    assert billing.member_spell_ids == sorted([prices, tax])  # a set: order and repeats don't count
    try:
        research.register_group([tax, prices, tax], lane="billing")  # the same roster has the same id
    except RuntimeError as known:
        assert "Rediscovery" in str(known)
    for roster in ([], ["never-declared"], [billing.group_id, refunds]):
        try:
            research.register_group(roster, lane="billing")
        except ValueError as refusal:  # members are declared versions, never other compositions
            print(refusal)

    grown = research.recompose_group(billing.group_id, add=[refunds], reason="refunds joined")
    assert grown.parent_group_ids == [billing.group_id]  # forward only: the old one stays as it was
    try:
        research.recompose_group(grown.group_id, add=[refunds], remove=[refunds])
    except RuntimeError as unchanged:
        assert "identical" in str(unchanged)
    assert research.compositions_of(prices) == [{"group_id": grown.group_id, "lane_name": "billing"}]
    verdict = research.diff_research(billing.group_id, grown.group_id)["result"]  # compares members
    assert verdict["added_members"] == [refunds] and not verdict["removed_members"]
    try:
        research.diff_research(billing.group_id, refunds)
    except ValueError as mixed:
        assert "COMPOSITION" in str(mixed)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Tag work with a campaign

```python
"""A campaign names the effort behind changes; declarations carry it without being told."""

import melder as md


class Ledger:
    """A finance version."""


class Audit:
    """A finance version."""


def main() -> None:
    """Stamp, override, read back."""
    research = md.MutationResearch()
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="finance")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    research.set_active_campaign("q3-split")
    ledger = book.bind(spell=Ledger, existence="unique")  # stamped
    audit = book.bind(spell=Audit, existence="unique")
    conduit = book.conjure(name="finance-root")
    record = research.research_set()
    record.create_lane("finance")  # organising verbs are never stamped

    both = research.register_group([ledger, audit], lane="finance")
    assert both.campaign == "q3-split"
    assert record.register_group([audit], lane="finance").campaign is None  # the set's own verb: only what you pass
    research.clear_active_campaign()
    assert research.register_group([ledger], lane="finance", campaign="hotfix").campaign == "hotfix"

    view = record.campaign_view("q3-split")
    assert len(view["nodes"]) == 3  # the two binds and the group
    assert {step["act"] for step in view["transitions"]} == {"registered", "group_registered"}
    every = research.group_history_view(both.group_id)["entries"]  # no campaign means every effort
    only = research.group_history_view(both.group_id, campaign="q3-split")["entries"]
    assert len(only) < len(every)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: What a change to a subsystem reaches

```python
"""Ask what a subsystem's change reaches, and whether its files have moved. Needs the Crystallizer."""

import importlib
import sys
import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Group three modules of a chain of four and look at the reach."""
    # One module per class, each importing the one it needs: prices <- tax <- invoice <- report.
    dependent = '''from {module} import {needs}


class {name}:
    """{name}."""

    def __init__(self, needed: {needs}) -> None:
        """Keep what it needs."""
        self.needed = needed
'''
    sources = {
        "billing_prices": 'class Prices:\n    """Prices."""\n',
        "billing_tax": dependent.format(module="billing_prices", needs="Prices", name="Tax"),
        "billing_invoice": dependent.format(module="billing_tax", needs="Tax", name="Invoice"),
        "billing_report": dependent.format(module="billing_invoice", needs="Invoice", name="Report"),
    }
    with tempfile.TemporaryDirectory() as folder:
        for module_name, text in sources.items():
            Path(folder, module_name + ".py").write_text(text, encoding="utf-8")
        sys.path.insert(0, folder)
        research = md.MutationResearch()
        research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
        try:
            research.impact_view(module_name="billing_prices")
        except RuntimeError as custody:
            assert "custody is unavailable" in str(custody)
        crystallizer = md.Crystallizer()
        configuration = crystallizer.create_configuration().with_defaults()
        crystallizer.activate(configuration.with_user_source_root_paths([folder]).activate())
        book = md.Spellbook(aetheric_frame="chain",
                            configuration=md.SpellbookConfiguration("chain").with_defaults().finalize())
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        prices = book.bind(spell=importlib.import_module("billing_prices").Prices, existence="unique")
        tax = book.bind(spell=importlib.import_module("billing_tax").Tax, existence="unique")
        invoice = book.bind(spell=importlib.import_module("billing_invoice").Invoice, existence="unique")
        report = book.bind(spell=importlib.import_module("billing_report").Report, existence="unique")
        conduit = book.conjure(name="chain-root")
        research.research_set().create_lane("billing")
        billing = research.register_group([prices, tax, invoice], lane="billing")

        impact = research.group_impact_view(billing.group_id)
        assert impact["outbound_spells"] == [report] and impact["closure"] == 0.75  # 3 of 4 reached are members
        footprint = research.group_footprint_view(billing.group_id)["modules"]
        assert footprint == ["billing_invoice", "billing_prices", "billing_tax"]
        radius = research.impact_view(spell_id=prices)  # one version: who it reaches, which subsystems
        assert radius["affected_compositions"][0]["group_id"] == billing.group_id
        assert radius["research"][report]["lane_name"] == "default"
        with Path(folder, "billing_tax.py").open("a", encoding="utf-8") as edited:
            edited.write("RATE = 25\n")
        drift = research.group_drift_view(billing.group_id)  # only this subsystem's modules
        assert drift["counts"] == {"unchanged": 2, "drifted": 1}
        print("reaches outside:", impact["outbound_spells"][0][:12])
        conduit.cleanup()
        sys.path.remove(folder)


if __name__ == "__main__":
    main()
```

## Expert: Version moves, and two reads that mislead

```python
"""Record a version move, and see why each subsystem needs its own lane."""

import melder as md


class Prices:
    """The first price list."""


class PricesNext:
    """The next price list."""


class Tax:
    """A neighbour."""


class Mail:
    """A later bind."""


def main() -> None:
    """Behind, hidden and moved."""
    research = md.MutationResearch()
    research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
    book = md.Spellbook(aetheric_frame="moves")
    book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
    prices = book.bind(spell=Prices, spellframe="price", existence="unique", permissions="create",
                       binding_name="list")
    tax = book.bind(spell=Tax, existence="unique")
    mail = book.bind(spell=Mail, existence="unique")
    conduit = book.conjure(name="moves-root")
    core = research.register_group([prices, tax])  # no lane: "default"
    # "behind" only means "not the tip of its lane". On "default" any later bind does that.
    assert research.group_view(core.group_id)["behind_count"] == 2
    research.research_set().create_lane("shared")
    research.register_group([tax, mail], lane="shared")
    research.register_group([mail], lane="shared")
    # Only the newest composition of each lane counts as current: the one with `tax` is not reported.
    assert [row["group_id"] for row in research.compositions_of(tax)] == [core.group_id]

    research.stage_ancestry([prices])  # without this, the diff shows one removed and one added
    newer = conduit.bind_inactive(spell=PricesNext, spell_index=conduit.get_spell_by_spell_id(prices).spell_index,
                                  spellframe="price", existence="unique", permissions="create",
                                  binding_name="list")
    moved = research.recompose_group(core.group_id, add=[newer], remove=[prices])
    [move] = research.diff_research(core.group_id, moved.group_id)["result"]["version_moved"]
    assert (move["from_spell_id"], move["to_spell_id"]) == (prices, newer)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `ValueError`: an empty roster, an undeclared or composition member, removing a non-member, an empty campaign,
  diffing a composition with a version.
- `RuntimeError`: the same roster again, a recompose that changes nothing, custody reads without the Crystallizer.
- `set_active_campaign` stamps dynamic binds, notches and the root's group verbs; an explicit `campaign=` wins.
- Footprints list members without recorded custody under `unknown_custody_members`.
- Reach follows imports, not Melder's wiring: a class that gets a spell through a `Protocol` and never imports
  its module is not listed.

## Next

- [Research sets and lanes](../research/sets-and-lanes.md): lanes and declarations.
- [Diffs and recorded code](../research/diffs-and-recorded-code.md): what a member's code looks like.
- [Codegen room](../codegen/codegen-room.md): the `research_group_*` commands; only codegen rooms write.
