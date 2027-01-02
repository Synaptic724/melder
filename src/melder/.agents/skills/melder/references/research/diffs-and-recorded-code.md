# Diffs and recorded code

Read this when you need the code of a recorded version, or what changed between two versions.

Level: beginner to expert.

Surface: `md.MutationResearch()`: `source_view()`, `module_view()`, `parts_view()`, `part_view()`,
`source_drift_view()`, `diff_research()`, `part_diff()`, `create_diff_engine()`; `md.DiffEngine`: `diff_materials()`,
`list_strategy_names()`; `md.Crystallizer().create_configuration()`, `with_user_source_root_paths()`,
`with_retain_user_sources()`

Versions are kept whole and diffs are computed when asked, never stored. The code itself comes from the
Crystallizer's record, so what you can read and compare is what it was told to keep.

## Beginner: Record your code and read it back

```python
"""Record your own module and read back what was recorded."""

import importlib
import sys
import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Record, then read at every grain."""
    rules_source = '''class Pricing:
    """Prices."""

    def quote(self, units: int) -> int:
        """Price some units."""
        return units * 10


def tax(amount: int) -> int:
    """A tenth."""
    return amount // 10
'''
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "price_rules.py").write_text(rules_source, encoding="utf-8")
        sys.path.insert(0, folder)
        rules = importlib.import_module("price_rules")
        crystallizer = md.Crystallizer()
        configuration = crystallizer.create_configuration().with_defaults()
        # Only files under these roots are fingerprinted (default: the working directory),
        # and their text is kept only with retention on.
        configuration.with_user_source_root_paths([folder]).with_retain_user_sources(True).activate()
        crystallizer.activate(configuration)
        research = md.MutationResearch()
        research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
        book = md.Spellbook(aetheric_frame="pricing",
                            configuration=md.SpellbookConfiguration("pricing").with_defaults().finalize())
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        pricing = book.bind(spell=rules.Pricing, existence="unique")
        conduit = book.conjure(name="pricing-root")

        module = research.source_view(pricing)["modules"]["price_rules"]  # every module of the version
        assert module["origin"] == "recorded" and "units * 10" in module["source"]
        assert research.module_view(pricing, "price_rules")["export_surface"] == ["Pricing", "tax"]
        parts = research.parts_view(pricing)["modules"]["price_rules"]["parts"]
        assert [part["name"] for part in parts] == ["Pricing", "tax"]  # top-level functions and classes
        assert research.part_view(pricing, "quote")["found"] is False  # a method is not a part
        assert research.source_view(pricing, module_name="nowhere")["unknown_module"]

        Path(folder, "price_rules.py").write_text(rules_source.replace("* 10", "* 100"), encoding="utf-8")
        assert research.source_drift_view()["drift"]["statuses"] == {"price_rules": "drifted"}
        assert "units * 10" in research.part_view(pricing, "Pricing")["text"]  # reads keep the recorded text
        print("recorded parts:", [part["name"] for part in parts])
        conduit.cleanup()
        sys.path.remove(folder)


if __name__ == "__main__":
    main()
```

## Intermediate: Stage an edited version and see what changed

```python
"""Stage an edited class beside the running one and compare them three ways."""

import importlib
import sys
import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Bind, edit, reload, stage, compare."""
    first_source = '''class Pricing:
    """Prices."""

    def quote(self, units: int) -> int:
        """Price some units."""
        return units * 10
'''
    edited_source = first_source.replace("units * 10", "units * 250")
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder, "quote_rules.py")
        source.write_text(first_source, encoding="utf-8")
        sys.path.insert(0, folder)
        rules = importlib.import_module("quote_rules")
        crystallizer = md.Crystallizer()
        configuration = crystallizer.create_configuration().with_defaults()
        configuration.with_user_source_root_paths([folder]).with_retain_user_sources(True).activate()
        crystallizer.activate(configuration)
        research = md.MutationResearch()
        research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
        book = md.Spellbook(aetheric_frame="quotes",
                            configuration=md.SpellbookConfiguration("quotes").with_defaults().finalize())
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        first = book.bind(spell=rules.Pricing, existence="unique", permissions="create", binding_name="price")
        conduit = book.conjure(name="quotes-root")

        source.write_text(edited_source, encoding="utf-8")
        rules = importlib.reload(rules)
        # Staged on the same index, bound the same way: recorded, but not what runs.
        edited = conduit.bind_inactive(spell=rules.Pricing,
                                       spell_index=conduit.get_spell_by_spell_id(first).spell_index,
                                       existence="unique", permissions="create", binding_name="price")
        assert research.residency_view(first)["runtime"] == "active"
        assert research.residency_view(edited)["runtime"] == "parked"

        lines = research.diff_research(first, edited)["result"]["module_diffs"]["quote_rules"]["unified_diff"]
        assert "+        return units * 250" in lines  # "source", the default: text lines
        shape = research.diff_research(first, edited, strategy="structural")["result"]
        change = shape["module_reports"]["quote_rules"]["changed_classes"]["Pricing"]["changed_methods"]
        assert change == {"quote": {"body_changed": True}}  # the signature did not move
        part = research.part_diff(first, edited, "Pricing")  # one class, with its blast radius
        assert part["identical"] is False and part["impact"]["affected_modules"] == ["quote_rules"]
        print("\n".join(part["unified_diff"]))
        conduit.cleanup()
        sys.path.remove(folder)


if __name__ == "__main__":
    main()
```

## Advanced: What a diff cannot see

```python
"""A diff compares recorded material only; check that it compared something before you trust it."""

import importlib
import sys
import tempfile
from pathlib import Path

import melder as md


def main() -> None:
    """Compare two different classes whose files were never recorded."""
    with tempfile.TemporaryDirectory() as folder:
        for name, rate in (("rate_low", 10), ("rate_high", 25)):
            source = f'class Rate:\n    """A rate."""\n\n    value = {rate}\n'
            Path(folder, name + ".py").write_text(source, encoding="utf-8")
        sys.path.insert(0, folder)
        low = importlib.import_module("rate_low")
        high = importlib.import_module("rate_high")
        research = md.MutationResearch()
        research.activate(md.MutationResearchConfigurationBuilder().with_defaults().activate())
        try:
            research.source_view("any")
        except RuntimeError as custody:  # code reads need the Crystallizer
            assert "custody is unavailable" in str(custody)
        crystallizer = md.Crystallizer()
        configuration = md.CrystallizerConfigurationBuilder().with_defaults()
        # The roots name your code. These two files are outside them, so nothing of them is recorded.
        crystallizer.activate(configuration.with_user_source_root_paths([Path(folder, "app")]).activate())
        book = md.Spellbook(aetheric_frame="rates",
                            configuration=md.SpellbookConfiguration("rates").with_defaults().finalize())
        book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
        first = book.bind(spell=low.Rate, existence="unique", binding_name="low")
        second = book.bind(spell=high.Rate, existence="unique", binding_name="high")
        conduit = book.conjure(name="rates-root")

        verdict = research.diff_research(first, second)["result"]
        # Nothing of these files was recorded, so nothing was compared: no module is listed either way.
        assert not (verdict["added_modules"] or verdict["identical_modules"])
        assert research.part_diff(first, second, "Rate")["left_found"] is False
        assert research.source_view(first)["modules"]["rate_low"]["origin"] == "live_disk"  # reads do read disk

        engine = research.create_diff_engine()  # yours to clean up
        left = {"spell_id": "a", "sources": {}, "fingerprints": {"rates": "1" * 64}}
        right = {"spell_id": "b", "sources": {}, "fingerprints": {"rates": "2" * 64}}
        assert engine.diff_materials(left, right)["result"]["changed_modules"] == ["rates"]  # fingerprints
        for strategy in ("structural", "parts"):  # these need text, and list what they could not read
            answer = engine.diff_materials(left, right, strategy=strategy)["result"]
            assert answer["text_unavailable_modules"] == ["rates"]
        print("check text_unavailable_modules and the module lists before you trust `identical`")
        engine.cleanup()
        conduit.cleanup()
        sys.path.remove(folder)


if __name__ == "__main__":
    main()
```

## Expert: Compare code that you have not bound

```python
"""Diff source you hold, such as a candidate before you run it."""

import melder as md


def main() -> None:
    """Hand the engine both sides yourself."""
    now_source = '''class Rate:
    """The rate in use."""

    def price(self, units: int) -> int:
        """Price some units."""
        return units * 10
'''
    candidate_source = now_source.replace("units: int)", "units: int, tax: int = 0)")
    candidate_source = candidate_source.replace("units * 10", "units * 10 + tax")
    engine = md.MutationResearch().create_diff_engine()
    assert engine.list_strategy_names() == ["parts", "source", "structural"]
    now = {"spell_id": "now", "sources": {"billing.rate": now_source}, "fingerprints": {}}
    candidate = {"spell_id": "candidate", "sources": {"billing.rate": candidate_source}, "fingerprints": {}}
    report = engine.diff_materials(now, candidate, strategy="structural")["result"]
    changed = report["module_reports"]["billing.rate"]["changed_classes"]["Rate"]["changed_methods"]
    assert changed["price"] == {"signature_changed": True, "body_changed": True}  # callers may be affected
    try:
        engine.diff_materials(now, candidate, strategy="semantic")
    except KeyError as unknown:
        print(unknown)
    engine.cleanup()
    try:
        engine.list_strategy_names()
    except RuntimeError as cleaned:
        assert "cleaned" in str(cleaned)


if __name__ == "__main__":
    main()
```

## Rules and errors

- `RuntimeError`: a code read or a diff of versions while the Crystallizer records nothing.
- `KeyError`: an unknown strategy, or a version that has no recorded custody.
- `structural` answers per module in `module_reports`; a changed class holds `added_methods`,
  `removed_methods`, `changed_methods` and `class_docstring_changed`.
- `diff_research` compares modules by name: versions in differently named modules show as added and removed
  modules. `part_diff` finds the class or function wherever it is. Both read recorded text only, never the disk.
- Materialized codegen modules are always recorded with their text. Keeping your own sources puts them into the
  checkpoints: turn retention on only for a store you trust.
- Strategies of your own are not possible through `md`: their base class is not exported.
- In a codegen room the same reads are `research_*` commands; `research_diff` there also defaults to `"source"`.

## Next

- [Codegen room](../codegen/codegen-room.md): the room commands and materialized modules.
- [Compositions and impact](../research/compositions-and-impact.md): blast radius and groups of versions.
- [Research sets and lanes](../research/sets-and-lanes.md): where versions are declared.
