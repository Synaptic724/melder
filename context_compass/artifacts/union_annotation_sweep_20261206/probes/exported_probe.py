"""Print the spell_id of a trivial user subclass of each exported class defined in a module the sweep changed."""
import sys

import melder
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest

NAMES = ("Aether", "AetherConfiguration", "AetherConfigurationBuilder", "AethericFrameConfiguration", "Conduit",
         "Crystallizer", "CrystallizerConfigurationBuilder", "MutationResearch", "ProtocolCrafter", "Spell",
         "SpellBinder", "SpellContract", "SpellIndex", "SpellMap", "Spellbook", "ULID_Factory")
digest = SpellCodeDigest()
try:
    for name in NAMES:
        base = vars(melder)[name]
        try:
            subclass = type("User" + name, (base,), {"__module__": "user_app"})
        except TypeError as error:
            sys.stdout.write(f"{name} cannot-subclass {error}\n")
            continue
        sys.stdout.write(f"{name} {digest.spell_id(subclass)}\n")
finally:
    digest.cleanup()
