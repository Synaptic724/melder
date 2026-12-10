"""
Probe C13 of the correctness-defects epic (GitHub #209): a first frame that Nexus creates skips the first-frame seal.

`Aether._ensure_frame_locked` seals the spell-id regime from the installed configuration
(`_collapse_configuration_on_first_frame`) before it inserts the process's first frame. `Aether._create_frame`, the
strict path `NexusFrameManager._create_configuration` takes, inserts a frame without it, and a later `_ensure_frame`
finds a frame and skips the seal too. This probe compares the two first-frame paths with a per-frame configuration
installed through the public `Aether.configure`, then with nothing installed.

Run from the repository root with the GIL off:
    .venv_new/Scripts/python.exe -X gil=0 \
        context_compass/artifacts/correctness_defects_20261017/probes/probe_nexus_first_frame_regime.py "$(pwd -W)"
"""

import sys

sys.path.insert(0, sys.argv[1] + "/src")

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.spellbook import Spellbook
from melder.nexus.nexus import Nexus
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError


class Tenant:
    """A class bound in two frames: per-frame spell ids allow it, process-wide ids refuse the second bind."""


def reset() -> Aether:
    """
    Give the case a fresh Aether, Nexus and utility system, as the component tests do.

    Returns:
        Aether: The new Aether singleton, also published to Spellbook and Conduit.
    """
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    return aether


def per_frame_configuration(aether: Aether) -> AetherConfiguration:
    """
    Build an Aether configuration that asks for per-frame spell ids.

    Args:
        aether: The live Aether, whose factory builds the configuration.

    Returns:
        AetherConfiguration: Defaults with `process_wide_unique_spell_ids` False, not installed.
    """
    configuration = aether.create_configuration().with_defaults()
    configuration.set_process_wide_unique_spell_ids(False)
    return configuration


def enabled_nexus() -> Nexus:
    """
    Activate Nexus the way the frame-authoring component tests do (indexed frames, eight at most).

    Returns:
        Nexus: The active Nexus singleton.
    """
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("indexed")
    configuration.with_max_nexus_frame_count(8)
    nexus.activate(configuration)
    return nexus


def bind_in_two_frames(first: str, second: str) -> str:
    """
    Bind `Tenant` in a Spellbook of each of two frames and report the second bind.

    Args:
        first: The frame of the first Spellbook.
        second: The frame of the second Spellbook.

    Returns:
        str: Whether the second frame's bind registered or was refused.
    """
    Spellbook(aetheric_frame=first).bind(spell=Tenant, existence="unique")
    try:
        Spellbook(aetheric_frame=second).bind(spell=Tenant, existence="unique")
    except SpellIdCollisionError:
        return "the second frame's bind is refused (SpellIdCollisionError)"
    return "the second frame's bind registers"


def report(label: str, aether: Aether, first_frame: str) -> None:
    """
    Print what the process reports and runs after its first frame was born.

    Args:
        label: The case's name.
        aether: The live Aether.
        first_frame: The name of the process's first frame.

    Returns:
        None.
    """
    configuration = aether.configuration
    frame = aether.get_frame(first_frame)
    print(label)
    print(f"  Aether.process_wide_unique_spell_ids: {aether.process_wide_unique_spell_ids}")
    if configuration is None:
        print("  installed configuration: none")
    else:
        print(
            f"  installed configuration: process_wide_unique_spell_ids="
            f"{configuration.process_wide_unique_spell_ids}, frozen={configuration.frozen}"
        )
    print(f"  first frame '{first_frame}' uses the Aether's shared registry: "
          f"{frame.spell_id_registry is aether._spell_id_registry}")


def main() -> None:
    """
    Run the three cases and print each one's readings.

    Returns:
        None.
    """
    aether = reset()
    aether.configure(per_frame_configuration(aether))
    Spellbook(aetheric_frame="first")
    report("A: per-frame ids configured; the first frame born from a Spellbook (_ensure_frame)", aether, "first")
    print("  Tenant bound in frames f2 and f3:", bind_in_two_frames("f2", "f3"))

    aether = reset()
    aether.configure(per_frame_configuration(aether))
    enabled_nexus().frame_manager.create_dynamic_frame("ops")
    report("B: per-frame ids configured; the first frame born from Nexus (_create_frame)", aether, "ops")
    print("  Tenant bound in frames f2 and f3:", bind_in_two_frames("f2", "f3"))
    try:
        aether.configure(per_frame_configuration(aether))
        print("  configure() with per-frame ids again: accepted")
    except RuntimeError as error:
        print("  configure() with per-frame ids again: refused -", str(error).split(". A ")[0])

    aether = reset()
    enabled_nexus().frame_manager.create_dynamic_frame("ops")
    report("C: nothing configured; the first frame born from Nexus (_create_frame)", aether, "ops")


if __name__ == "__main__":
    main()
