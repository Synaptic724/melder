# Research views

Read this when you want to see a recorded spell's code, what a change reaches, what drifted on disk, what happened
lately, or what a candidate edit would do, or to treat several versions as one subsystem.

Level: beginner to advanced.

Surface: `md.MutationResearch()`: `source_view()`, `module_graph_view()`, `impact_view()`, `source_drift_view()`,
`preview_candidate()`, `recent_activity_view()`, `research_set()` (`history()`, `heads()`), `register_group()`,
`recompose_group()`, `compositions_of()`, `group_view()`, `group_footprint_view()`, `group_impact_view()`,
`group_history_view()`; `md.CrystallizerConfiguration.with_user_source_root_paths()`, `with_retain_user_sources()`

With the Crystallizer and MutationResearch on, each bind on a dynamic frame is recorded: the spell's modules and its
place in the research record. The views answer from that record (and from disk for drift) and change nothing;
`register_group()` and `recompose_group()` add composition entries to it. Rooms offer these as `research_*`
commands (preview and grouping in codegen rooms only).

## Beginner: Read recorded code and what a change reaches

```python
"""Record two spells from two files, then read their code, module graph and blast radius."""

import importlib
import sys
import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Turn recording on before the first bind, then ask the views."""
    pricing_source = "class Pricing:\n    def __init__(self) -> None:\n        self.rate = 10\n"
    report_source = """import shop_pricing


class Report:
    def __init__(self, pricing: shop_pricing.Pricing) -> None:
        self.pricing = pricing
"""
    with tempfile.TemporaryDirectory() as home:
        source_root = Path(home, "src")
        source_root.mkdir()
        (source_root / "shop_pricing.py").write_text(pricing_source, encoding="utf-8")
        (source_root / "shop_report.py").write_text(report_source, encoding="utf-8")
        sys.path.insert(0, str(source_root))
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        research = md.MutationResearch()
        try:
            research.source_view("0" * 64)  # the views read the Crystallizer's record
        except RuntimeError as off:
            assert "activate the crystallizer" in str(off)

        settings = md.CrystallizerConfiguration().with_defaults()
        # Fingerprints and local import edges need the files under a user source root (default: the cwd).
        settings.with_user_source_root_paths((source_root,))
        settings.activate()
        md.Crystallizer().activate(settings)
        research.activate(research.create_configuration().with_defaults().activate())
        configuration = md.SpellbookConfiguration("shop").with_defaults().finalize()  # finalize before binding
        book = md.Spellbook(aetheric_frame="shop", configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        pricing = book.bind(spell=importlib.import_module("shop_pricing").Pricing, existence="unique")
        report = book.bind(spell=importlib.import_module("shop_report").Report, existence="unique")
        conduit = book.conjure(name="shop-root")

        view = research.source_view(pricing, module_name="shop_pricing")["modules"]["shop_pricing"]
        assert view["source"] == pricing_source and view["origin"] == "live_disk" and view["drifted"] is False
        graph = research.module_graph_view(report)
        assert graph["direct_dependencies"]["shop_report"] == ["shop_pricing"]
        assert graph["local_importers"]["shop_pricing"] == ["shop_report"]
        impact = research.impact_view(module_name="shop_pricing")  # everything that imports it, too
        assert set(impact["affected_spells"]) == {pricing, report}
        assert impact["research"][pricing]["lane_name"] == "default"  # joined with the research record

        assert research.source_view(pricing, module_name="shop_report")["unknown_module"]  # not its modules
        try:
            research.source_view("0" * 64)
        except KeyError as unknown:
            assert "No spell crystal recorded" in str(unknown)
        try:
            research.impact_view(spell_id=pricing, module_name="shop_pricing")
        except ValueError as refused:
            assert "one question per call" in str(refused)
        conduit.cleanup()
        md.Aether().cleanup()
        sys.path.remove(str(source_root))


if __name__ == "__main__":
    main()
```

- Without `module_name`, `source_view` also returns imported modules, standard library ones included: ask for one.

## Intermediate: Drift, recorded text and previewing a change

```python
"""Keep the bound text, notice an edit on disk, and preview a candidate that never runs."""

import importlib
import sys
import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Bind one class with text retention on, edit its file, then preview another edit."""
    pricing_source = "class Pricing:\n    def __init__(self) -> None:\n        self.rate = 10\n"
    with tempfile.TemporaryDirectory() as home:
        source_root = Path(home, "src")
        source_root.mkdir()
        (source_root / "tax_pricing.py").write_text(pricing_source, encoding="utf-8")
        sys.path.insert(0, str(source_root))
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        settings = md.CrystallizerConfiguration().with_defaults().with_user_source_root_paths((source_root,))
        # Retention keeps your source text in the record: it enables recorded reads and text diffs.
        settings.with_retain_user_sources(True)
        settings.activate()
        md.Crystallizer().activate(settings)
        research = md.MutationResearch()
        research.activate(research.create_configuration().with_defaults().activate())
        configuration = md.SpellbookConfiguration("tax").with_defaults().finalize()
        book = md.Spellbook(aetheric_frame="tax", configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        pricing = book.bind(spell=importlib.import_module("tax_pricing").Pricing, existence="unique")
        conduit = book.conjure(name="tax-root")

        (source_root / "tax_pricing.py").write_text("class Pricing:\n    pass\n", encoding="utf-8")
        drift = research.source_drift_view()["drift"]
        assert drift["statuses"]["tax_pricing"] == "drifted"
        assert pricing in drift["radii"]["tax_pricing"]["affected_spells"]
        view = research.source_view(pricing, module_name="tax_pricing")["modules"]["tax_pricing"]
        assert view["origin"] == "recorded" and view["source"] == pricing_source  # the text that was bound

        # Static analysis of a candidate against a recorded version: nothing executes, binds or records.
        candidate = "class Pricing:\n    def __init__(self) -> None:\n        self.rate = 12\n"
        preview = research.preview_candidate(candidate, against_spell_id=pricing)
        assert preview["parse_error"] is None and preview["defines"]["classes"] == ["Pricing"]
        lines = preview["diff"]["source"]["result"]["module_diffs"]["tax_pricing"]["unified_diff"]
        assert "-        self.rate = 10" in lines and "+        self.rate = 12" in lines
        assert preview["impact"]["affected_spells"] == [pricing]
        broken = research.preview_candidate("class Pricing\n", against_spell_id=pricing)
        assert broken["parse_error"]["line"] == 1 and broken["diff"] is None  # reported, not raised
        try:
            research.preview_candidate("")
        except ValueError as refused:
            assert "non-empty" in str(refused)
        conduit.cleanup()
        md.Aether().cleanup()
        sys.path.remove(str(source_root))


if __name__ == "__main__":
    main()
```

## Advanced: History and compositions

```python
"""Read a lane's history, pin versions into a composition, and evolve it."""

import tempfile

import melder as md


class Intake:
    """A member of the billing subsystem."""


class Ledger:
    """A member that depends on Intake."""

    def __init__(self, intake: Intake) -> None:
        """Keep the intake."""
        self.intake = intake


class Audit:
    """A spell outside the subsystem, in the same file."""


def main() -> None:
    """Group two versions, then add a third."""
    with tempfile.TemporaryDirectory() as home:
        md.Aether().configure(md.AetherConfigurationBuilder().with_defaults().with_melder_home(home).build())
        md.Crystallizer().activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
        research = md.MutationResearch()
        research.activate(research.create_configuration().with_defaults().activate())
        configuration = md.SpellbookConfiguration("billing").with_defaults().finalize()
        book = md.Spellbook(aetheric_frame="billing", configuration=configuration)
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        intake = book.bind(spell=Intake, existence="unique")
        ledger = book.bind(spell=Ledger, existence="unique")
        audit = book.bind(spell=Audit, existence="unique")
        conduit = book.conjure(name="billing-root")

        default_set = research.research_set("default")
        assert default_set.history(intake)["transitions"][0]["act"] == "registered"
        assert default_set.heads()["default"] == audit  # the newest entry on the lane
        assert research.recent_activity_view(limit=1)["entries"][0]["to_spell_id"] == audit

        group = research.register_group([intake, ledger], reason="billing")
        try:
            research.register_group([ledger, intake])  # a composition's id is its member set
        except RuntimeError as same:
            assert "Rediscovery" in str(same)
        view = research.group_view(group.group_id)
        assert view["member_count"] == 2 and view["behind_count"] == 2  # not their lane's tip (shared lane)
        impact = research.group_impact_view(group.group_id)
        # Impact is per module: Audit shares this file, so it is reached from outside the group.
        assert audit in impact["outbound_spells"] and impact["closure"] < 1.0
        assert "__main__" in research.group_footprint_view(group.group_id)["shared_modules"]

        grown = research.recompose_group(group.group_id, add=[audit])  # evolve, don't register again
        assert grown.parent_group_ids == [group.group_id]
        assert [row["group_id"] for row in research.compositions_of(intake)] == [grown.group_id]
        assert "group_recomposed" in [e["act"] for e in research.group_history_view(grown.group_id)["entries"]]
        assert research.impact_view(spell_id=grown.group_id)["member_count"] == 3  # a group answers as a unit
        try:
            research.preview_candidate("x = 1\n", against_spell_id=grown.group_id)
        except RuntimeError as composed:
            assert "COMPOSITION" in str(composed)  # preview against one member
        try:
            research.register_group(["0" * 64])
        except ValueError as undeclared:
            assert "not resident" in str(undeclared)
        conduit.cleanup()
        md.Aether().cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Record first: Crystallizer on, MutationResearch on, the frame dynamic, all before the bind. A static bind is not
  recorded, and a bind made before MutationResearch is on has no lane (its source can still be read).
- `RuntimeError` from `conjure` on a recorded dynamic frame: binds ran before the `SpellbookConfiguration` you
  passed was finalized. Finalize it before the first bind.
- `RuntimeError`: the Crystallizer is not recording. `KeyError`: no record of that id.
- Reach follows imports, not wiring: a class that gets a spell through a `Protocol` and never imports its
  module is not listed. The answer is spell ids, the changed spell's own versions included.
- A preview's text diff needs recorded source (`with_retain_user_sources(True)`, or synthetic modules); without
  it the row says `text_unavailable`.

## Next

- [Research sets and lanes](../research/sets-and-lanes.md): where versions live.
- [Diffs and recorded code](../research/diffs-and-recorded-code.md): part-level reads and version diffs.
- [Compositions and impact](../research/compositions-and-impact.md): compositions in depth.
- [Formations and grafts](../persistence/formations-and-grafts.md): save or move what these views read.
- [Foresight and composing](../codegen/foresight-and-composing.md): preview from a room.
