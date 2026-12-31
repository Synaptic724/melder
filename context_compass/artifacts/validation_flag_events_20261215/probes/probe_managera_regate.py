"""Probe: what re-gates ManagerA between its first refused meld and the override meld (collision test, 0.2.8335)."""
import tests.integration.melder.aether.conduit.test_annotation_category_collision_integration as t
from melder import Aether, Conduit, Spellbook


def validity(root: Conduit, name: str) -> str:
    """Return the lineage validity of the spell at (spectrum, name)."""
    spell = root._spellbook._spells_by_key.get(("spectrum", name)) if hasattr(root._spellbook, "_spells_by_key") else None
    if spell is None:
        for candidate in root._spellbook._spells.values():
            if candidate.spell_name == name:
                spell = candidate
    state = spell.system_state if spell is not None else None
    return str(state.validity) if state is not None else "no state"


Aether._reset_singleton_for_tests()
aether = Aether()
Spellbook._aether = aether
Conduit._aether = aether
root = t._dynamic_root("probe-regate")
spectrum_config = t.SpectrumConfig("spectrum-config")
iris = t.IrisConfig("iris")
root.bind(spell=t.Spectrum, existence="unique_per_conduit", spellframe="spectrum", binding_name="Spectrum",
          disposal_method_names=["cleanup"])
root.bind(spell=t.ManagerA, existence="unique_per_conduit", spellframe="spectrum", binding_name="ManagerA",
          disposal_method_names=["cleanup"])
root.bind(spell=spectrum_config, existence="unique", spellframe="spectrum", binding_name="SpectrumConfig")
root.bind(spell=iris, existence="unique", spellframe="spectrum", binding_name="IrisConfig")
print("before first meld:", validity(root, "ManagerA"))
t._refusal(lambda: root.meld(spellframe="spectrum", binding_name="ManagerA"))
print("after first meld:", validity(root, "ManagerA"))
t._refusal(lambda: root.bind(spell=t.LateManagerA, existence="unique_per_conduit", spellframe="spectrum",
                             binding_name="LateManagerA", disposal_method_names=["cleanup"]))
print("after LateManagerA bind:", validity(root, "ManagerA"))
root.bind(spell=t.ManagerB, existence="unique_per_conduit", spellframe="spectrum", binding_name="ManagerB",
          disposal_method_names=["cleanup"])
print("after ManagerB bind:", validity(root, "ManagerA"))
root.bind(spell=t.make_report, existence="unique", spellframe="spectrum", binding_name="make_report")
print("after make_report bind:", validity(root, "ManagerA"))
t._refusal(lambda: root.bind(spell=t.CommandCenter, existence="many", spellframe="command_center",
                             binding_name="center", disposal_method_names=["cleanup"]))
print("after CommandCenter bind:", validity(root, "ManagerA"))
root.cleanup()
