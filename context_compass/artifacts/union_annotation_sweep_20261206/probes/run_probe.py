"""
Probe (melder_0, 2026-12-06; GitHub #357): print the spell_id of each class in `user_targets.py` with the melder
found first on sys.path, so a run against two checkouts shows which user spell_ids the union sweep moves.

    PYTHONPATH=<checkout>/src python -X gil=0 run_probe.py <this probes directory>

Results of the sweep's two runs (a9e4cd565 and the swept tree): ../runs/spell_id_probe.txt.
"""
import sys

sys.path.insert(0, sys.argv[1])
import melder
import user_targets
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest

digest = SpellCodeDigest()
try:
    for target in (user_targets.SubclassOfChangedProtocolCrafter, user_targets.SubclassOfChangedSpellMap,
                   user_targets.SubclassOfUnchangedCleanable, user_targets.HoldsMelderClassAsValue,
                   user_targets.PlainApplicationClass):
        sys.stdout.write(f"{target.__name__} {digest.spell_id(target)}\n")
finally:
    digest.cleanup()
sys.stdout.write("melder " + melder.__file__ + "\n")
