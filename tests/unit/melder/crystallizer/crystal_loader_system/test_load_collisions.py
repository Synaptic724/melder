"""
What `LoadCollisions` finds, row by row, over a stand-in for the live world (GitHub #499).

The stand-ins answer what the check asks the real ones, and nothing else, so a new question fails here first. The whole
way through a real world is in `tests/integration/.../test_load_collides_with_nothing_integration.py`.
"""
import sys
from types import ModuleType
from typing import Dict, Iterable, List, Optional, Tuple

import pytest

from melder.aether.spellbook.bind.installed_packages import InstalledPackages
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest
from melder.crystallizer.crystal_loader_system import load_collisions
from melder.crystallizer.crystal_loader_system.load_collisions import LoadCollisions
from melder.crystallizer.synthetic_module import SyntheticModule


class Cart:
    """A class that the record has bound. Its module is loaded, because it is this one."""


class _Named:
    """Stand in for a root conduit."""

    def __init__(self, name: str) -> None:
        """Have a name."""
        self.name: str = name


class _Book:
    """Stand in for a Spellbook that holds a class."""

    def __init__(self, frame_name: str, conduit_name: Optional[str]) -> None:
        """Belong to a frame, and have a root unless its name is None."""
        self._aetheric_frame_name: str = frame_name
        self.conduit: Optional[_Named] = None if conduit_name is None else _Named(conduit_name)


class _Registry:
    """Stand in for the registry of spell ids."""

    def __init__(self) -> None:
        """Hold nothing yet, and remember what is asked for."""
        self.owners: Dict[str, _Book] = {}
        self.asked: List[str] = []

    def owner_of(self, spell_id: str) -> Optional[_Book]:
        """Return the Spellbook that holds the id."""
        self.asked.append(spell_id)
        return self.owners.get(spell_id)


class _Cloud:
    """Stand in for a frame's cloud."""

    def __init__(self, conduits: Iterable[str], clusters: Iterable[str]) -> None:
        """Know the names that are taken."""
        self._conduits: List[str] = list(conduits)
        self._clusters: List[str] = list(clusters)

    def has_conduit_name(self, name: str) -> bool:
        """Say whether a conduit has the name."""
        return name in self._conduits

    def has_cluster_name(self, name: str) -> bool:
        """Say whether a cluster has the name."""
        return name in self._clusters


class _Frame:
    """Stand in for a live frame."""

    def __init__(
            self, name: str, conduits: Iterable[str] = (), clusters: Iterable[str] = (),
            addresses: Iterable[Tuple[str, str]] = (),
    ) -> None:
        """Know the names and the addresses that are taken in it."""
        self.name: str = name
        self.conduit_cloud: _Cloud = _Cloud(conduits, clusters)
        self.spell_id_registry: _Registry = _Registry()
        self._addresses: List[Tuple[str, str]] = list(addresses)

    def has_lookup(self, key: Tuple[str, str]) -> bool:
        """Say whether a spell has the address."""
        return key in self._addresses


class _Root:
    """Stand in for Nexus and for MutationResearch."""

    def __init__(self) -> None:
        """Start switched off."""
        self.activated: bool = False


class _Aether:
    """Stand in for the Aether, with these frames alive."""

    def __init__(self, *frames: _Frame, process_wide: bool = True) -> None:
        """Know the live frames, and whether an id counts for the whole process."""
        self._frames: Dict[str, _Frame] = {frame.name: frame for frame in frames}
        self._spell_id_registry: _Registry = _Registry()
        self._installed_packages: InstalledPackages = InstalledPackages()
        self.process_wide_unique_spell_ids: bool = process_wide
        self.nexus: _Root = _Root()
        self.mutation_research: _Root = _Root()

    def find_frame(self, name: str) -> Optional[_Frame]:
        """Return the live frame, and never make one."""
        return self._frames.get(name)

    def list_frame_names(self) -> Tuple[str, ...]:
        """Name the live frames."""
        return tuple(self._frames)


def _crystal(**given: object) -> Dict[str, object]:
    """Describe `Cart` as the record does, with what a test changes."""
    return {
        "id": "recorded", "spellbook_id": "book", "spell_name": "Cart", "binding_name": None, "spellframe_name": None,
        "rebindability": "hydratable", "root_module_kind": "user_source", "root_module_name": __name__,
        "root_target_qualname": "Cart", **given,
    }


def _brought(**given: Dict[str, Dict[str, object]]) -> Dict[str, Dict[str, Dict[str, object]]]:
    """Describe a load that brings one Spellbook in the frame "ops", and what a test adds."""
    return {
        "frame": {}, "spellbook": {"book": {"frame_name": "ops"}}, "conduit": {}, "cluster": {}, "spell_crystal": {},
        **given,
    }


def _checks(rows: List[Dict[str, str]]) -> List[Tuple[str, str, str, str]]:
    """Leave the sentences out."""
    return [(row["check"], row["severity"], row["kind"], row["key"]) for row in rows]


def _live_id(target: object) -> str:
    """Work out the id that a bind would give."""
    digest = SpellCodeDigest()
    try:
        return digest.spell_id(target)
    finally:
        digest.cleanup()


def test_frame_that_is_free_is_information_and_one_that_is_taken_refuses() -> None:
    """A saved frame needs a free name. The rest of the record isn't looked at in a frame that is taken itself."""
    live = _Frame("ops", conduits=["pump"], clusters=["pod"], addresses=[("cart", "__default__")])
    aether = _Aether(live)
    aether._spell_id_registry.owners[_live_id(Cart)] = _Book("ops", "pump")
    brought = _brought(
        frame={"ops": {}, "shop": {}},
        conduit={"c": {"conduit_name": "pump", "spellbook_id": "book"}},
        cluster={"k": {"cluster_name": "pod", "frame_name": "ops"}},
        spell_crystal={"recorded": _crystal()},
    )

    rows = LoadCollisions.find(aether, brought, skip_existing=False)

    assert _checks(rows) == [
        ("frame_name_taken", "blocker", "frame", "ops"), ("frame_missing", "info", "frame", "shop"),
    ]
    assert "Aether().find_frame('ops').cleanup()" in rows[0]["detail"]


def test_class_of_a_taken_frame_that_is_bound_elsewhere_is_named_too() -> None:
    """Ending the frame wouldn't free it."""
    aether = _Aether(_Frame("ops"), _Frame("web"))
    aether._spell_id_registry.owners[_live_id(Cart)] = _Book("web", "site")

    rows = LoadCollisions.find(
        aether, _brought(frame={"ops": {}}, spell_crystal={"recorded": _crystal()}), skip_existing=False,
    )

    assert _checks(rows) == [
        ("frame_name_taken", "blocker", "frame", "ops"),
        ("spell_already_bound", "blocker", "spell_crystal", "recorded"),
    ]


@pytest.mark.parametrize("skip_existing, severity, words", [
    (False, "blocker", ["permanent_cleanup()", "delete_cluster('pod')"]),
    (True, "skipped_existing", ["is built without a name", "the saved members join it"]),
])
def test_names_that_are_taken_in_the_live_frame(skip_existing: bool, severity: str, words: List[str]) -> None:
    """Only the names that are taken count, each in the frame that it would go into. A conduit without one is free."""
    aether = _Aether(_Frame("ops", conduits=["pump"], clusters=["pod"]), _Frame("web", conduits=["free"]))
    brought = _brought(
        conduit={
            "c1": {"conduit_name": "pump", "spellbook_id": "book"},
            "c2": {"conduit_name": "free", "spellbook_id": "book"},
            "c3": {"conduit_name": None, "spellbook_id": "book"},
            "c4": {"conduit_name": "pump", "spellbook_id": "no such book"},
        },
        cluster={
            "k1": {"cluster_name": "pod", "frame_name": "ops"},
            "k2": {"cluster_name": "pod", "frame_name": "web"},
            "k3": {"cluster_name": "pod", "frame_name": "not alive"},
            "k4": {"cluster_name": None, "frame_name": "ops"},
        },
    )

    rows = LoadCollisions.find(aether, brought, skip_existing=skip_existing)

    assert _checks(rows) == [
        ("conduit_name_taken", severity, "conduit", "c1"), ("cluster_name_taken", severity, "cluster", "k1"),
    ]
    assert all(word in row["detail"] for word, row in zip(words, rows, strict=True))


def test_class_counts_as_it_is_now_and_not_as_it_was_recorded() -> None:
    """The load binds the live code. An older version of the class that is still bound under its own id is no collision."""
    aether = _Aether(_Frame("web"))
    aether._spell_id_registry.owners["recorded"] = _Book("web", "site")
    brought = _brought(spell_crystal={"recorded": _crystal()})

    assert LoadCollisions.find(aether, brought, skip_existing=False) == []

    aether._spell_id_registry.owners[_live_id(Cart)] = _Book("web", "site")
    rows = LoadCollisions.find(aether, brought, skip_existing=False)
    assert _checks(rows) == [("spell_already_bound", "blocker", "spell_crystal", "recorded")]
    assert "Cart is already bound in the conduit 'site' of the frame 'web'" in rows[0]["detail"]


def test_class_whose_module_is_not_loaded_goes_by_its_recorded_id_and_nothing_is_imported() -> None:
    """A refused load changes nothing, and an import would."""
    aether = _Aether(_Frame("web"))
    aether._spell_id_registry.owners["recorded"] = _Book("web", None)
    name = "this"  # A module of the standard library that prints a poem when it is imported.
    sys.modules.pop(name, None)

    rows = LoadCollisions.find(
        aether, _brought(spell_crystal={"recorded": _crystal(root_module_name=name)}), skip_existing=False,
    )

    assert name not in sys.modules
    assert "that has no conduit yet. End that Spellbook with cleanup()." in rows[0]["detail"]


def test_payload_without_an_id_goes_by_its_key() -> None:
    """With ids that count for each frame, a key holds the id and the frame."""
    aether = _Aether()
    aether._spell_id_registry.owners["abc"] = _Book("web", None)
    crystal = _crystal()
    del crystal["id"]

    rows = LoadCollisions.find(aether, _brought(spell_crystal={"abc@ops": crystal}), skip_existing=False)

    assert _checks(rows) == [("spell_already_bound", "blocker", "spell_crystal", "abc@ops")]


def test_start_with_nothing_alive_reads_no_code(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    With nothing alive there is nothing to look for, so the check works out no id. The recorded ones are asked for all
    the same, because a Spellbook that never conjured outlives its frame.
    """

    class Costly:
        """Stand in for what works out ids."""

        def __init__(self) -> None:
            """Fail, because nobody should need it here."""
            raise AssertionError("The check worked out an id with nothing alive.")

    monkeypatch.setattr(load_collisions, "SpellCodeDigest", Costly)
    aether = _Aether()

    assert LoadCollisions.find(aether, _brought(spell_crystal={"recorded": _crystal()}), skip_existing=False) == []
    assert aether._spell_id_registry.asked == ["recorded"]


@pytest.mark.parametrize("given", [
    {"rebindability": "replay_required"},
    {"spellbook_id": "no such book"},
    {"root_target_qualname": "Gone"},
    {"root_target_qualname": "Cart.gone.further"},
])
def test_class_that_the_load_does_not_bind_is_never_in_the_way(given: Dict[str, object]) -> None:
    """An object from before its bind, a spell without its Spellbook, and a class that its module no longer has."""
    aether = _Aether(_Frame("ops", addresses=[("cart", "__default__")]))
    aether._spell_id_registry.owners["recorded"] = _Book("web", "site")

    brought = _brought(spell_crystal={"recorded": _crystal(**given)})

    assert LoadCollisions.find(aether, brought, skip_existing=False) == []


@pytest.mark.parametrize("given, address, words", [
    ({}, ("cart", "__default__"), "as 'Cart' in the frame 'ops'"),
    ({"spellframe_name": "Baskets"}, ("baskets", "__default__"), "as 'Baskets' in the frame 'ops'"),
    ({"binding_name": "blue"}, ("cart", "blue"), "as 'Cart' with the binding name 'blue' in the frame 'ops'"),
])
def test_address_that_another_spell_has(given: Dict[str, object], address: Tuple[str, str], words: str) -> None:
    """The address is the spellframe or else the name, with the binding name. It counts in the live frame only."""
    brought = _brought(spell_crystal={"recorded": _crystal(**given)})

    rows = LoadCollisions.find(_Aether(_Frame("ops", addresses=[address])), brought, skip_existing=False)

    assert _checks(rows) == [("address_taken", "blocker", "spell_crystal", "recorded")]
    assert words in rows[0]["detail"]
    assert LoadCollisions.find(_Aether(_Frame("web", addresses=[address])), brought, skip_existing=False) == []
    assert LoadCollisions.find(_Aether(_Frame("ops", addresses=[("else", "x")])), brought, skip_existing=False) == []


def test_class_counts_in_its_own_frame_only_where_ids_count_for_each_frame() -> None:
    """The registry of the live frame answers, and never that of another one or of the Aether."""
    ops, web = _Frame("ops"), _Frame("web")
    aether = _Aether(ops, web, process_wide=False)
    for registry in (web.spell_id_registry, aether._spell_id_registry):
        registry.owners[_live_id(Cart)] = _Book("web", "site")
    brought = _brought(spell_crystal={"recorded@ops": _crystal()})

    assert LoadCollisions.find(aether, brought, skip_existing=False) == []

    ops.spell_id_registry.owners[_live_id(Cart)] = _Book("ops", "mine")
    assert _checks(LoadCollisions.find(aether, brought, skip_existing=False)) == [
        ("spell_already_bound", "blocker", "spell_crystal", "recorded@ops"),
    ]


def test_modules_with_other_code(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Every module that the load would build from its text counts, each once. The class in one of them isn't looked at,
    because it isn't the one that was saved. A module that came from a file can't be ended the same way.
    """

    def module(name: str, text: str) -> SyntheticModule:
        """Make a module that an agent has written, and show it to Python."""
        made = SyntheticModule(
            module_name=name, spell_crystal_id="x", source_text=text, source_sha256="x", binding_signature="x",
        )
        monkeypatch.setitem(sys.modules, name, made)
        return made

    changed, same = module("agent_changed", "A = 2\n"), module("agent_same", "B = 1\n")
    changed.__dict__["Cart"] = Cart
    monkeypatch.setitem(sys.modules, "agent_file", ModuleType("agent_file"))
    sources: Dict[str, object] = {
        "agent_changed": {"source_text": "A = 1\n"}, "agent_same": {"source_text": "B = 1\n"},
        "agent_file": {"source_text": "C = 1\n"}, "agent_not_loaded": {"source_text": "D = 1\n"},
    }
    aether = _Aether(_Frame("web"))
    aether._spell_id_registry.owners[_live_id(Cart)] = _Book("web", "site")
    made = {"root_module_kind": "synthetic_module", "synthetic_module_sources": sources}
    brought = _brought(spell_crystal={
        "one": _crystal(id="one", root_module_name="agent_changed", **made),
        "two": _crystal(id="two", root_module_name="agent_not_loaded", **made),
        "three": _crystal(
            id="three", root_module_name="from_a_file", synthetic_module_sources={"agent_same": {"source_text": "E"}},
        ),
    })

    rows = LoadCollisions.find(aether, brought, skip_existing=False)

    assert _checks(rows) == [
        ("module_has_other_code", "blocker", "synthetic_module", "agent_changed"),
        ("module_has_other_code", "blocker", "synthetic_module", "agent_file"),
    ]
    assert "sys.modules['agent_changed'].cleanup()" in rows[0]["detail"]
    assert "cleanup()" not in rows[1]["detail"]
    changed.cleanup()
    same.cleanup()


def test_nexus_and_research_count_only_when_the_load_brings_them_and_they_are_active() -> None:
    """One that is switched off, or that the record doesn't have, is in nobody's way."""
    aether = _Aether()
    both = _brought(nexus={"root": {}}, mutation_research={"root": {}})
    assert LoadCollisions.find(aether, both, skip_existing=False) == []

    aether.nexus.activated = aether.mutation_research.activated = True

    assert LoadCollisions.find(aether, _brought(), skip_existing=False) == []
    rows = LoadCollisions.find(aether, both, skip_existing=False)
    assert _checks(rows) == [
        ("mutation_research_active", "blocker", "mutation_research", "root"),
        ("nexus_active", "blocker", "nexus", "root"),
    ]
    assert "MutationResearch().deactivate()" in rows[0]["detail"]
    assert "Nexus().deactivate()" in rows[1]["detail"]


def test_refusal_says_what_why_and_how_to_go_on() -> None:
    """One line for each thing in the way, between what happened and what to do then."""
    blockers = [{"detail": "The frame 'ops' already exists."}, {"detail": "Nexus is active."}]

    lines = LoadCollisions.refusal(blockers).splitlines()

    assert lines[0].startswith("Load refused, because something that it brings is there already. Nothing was built")
    assert lines[1:3] == ["  - The frame 'ops' already exists.", "  - Nexus is active."]
    assert lines[3].startswith("Then load again.")
