"""
Component: a room's research commands stay inside the worlds it is linked to (#428).

Two dynamic worlds hold classes from modules of their own: the room is linked to `open` only, while `other` holds the
rest. The crystallizer records the sources and MutationResearch records every version at bind, as in a live process.
Rooms then ask the research commands about both worlds, as an agent would.
"""
import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, ClassVar, Dict, List, Optional, Tuple

import pytest

import melder as md
from melder.aether.aether import Aether
from melder.aether.conduit.conduit import Conduit
from melder.crystallizer.asset_management.crystallizer_cache import CrystallizerCache
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.mutation_research.mutation_research import MutationResearch
from tests._codegen_system_support import reset_runtime_singletons
from tests._linked_roots_support import spell_id_of
from tests._rooms_support import Rooms

ROOM_KINDS: Tuple[str, str] = ("capability", "codegen")
UNKNOWN: str = "not in this room's reach"


class Sources:
    """
    The scratch modules of the two worlds, and of a later `Store`.

    Contract:
        - Each secret text stands in one module only, so an answer without it has none of that module's code.
    """

    OPEN: ClassVar[str] = '''class Store:
    """The open world's class."""

    def sell(self) -> str:
        return "store-code"


class Till:
    """Another class of the open world."""

    def ring(self) -> str:
        return "till-code"
'''
    OTHER: ClassVar[str] = '''class Vault:
    """A class of the world the room isn't linked to."""

    def open(self) -> str:
        return "vault-secret"


class Stash:
    """Another one."""

    def hide(self) -> str:
        return "stash-secret"
'''
    NEXT: ClassVar[str] = '''class Store:
    """A later version of the open world's Store."""

    def sell(self) -> str:
        return "store-code-next"
'''
    NAMES: ClassVar[Tuple[str, str, str]] = ("reach_open", "reach_other", "reach_next")


class Worlds(Rooms):
    """
    `Rooms` whose two worlds hold the scratch classes: `open` with Store and Till, `other` with Vault and Stash.
    """

    def __init__(self, shelves: Dict[str, Tuple[type, ...]]) -> None:
        """
        Make one world per entry and switch Nexus on for all of them.

        Args:
            shelves: World name to the classes its root binds.
        """
        self._shelves: Dict[str, Tuple[type, ...]] = shelves
        super().__init__(*shelves, most_frames=len(shelves))

    def _make_root(self, frame: str, disposal: Optional[Callable[[object], None]]) -> Conduit:
        """
        Conjure the dynamic root of one world with its classes.

        Args:
            frame: The world's name.
            disposal: Not used by these worlds.

        Returns:
            Conduit: The root, named `<frame>-root`.
        """
        book = md.Spellbook(
            aetheric_frame=frame, configuration=md.SpellbookConfiguration(frame).with_defaults().finalize(),
        )
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
        )
        for target in self._shelves[frame]:
            book.bind(spell=target, existence="unique", permissions="create")
        return book.conjure(name=f"{frame}-root")


class Setting:
    """
    The two worlds, their recorded versions, and the live research root.

    Contract:
        - `store`, `till` are versions of `open`; `vault`, `stash` of `other`.
    """

    def __init__(self, open_module: ModuleType, other_module: ModuleType) -> None:
        """
        Build the worlds and read their spell ids.

        Args:
            open_module: The imported `reach_open`.
            other_module: The imported `reach_other`.
        """
        self.rooms: Worlds = Worlds({
            "open": (open_module.Store, open_module.Till),
            "other": (other_module.Vault, other_module.Stash),
        })
        self.research: MutationResearch = Aether().mutation_research
        self.store: str = spell_id_of(self.rooms.roots["open"], "Store")
        self.till: str = spell_id_of(self.rooms.roots["open"], "Till")
        self.vault: str = spell_id_of(self.rooms.roots["other"], "Vault")
        self.stash: str = spell_id_of(self.rooms.roots["other"], "Stash")

    def commands(self, kind: str, *frames: str) -> Any:
        """
        Open a room of one kind on some worlds and return its command system.

        Args:
            kind: "capability" or "codegen".
            *frames: The linked worlds; `open` when none is given.

        Returns:
            Any: The room's command system.
        """
        return self.rooms.open(f"{kind}-reader", *(frames or ("open",)), kind=kind).space.command_system

    def group(self, *members: str) -> str:
        """
        Register a composition of recorded versions, through the research root.

        Args:
            *members: The versions.

        Returns:
            str: The composition's identity.
        """
        return self.research.register_group(list(members)).group_id


@pytest.fixture(autouse=True)
def fresh_runtime(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Give each test an Aether, a Nexus and a crystallizer cache of its own."""
    monkeypatch.setattr(
        CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: tmp_path / "__crystallizer_cache__"),
    )
    reset_runtime_singletons()
    yield
    reset_runtime_singletons()


@pytest.fixture()
def modules(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Tuple[ModuleType, ModuleType, ModuleType]]:
    """
    Write the scratch modules, record what is bound from now on, and import them.

    Args:
        tmp_path: The test's own directory.
        monkeypatch: Puts the sources on `sys.path` for the test only.

    Yields:
        Tuple[ModuleType, ModuleType, ModuleType]: `reach_open`, `reach_other`, `reach_next`.
    """
    root = tmp_path / "reach_src"
    root.mkdir()
    for name, text in zip(Sources.NAMES, (Sources.OPEN, Sources.OTHER, Sources.NEXT)):
        (root / f"{name}.py").write_text(text, encoding="utf-8")
        sys.modules.pop(name, None)
    monkeypatch.syspath_prepend(str(root))
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.with_user_source_root_paths((root,))
    configuration.with_retain_user_sources(True)
    configuration.activate()
    Crystallizer().activate(configuration)
    research = Aether().mutation_research
    research.configure(research.create_configuration().with_defaults().activate())
    research.activate(hydrate_from_record=False)
    importlib.invalidate_caches()
    yield tuple(importlib.import_module(name) for name in Sources.NAMES)
    for name in Sources.NAMES:
        sys.modules.pop(name, None)


@pytest.fixture()
def setting(modules: Tuple[ModuleType, ModuleType, ModuleType]) -> Setting:
    """The two worlds with their recorded versions."""
    return Setting(modules[0], modules[1])


READS: Dict[str, Callable[[Any, str, str], Any]] = {
    "history": lambda commands, version, module: commands.research_history(version),
    "residency": lambda commands, version, module: commands.research_residency(version),
    "source": lambda commands, version, module: commands.research_source(version),
    "module_graph": lambda commands, version, module: commands.research_module_graph(version),
    "module": lambda commands, version, module: commands.research_module(version, module),
    "part": lambda commands, version, module: commands.research_part(version, "Vault" if module == "reach_other"
                                                                      else "Store"),
    "parts": lambda commands, version, module: commands.research_parts(version),
    "impact": lambda commands, version, module: commands.research_impact(spell_id=version),
}


@pytest.mark.parametrize("kind", ROOM_KINDS)
@pytest.mark.parametrize("read", sorted(READS))
def test_a_read_of_another_worlds_version_is_refused(setting: Setting, kind: str, read: str) -> None:
    """Naming a version of a world the room isn't linked to raises, and gives nothing of it."""
    commands = setting.commands(kind)
    with pytest.raises(ValueError, match=UNKNOWN):
        READS[read](commands, setting.vault, "reach_other")


@pytest.mark.parametrize("kind", ROOM_KINDS)
@pytest.mark.parametrize("read", sorted(READS))
def test_a_read_of_a_linked_version_answers(setting: Setting, kind: str, read: str) -> None:
    """The same read of a version the linked world holds answers as before."""
    answer = READS[read](setting.commands(kind), setting.store, "reach_open")
    assert answer
    assert "vault-secret" not in repr(answer)


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_the_source_of_a_linked_version_is_given(setting: Setting, kind: str) -> None:
    """The linked world's code is still read."""
    answer = setting.commands(kind).research_source(setting.store)
    assert "store-code" in answer["modules"]["reach_open"]["source"]


@pytest.mark.parametrize("kind", ROOM_KINDS)
@pytest.mark.parametrize("swapped", (False, True))
def test_a_diff_with_a_side_of_another_world_is_refused(setting: Setting, kind: str, swapped: bool) -> None:
    """A diff and a part diff need both sides held, whichever side the other world's version is on."""
    commands = setting.commands(kind)
    sides = (setting.vault, setting.store) if swapped else (setting.store, setting.vault)
    with pytest.raises(ValueError, match=UNKNOWN):
        commands.research_diff(*sides)
    with pytest.raises(ValueError, match=UNKNOWN):
        commands.research_part_diff(*sides, "Store")


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_two_linked_versions_still_diff(setting: Setting, kind: str) -> None:
    """Versions of the linked world diff as before."""
    commands = setting.commands(kind)
    assert commands.research_diff(setting.store, setting.till)
    verdict = commands.research_part_diff(setting.store, setting.till, "Store")
    assert verdict["left_found"] is True
    assert "vault-secret" not in repr(verdict)


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_no_list_names_a_version_of_another_world(setting: Setting, kind: str) -> None:
    """Walk, heads, history, campaigns and the recent events name only versions the linked world holds."""
    setting.research.set_active_campaign("apollo")
    setting.research.stage_ancestry([setting.vault])
    setting.rooms.roots["open"].bind(spell=type("Late", (), {}), existence="unique", permissions="create")
    setting.research.clear_active_campaign()
    commands = setting.commands(kind)
    answers = [
        commands.research_walk(), commands.research_heads(), commands.research_history(setting.store),
        commands.research_campaign_view("apollo"), commands.research_recent(limit=100),
    ]
    text = repr(answers)
    assert setting.vault not in text
    assert setting.stash not in text
    assert setting.store in [row["spell_id"] for row in answers[0]]
    assert setting.till in [row["spell_id"] for row in answers[0]]


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_recent_counts_only_the_events_it_may_show(setting: Setting, kind: str) -> None:
    """The newest events of other worlds don't use up the window."""
    newest = setting.commands(kind).research_recent(limit=1)["entries"]
    assert [entry["to_spell_id"] for entry in newest] == [setting.till]


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_source_drift_reports_only_the_linked_worlds_modules(setting: Setting, kind: str) -> None:
    """The drift report names the modules of held versions only."""
    answer = setting.commands(kind).research_source_drift()
    assert "reach_open" in answer["drift"]["statuses"]
    assert "reach_other" not in repr(answer)
    assert setting.vault not in repr(answer)


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_impact_at_another_worlds_module_answers_as_unknown(setting: Setting, kind: str) -> None:
    """A module that only other worlds bind from answers like a module nobody knows."""
    answer = setting.commands(kind).research_impact(module_name="reach_other")
    assert answer.get("unknown_module") is True
    assert setting.vault not in repr(answer)
    assert answer.get("affected_spells", []) == []


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_composition_is_read_through_its_linked_members(setting: Setting, kind: str) -> None:
    """A composition across both worlds shows and reads only the member the room's world holds."""
    group = setting.group(setting.store, setting.vault)
    commands = setting.commands(kind)
    answers = {
        "view": commands.research_group_view(group),
        "impact": commands.research_group_impact(group),
        "footprint": commands.research_group_footprint(group),
        "history": commands.research_group_history(group),
        "drift": commands.research_group_drift(group),
        "source": commands.research_source(group),
        "parts": commands.research_parts(group),
        "graph": commands.research_module_graph(group),
    }
    text = repr(answers)
    assert setting.vault not in text
    assert "vault-secret" not in text
    assert "reach_other" not in text
    assert list(answers["view"]["members"]) == [setting.store]
    assert list(answers["source"]["members"]) == [setting.store]
    assert answers["history"]["member_spell_ids"] == [setting.store]


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_part_of_a_composition_is_searched_in_linked_members_only(setting: Setting, kind: str) -> None:
    """A part that only the other world's member has is not found."""
    group = setting.group(setting.store, setting.vault)
    answer = setting.commands(kind).research_part(group, "Vault")
    assert answer["found"] is False
    assert answer["searched_members"] == [setting.store]


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_two_compositions_diff_over_their_linked_members(setting: Setting, kind: str) -> None:
    """The composition diff leaves out the other world's members."""
    left = setting.group(setting.store, setting.vault)
    right = setting.group(setting.till, setting.stash)
    verdict = setting.commands(kind).research_group_diff(left, right)
    text = repr(verdict["result"])
    assert setting.vault not in text
    assert setting.stash not in text
    assert setting.store in text and setting.till in text


@pytest.mark.parametrize("kind", ROOM_KINDS)
@pytest.mark.parametrize("read", ("group_view", "group_impact", "group_footprint", "group_drift", "group_history"))
def test_a_composition_of_another_world_is_refused(setting: Setting, kind: str, read: str) -> None:
    """A composition with no member the room's world holds is out of reach."""
    group = setting.group(setting.vault, setting.stash)
    commands = setting.commands(kind)
    with pytest.raises(ValueError, match=UNKNOWN):
        getattr(commands, f"research_{read}")(group)


CODEGEN_WRITES: Dict[str, Callable[[Any, Setting], Any]] = {
    "create_lane": lambda commands, s: commands.research_create_lane("side", attach_to="default",
                                                                     attach_at_spell_id=s.vault),
    "attach": lambda commands, s: commands.research_attach("side", onto="default", at_spell_id=s.vault),
    "stage_ancestry": lambda commands, s: commands.research_stage_ancestry([s.store, s.vault]),
    "group_register": lambda commands, s: commands.research_group_register([s.store, s.vault]),
    "group_recompose": lambda commands, s: commands.research_group_recompose(s.group(s.store), add=[s.vault]),
    "preview": lambda commands, s: commands.research_preview("class Vault:\n    pass\n", against_spell_id=s.vault),
    "synthesize_donor": lambda commands, s: commands.research_synthesize(s.store, s.vault, take_classes=["Vault"]),
    "synthesize_base": lambda commands, s: commands.research_synthesize(s.vault, s.store, take_classes=["Store"]),
}


@pytest.mark.parametrize("write", sorted(CODEGEN_WRITES))
def test_a_codegen_write_naming_another_worlds_version_is_refused(setting: Setting, write: str) -> None:
    """The codegen room's research writes take versions of its own worlds only."""
    commands = setting.commands("codegen")
    commands.research_create_lane("side")
    with pytest.raises(ValueError, match=UNKNOWN):
        CODEGEN_WRITES[write](commands, setting)
    assert setting.research.staged_ancestry is None


def test_codegen_writes_with_linked_versions_answer_without_the_others(setting: Setting) -> None:
    """A new lane, a new composition and a synthesis of held versions name nothing of the other world."""
    commands = setting.commands("codegen")
    lane = commands.research_create_lane("side", attach_to="default", attach_at_spell_id=setting.till)
    node = commands.research_group_register([setting.store, setting.till])
    verdict = commands.research_synthesize(setting.store, setting.till, take_classes=["Till"])
    preview = commands.research_preview("class Till:\n    pass\n", against_spell_id=setting.till)
    text = repr((lane, node, verdict, preview))
    assert setting.vault not in text
    assert "vault-secret" not in text
    assert lane["anchor_spell_id"] == setting.till


def test_a_join_answer_and_its_refusal_name_no_other_version(setting: Setting) -> None:
    """A divergent join is refused without the other world's tip; a forced one returns a lane without it."""
    commands = setting.commands("codegen")
    commands.research_create_lane("side", attach_to="default", attach_at_spell_id=setting.store)
    with pytest.raises(RuntimeError) as refused:
        commands.research_join("side", into="default")
    assert setting.vault not in str(refused.value)
    assert setting.stash not in str(refused.value)
    assert refused.value.__cause__ is None
    receiver = commands.research_join("side", into="default", force=True)
    assert setting.vault not in repr(receiver)


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_room_linked_to_both_worlds_reads_both(setting: Setting, kind: str) -> None:
    """Linking the other world is what brings its versions into reach."""
    commands = setting.commands(kind, "open", "other")
    assert "vault-secret" in repr(commands.research_source(setting.vault))
    assert setting.vault in [row["spell_id"] for row in commands.research_walk()]


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_parked_version_of_a_linked_world_is_read(
        setting: Setting,
        modules: Tuple[ModuleType, ModuleType, ModuleType],
        kind: str,
) -> None:
    """A version parked in a linked world's index is held, so it is read and lives there."""
    root = setting.rooms.roots["open"]
    index = root._spellbook.find_spell_by_spell_id(setting.store).spell_index
    parked = root.bind_inactive(
        spell=modules[2].Store, spell_index=index, existence="unique", permissions="create",
    )
    commands = setting.commands(kind)
    assert "store-code-next" in repr(commands.research_source(parked))
    assert commands.research_residency(parked)["runtime"] == "parked"
    assert commands.research_residency(setting.store)["runtime"] == "active"


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_version_no_world_holds_any_more_is_refused(setting: Setting, kind: str) -> None:
    """A version cleaned up everywhere is in nobody's reach."""
    setting.rooms.roots["open"].cleanup_spell(spell_id=setting.till)
    commands = setting.commands(kind)
    with pytest.raises(ValueError, match=UNKNOWN):
        commands.research_history(setting.till)
    assert setting.till not in [row["spell_id"] for row in commands.research_walk()]


def _without_recorded_world(monkeypatch: pytest.MonkeyPatch, verb: str, version: str) -> None:
    """
    Make one research read find no recorded world for one version, as for a bind made while nothing recorded.

    Args:
        monkeypatch: Replaces the verb for the test only.
        verb: The research root's read.
        version: The version that has no recorded world.

    Returns:
        None.
    """
    real = getattr(MutationResearch, verb)

    def read(research: MutationResearch, spell_id: str, *args: Any, **kwargs: Any) -> Any:
        """Raise for the one version, else read as usual."""
        if spell_id == version:
            raise KeyError(spell_id)
        return real(research, spell_id, *args, **kwargs)

    monkeypatch.setattr(MutationResearch, verb, read)


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_lane_whose_newest_is_elsewhere_answers_its_newest_held_one(setting: Setting, kind: str) -> None:
    """The default lane's tip is the other world's last class, so the room is given its own newest."""
    assert setting.commands(kind).research_heads()["default"] == setting.till


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_residency_is_read_from_whichever_linked_world_holds_it(setting: Setting, kind: str) -> None:
    """With both worlds linked, the other world's version lives in the other world."""
    answer = setting.commands(kind, "open", "other").research_residency(setting.vault)
    assert (answer["runtime"], answer["frame_name"]) == ("active", "other")


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_part_of_a_composition_is_found_in_a_held_member(setting: Setting, kind: str) -> None:
    """Part reads and part diffs of a composition go through the members the room's world holds."""
    group = setting.group(setting.store, setting.vault)
    commands = setting.commands(kind)
    hit = commands.research_part(group, "Store")
    assert (hit["found"], hit["member_spell_id"]) == (True, setting.store)
    verdict = commands.research_part_diff(group, setting.till, "Store")
    assert (verdict["left_member"], verdict["left_found"]) == (setting.store, True)
    assert commands.research_part_diff(group, setting.till, "Nowhere")["left_found"] is False


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_the_impact_of_a_composition_counts_held_members(setting: Setting, kind: str) -> None:
    """Impact centred on a composition counts only its held members."""
    group = setting.group(setting.store, setting.vault)
    answer = setting.commands(kind).research_impact(spell_id=group)
    assert list(answer["per_member"]) == [setting.store]
    assert setting.vault not in repr(answer)


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_member_without_a_recorded_world_answers_so(
        setting: Setting,
        monkeypatch: pytest.MonkeyPatch,
        kind: str,
) -> None:
    """A held member with no recorded world is named as unknown, and other reads go on."""
    group = setting.group(setting.store, setting.till)
    commands = setting.commands(kind)
    _without_recorded_world(monkeypatch, "source_view", setting.till)
    assert commands.research_source(group)["members"][setting.till] == {"unknown_custody": True}
    first, second = list(commands.research_group_view(group)["members"])
    _without_recorded_world(monkeypatch, "part_view", first)
    assert commands.research_part(group, "Store")["member_spell_id"] == second
    assert commands.research_part_diff(group, setting.store, "Store")["left_member"] == second
    _without_recorded_world(monkeypatch, "module_graph_view", setting.till)
    assert "reach_open" in commands.research_source_drift()["drift"]["statuses"]


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_a_version_removed_after_a_notch_is_left_out_of_its_history(
        setting: Setting,
        modules: Tuple[ModuleType, ModuleType, ModuleType],
        kind: str,
) -> None:
    """A removed version vanishes from the later version's events, and a composition diff counts it as gone."""
    root = setting.rooms.roots["open"]
    index = root._spellbook.find_spell_by_spell_id(setting.store).spell_index
    setting.research.stage_ancestry([setting.store])
    later = root.bind_inactive(spell=modules[2].Store, spell_index=index, existence="unique", permissions="create")
    left, right = setting.group(setting.store, setting.till), setting.group(later, setting.till)
    commands = setting.commands(kind)
    moved = commands.research_group_diff(left, right)["result"]["version_moved"]
    assert [(move["from_spell_id"], move["to_spell_id"]) for move in moved] == [(setting.store, later)]
    root.notch_spell(spell_index=index, spell_id=later)
    root.cleanup_spell(spell_id=setting.store)
    history = commands.research_history(later)
    assert setting.store not in repr(history)
    result = commands.research_group_diff(left, right)["result"]
    assert (result["added_members"], result["version_moved"]) == ([later], [])


@pytest.mark.parametrize("kind", ROOM_KINDS)
def test_an_anchor_no_linked_world_holds_is_left_blank(setting: Setting, kind: str) -> None:
    """A lane anchored at an identity nobody holds gives no anchor."""
    research_set = setting.research.research_set()
    research_set.create_lane("side")
    research_set.record_world_entry("sha-held-by-nobody", lane="side")
    research_set.attach("default", onto="side", at_spell_id="sha-held-by-nobody")
    steps = setting.commands(kind).research_walk()
    assert [step["anchor_spell_id"] for step in steps] == [None] * len(steps)


def test_a_codegen_attach_at_a_held_version_is_made(setting: Setting) -> None:
    """Attaching at a version of the room's own world works, and a lane answer leaves an unheld anchor blank."""
    commands = setting.commands("codegen")
    commands.research_create_lane("side")
    commands.research_attach("side", onto="default", at_spell_id=setting.store)
    research_set = setting.research.research_set()
    research_set.create_lane("parked")
    research_set.record_world_entry("sha-held-by-nobody", lane="parked")
    research_set.attach("default", onto="parked", at_spell_id="sha-held-by-nobody")
    commands.research_create_lane("extra")
    assert commands.research_join("extra", into="default", force=True)["anchor_spell_id"] is None
