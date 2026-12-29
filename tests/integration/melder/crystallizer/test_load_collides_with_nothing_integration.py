"""
A load never builds over something that is there, and a load that fails leaves nothing behind (GitHub #499 and #517).

Until 0.2.8358 only a saved frame looked whether its place was free. A checkpoint built into a live frame of the same
name and said "complete", replaced a live Nexus or MutationResearch without a word, and used an agent's live module
instead of the saved one. When it failed halfway, it left an empty frame behind, and ended the program's Nexus or
MutationResearch, so that no Spellbook could be built any more.

The saved world is the same everywhere: the frame "ops" with the root "saved", which has Cart and Order bound, its named
lesser "job", and the cluster "team". It is saved as a checkpoint, as the whole frame, and as the root alone.

`Aether().cleanup()` ends everything, and the next Aether has an empty record, as a new process has.
"""
import hashlib
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Dict, Iterator, List

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.aetheric_frame.conduit_cloud import ConduitCloud
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_loader_system.restore_engine import RestoreEngine
from melder.crystallizer.crystallizer import Crystallizer
from melder.crystallizer.synthetic_module import SyntheticModule
from melder.nexus.rift.rift import Rift

CHECKPOINT = "checkpoint"
FRAME = "frame"
CONDUIT = "conduit"


class Cart:
    """Bound in the saved world."""


class Order:
    """Bound in the saved world. A test changes it, so that the saved world doesn't fit any more."""

    def __init__(self) -> None:
        """Take nothing, until a test changes it."""
        self.is_new: bool = True


class Shelf:
    """Bound only in what is alive when the load comes."""


class SavedWorld:
    """
    The saved world, and the ways to load it back.

    It is saved in a run of its own. What a test does afterwards happens in the next run, with nothing alive.
    """

    def __init__(self, home: Path, process_wide_ids: bool = True, in_parallel: bool = True) -> None:
        """
        Build the world, and save it as a checkpoint, as a frame and as a conduit.

        Args:
            home: The Melder home, where both runs keep their files.
            process_wide_ids: Whether a class counts once for the whole process, or once for each frame.
            in_parallel: Whether a load builds on several threads.
        """
        self.home: Path = home
        self.process_wide_ids: bool = process_wide_ids
        self.in_parallel: bool = in_parallel
        self.checkpoint_id: str = ""
        self.start()

    def start(self) -> None:
        """Begin as a new process does: nothing is alive, and the record is empty."""
        Aether().cleanup()
        configuration = AetherConfiguration().with_defaults().with_melder_home(self.home)
        Aether().activate(configuration.with_process_wide_unique_spell_ids(self.process_wide_ids).activate())
        policy = CrystallizerConfiguration().with_defaults()
        policy.set_property("restore_parallel_enabled", self.in_parallel)
        Aether().crystallizer.activate(policy.activate())

    def build(self, *things: type) -> Conduit:
        """Build the world, by default with Cart and Order, and return its root."""
        root = _root("ops", "saved", *(things or (Cart, Order)))
        root.create_lesser_conduit(name="job")
        cloud = Aether().get_frame("ops").conduit_cloud
        cloud.create_cluster("team")
        cloud.add_conduit_to_cluster(root, "team")
        return root

    def save(self, root: Conduit) -> None:
        """Save what is alive in the three ways, and write the checkpoint into the folder."""
        recorder = Aether().crystallizer
        recorder.save_formation(CONDUIT, conduit_id=root.id)
        recorder.save_formation(FRAME, frame_name="ops")
        self.checkpoint_id = recorder.create_checkpoint()
        recorder.flush_checkpoint(self.checkpoint_id)

    def start_again(self) -> None:
        """Begin the next run, with the checkpoint read back."""
        self.start()
        Aether().crystallizer.reload_cached_checkpoint(self.checkpoint_id)

    def load(self, what: str, skip_existing: bool = False) -> Dict[str, object]:
        """Load the checkpoint, the frame or the conduit."""
        recorder: Crystallizer = Aether().crystallizer
        if what == CHECKPOINT:
            return recorder.load_checkpoint(self.checkpoint_id)
        return recorder.restore_formation(what, skip_existing=skip_existing)


@pytest.fixture(autouse=True)
def an_aether_of_its_own() -> Iterator[None]:
    """End what an earlier test left, and what this test leaves, by the public call alone."""
    Aether().cleanup()
    yield
    Aether().cleanup()


@pytest.fixture()
def saved(tmp_path: Path) -> SavedWorld:
    """The saved world, in the next run, with nothing alive yet."""
    world = SavedWorld(tmp_path)
    world.save(world.build())
    world.start_again()
    return world


def _book(frame_name: str) -> Spellbook:
    """Open a Spellbook in a dynamic frame, which may be there already."""
    is_new = Aether().find_frame(frame_name) is None
    configuration = SpellbookConfiguration(frame_name).with_defaults().finalize()
    book = Spellbook(aetheric_frame=frame_name, configuration=configuration)
    if is_new:
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
        )
    return book


def _root(frame_name: str, name: str, *things: type, **given: object) -> Conduit:
    """Bind these things in a Spellbook of their own, and conjure its root."""
    book = _book(frame_name)
    for thing in things:
        book.bind(spell=thing, existence="unique", **given)
    return book.conjure(name=name)


def _activate_nexus(*frame_names: str) -> None:
    """Switch Nexus on, with rooms allowed in these frames."""
    nexus = Aether().nexus
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_allowed_target_frame_names(list(frame_names))
    nexus.activate(configuration)


def _activate_research(*names: str) -> None:
    """Switch MutationResearch on, with research sets of these names."""
    research = Aether().mutation_research
    configuration = research.create_configuration()
    configuration.with_defaults().activate()
    research.activate(configuration)
    for name in names:
        research.create_research_set(name)


def _whole_research() -> Dict[str, object]:
    """Describe every research set with its whole journal."""
    research = Aether().mutation_research
    return {
        name: research.research_set(name).describe_composition(recent_transitions=None)
        for name in research.list_research_set_names()
    }


def _seen() -> Dict[str, object]:
    """Describe what is alive by the objects themselves, so that one which was built anew counts as another."""
    aether = Aether()
    seen: Dict[str, object] = {}
    for name in aether.list_frame_names():
        frame = aether.get_frame(name)
        cloud = frame.conduit_cloud
        seen["frame " + name] = id(frame)
        seen["conduits " + name] = {conduit: id(cloud.get_conduit(conduit)) for conduit in cloud.list_conduit_names()}
        seen["clusters " + name] = {cluster: id(cloud.get_cluster(cluster)) for cluster in cloud.list_cluster_names()}
    research, nexus = aether.mutation_research, aether.nexus
    seen["research"] = (research.activated, id(research.configuration), sorted(research.list_research_set_names()))
    seen["nexus"] = (nexus.activated, id(nexus.configuration) if nexus.configured else None)
    return seen


@contextmanager
def _refused(*texts: str) -> Iterator[pytest.ExceptionInfo[RuntimeError]]:
    """The load in this block is refused with each of these texts, and what is alive stays as it is."""
    before = _seen()
    with pytest.raises(RuntimeError, match="Load refused") as refusal:
        yield refusal
    for text in texts:
        assert text in str(refusal.value)
    assert _seen() == before
    assert Aether()._load_gate.is_held() is False


def _assert_loaded(report: Dict[str, object]) -> Conduit:
    """The load is complete, and its root melds a new Cart. Return the root."""
    assert report["status"] == "complete"
    root = Aether().get_conduit_by_name("saved", "ops")
    assert isinstance(root.meld(Cart), Cart)
    return root


# ----------------------------------------------------------------------------------------------------------------
# What is taken
# ----------------------------------------------------------------------------------------------------------------


def test_checkpoint_is_refused_while_its_own_world_still_runs(saved: SavedWorld) -> None:
    """
    A checkpoint that is loaded beside the world that it was made of gets one line for the frame, and none for each
    thing in it, because they go with the frame. The world runs on.
    """
    root = saved.build()
    cart = root.meld(Cart)

    with _refused("The frame 'ops' already exists", "Aether().find_frame('ops').cleanup()") as refusal:
        saved.load(CHECKPOINT)

    assert "Cart" not in str(refusal.value)
    assert "'saved'" not in str(refusal.value)
    assert root.meld(Cart) is cart


def test_checkpoint_is_refused_when_only_a_spellbook_has_made_its_frame(saved: SavedWorld) -> None:
    """A frame counts from its first Spellbook on, and not only from its first conjure on."""
    book = _book("ops")
    book.bind(spell=Shelf, existence="unique")

    with _refused("The frame 'ops' already exists"):
        saved.load(CHECKPOINT)

    assert isinstance(book.conjure(name="mine").meld(Shelf), Shelf)


def test_ended_root_loads_back_once_its_empty_frame_is_cleaned_up(saved: SavedWorld) -> None:
    """The frame stays when its last root ends. The error names the step, and with it the load goes through."""
    saved.build().permanent_cleanup()

    with _refused("When nothing runs in it any more, end it with Aether().find_frame('ops').cleanup()"):
        saved.load(CHECKPOINT)
    Aether().find_frame("ops").cleanup()

    _assert_loaded(saved.load(CHECKPOINT))


@pytest.mark.parametrize("what", [CHECKPOINT, FRAME, CONDUIT])
def test_load_is_refused_when_one_of_its_classes_is_bound_in_another_frame(saved: SavedWorld, what: str) -> None:
    """A class counts once for the whole process, so one that is bound elsewhere is in the way."""
    mine = _root("other", "mine", Cart)
    cart = mine.meld(Cart)

    with _refused(__name__ + ".Cart is already bound in the conduit 'mine' of the frame 'other'"):
        saved.load(what)

    assert mine.meld(Cart) is cart
    assert Aether().find_frame("ops") is None


@pytest.mark.parametrize("what", [CHECKPOINT, FRAME, CONDUIT])
def test_load_is_refused_when_one_of_its_classes_waits_in_a_spellbook(saved: SavedWorld, what: str) -> None:
    """A Spellbook that has not conjured yet holds its classes already."""
    _book("other").bind(spell=Cart, existence="unique")

    with _refused(__name__ + ".Cart is already bound in a Spellbook of the frame 'other' that has no conduit yet"):
        saved.load(what)


def test_load_is_refused_when_a_class_waits_in_a_spellbook_whose_frame_has_ended(saved: SavedWorld) -> None:
    """A Spellbook that has never conjured outlives its frame, and goes on holding its classes."""
    book = _book("other")
    book.bind(spell=Cart, existence="unique")
    Aether().find_frame("other").cleanup()

    with _refused(__name__ + ".Cart is already bound in a Spellbook of the frame 'other' that has no conduit yet"):
        saved.load(CHECKPOINT)
    book.cleanup()

    _assert_loaded(saved.load(CHECKPOINT))


def test_changed_class_that_is_bound_already_is_in_the_way_too(
        saved: SavedWorld, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The load binds a class as it is now. So when it was changed after the save, the changed one counts."""
    monkeypatch.setattr(Cart, "color", "red", raising=False)
    _root("other", "mine", Cart)

    with _refused(__name__ + ".Cart is already bound in the conduit 'mine'"):
        saved.load(CHECKPOINT)


@pytest.mark.parametrize("name, words", [
    ("saved", "The conduit 'saved' already exists in the frame 'ops'"),
    ("job", "The conduit 'job' already exists in the frame 'ops'"),
])
def test_saved_conduit_is_refused_when_a_name_is_taken(saved: SavedWorld, name: str, words: str) -> None:
    """The names of the root and of its named lesser both have to be free in the live frame."""
    mine = _root("ops", "mine", Shelf)
    taken = mine.create_lesser_conduit(name=name)

    with _refused(words, "permanent_cleanup()", "skip_existing=True"):
        saved.load(CONDUIT)

    assert Aether().get_frame("ops").conduit_cloud.get_conduit(name) is taken


def test_saved_conduit_is_built_without_the_names_that_are_taken(saved: SavedWorld) -> None:
    """With `skip_existing=True` a taken name is no reason to refuse. The report says what lost its name."""
    mine = _root("ops", "mine", Shelf)
    taken = {name: mine.create_lesser_conduit(name=name) for name in ("saved", "job")}

    report = saved.load(CONDUIT, skip_existing=True)

    assert report["status"] == "complete"
    findings = report["admission"]["host"]["findings"]
    assert sorted((row["check"], row["severity"]) for row in findings) == [
        ("conduit_name_taken", "skipped_existing"), ("conduit_name_taken", "skipped_existing"),
    ]
    assert all("is built without a name" in row["detail"] for row in findings)
    cloud = Aether().get_frame("ops").conduit_cloud
    assert {name: cloud.get_conduit(name) for name in taken} == taken


def test_class_that_is_bound_already_is_refused_with_skip_existing_too(saved: SavedWorld) -> None:
    """`skip_existing` is for names. A class can't be bound a second time, whatever its conduit is called."""
    _root("ops", "mine", Cart)

    with _refused(__name__ + ".Cart is already bound in the conduit 'mine' of the frame 'ops'"):
        saved.load(CONDUIT, skip_existing=True)


@pytest.mark.parametrize("given, words", [
    ({}, "Another spell is already bound as 'Cart' in the frame 'ops'"),
    ({"spellframe": "Cart"}, "Another spell is already bound as 'Cart' in the frame 'ops'"),
])
def test_saved_conduit_is_refused_when_another_class_has_its_address(
        saved: SavedWorld, given: Dict[str, object], words: str,
) -> None:
    """Two classes of one name, or one under the name of the other, can't both be found in a frame."""
    thing = type("Cart", (), {"__module__": "elsewhere"}) if not given else Shelf
    _root("ops", "mine", thing, **given)

    with _refused(words, __name__ + ".Cart"):
        saved.load(CONDUIT)


def test_address_with_a_binding_name_is_named_in_full(tmp_path: Path) -> None:
    """The error says under which spellframe and which binding name the place is taken."""
    world = SavedWorld(tmp_path)
    root = _root("ops", "saved", Cart, spellframe="Baskets", binding_name="blue")
    world.save(root)
    world.start_again()
    _root("ops", "mine", Shelf, spellframe="Baskets", binding_name="blue")

    with _refused("Another spell is already bound as 'Baskets' with the binding name 'blue' in the frame 'ops'"):
        world.load(CONDUIT)


# ----------------------------------------------------------------------------------------------------------------
# Modules that an agent has written
# ----------------------------------------------------------------------------------------------------------------


def _agent_module(name: str, source: str) -> SyntheticModule:
    """Load a module from its text, as code does that an agent has written in a room."""
    module = SyntheticModule(
        module_name=name,
        spell_crystal_id="agent",
        source_text=source,
        source_sha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),
        binding_signature="agent",
    )
    module.register_in_import_registry()
    module.publish_to_sys_modules()
    module.execute_source()
    return module


@pytest.fixture()
def agent_modules() -> Iterator[Callable[[str, str], SyntheticModule]]:
    """Load modules from their text, and take all of them out again after the test."""
    made: List[str] = []

    def load(name: str, source: str) -> SyntheticModule:
        """Load one module, and note its name."""
        made.append(name)
        return _agent_module(name, source)

    yield load
    for name in made:
        module = sys.modules.pop(name, None)
        if isinstance(module, SyntheticModule) and not module.cleaned:
            module.cleanup()


def _world_with_an_agents_class(
        home: Path, load_module: Callable[[str, str], SyntheticModule],
) -> SavedWorld:
    """Save a world whose class comes from a module that an agent has written. That module needs another one."""
    helper = load_module("agent_helper", "WORDS = 'saved'\n")
    made = load_module(
        "agent_made", "import agent_helper\n\n\nclass Made:\n    def say(self):\n        return agent_helper.WORDS\n",
    )
    world = SavedWorld(home)
    world.save(world.build(made.__dict__["Made"]))
    world.start_again()
    made.cleanup()
    helper.cleanup()
    return world


@pytest.mark.parametrize("what", [CHECKPOINT, FRAME, CONDUIT])
@pytest.mark.parametrize("name", ["agent_made", "agent_helper"])
def test_load_is_refused_when_an_agents_module_is_loaded_with_other_code(
        tmp_path: Path, agent_modules: Callable[[str, str], SyntheticModule], what: str, name: str,
) -> None:
    """Until now, the load used the live code instead of the saved one, and said "complete"."""
    world = _world_with_an_agents_class(tmp_path, agent_modules)
    live = agent_modules(name, "WORDS = 'live'\n\n\nclass Made:\n    pass\n")

    with _refused("The module '{0}' is already loaded with other code".format(name)):
        world.load(what)
    assert sys.modules[name] is live
    live.cleanup()

    assert world.load(what)["status"] == "complete"
    assert Aether().get_conduit_by_name("saved", "ops").meld(sys.modules["agent_made"].Made).say() == "saved"


def test_agents_module_with_the_same_code_is_no_collision(
        tmp_path: Path, agent_modules: Callable[[str, str], SyntheticModule],
) -> None:
    """The load goes on with the module that is there."""
    world = _world_with_an_agents_class(tmp_path, agent_modules)
    live = agent_modules("agent_helper", "WORDS = 'saved'\n")

    assert world.load(CHECKPOINT)["status"] == "complete"
    assert sys.modules["agent_helper"] is live


# ----------------------------------------------------------------------------------------------------------------
# Nexus and MutationResearch
# ----------------------------------------------------------------------------------------------------------------


@pytest.fixture(params=["on", "off"])
def saved_with_both(request: pytest.FixtureRequest, tmp_path: Path) -> SavedWorld:
    """The saved world with a Nexus and a MutationResearch, both saved while they were on, or after both were off."""
    world = SavedWorld(tmp_path)
    root = world.build()
    _activate_nexus("ops")
    _activate_research("ideas saved")
    if request.param == "off":
        Aether().nexus.deactivate()
        Aether().mutation_research.deactivate()
    world.save(root)
    world.start_again()
    return world


def _room(frame_name: str) -> Rift:
    """Open a room that sees one frame."""
    nexus = Aether().nexus
    rift = nexus.create_rift(
        configuration=nexus.create_rift_configuration().with_space_type("capability"), rift_name="room",
    )
    rift.create_frame_link(frame_name)
    return rift


def test_checkpoint_with_a_nexus_is_refused_while_one_is_active(saved_with_both: SavedWorld) -> None:
    """The live settings used to be replaced without a word. Now they stay, and so does an agent's room."""
    _root("other", "mine", Shelf)
    _activate_nexus("other")
    room = _room("other")

    with _refused("Nexus is active", "Nexus().deactivate()"):
        saved_with_both.load(CHECKPOINT)

    assert "mine" in room.space.command_system.list_conduit_names(frame_name="other")
    room.cleanup()


def test_checkpoint_with_research_is_refused_while_research_is_active(saved_with_both: SavedWorld) -> None:
    """The live research sets used to be lost, and the load said "complete"."""
    _activate_research("ideas live")

    with _refused("MutationResearch is active", "MutationResearch().deactivate()"):
        saved_with_both.load(CHECKPOINT)

    assert "ideas live" in Aether().mutation_research.list_research_set_names()


def test_checkpoint_without_them_loads_beside_an_active_nexus_and_research(saved: SavedWorld) -> None:
    """Only a record that brings one can collide with one."""
    _activate_nexus("ops")
    _activate_research("ideas live")
    settings = Aether().nexus.configuration

    _assert_loaded(saved.load(CHECKPOINT))

    assert Aether().nexus.configuration is settings
    assert "ideas live" in Aether().mutation_research.list_research_set_names()


@pytest.mark.parametrize("what", [FRAME, CONDUIT])
def test_saved_piece_never_brings_nexus_or_research(saved_with_both: SavedWorld, what: str) -> None:
    """So a piece loads while both are active, also from a room."""
    _activate_nexus("ops")
    _activate_research("ideas live")

    _assert_loaded(saved_with_both.load(what))

    assert "ideas live" in Aether().mutation_research.list_research_set_names()


@pytest.mark.parametrize("kind", ["nexus", "mutation_research"])
def test_one_that_had_ended_before_the_save_is_not_brought(kind: str) -> None:
    """The load doesn't build it again, so an active one isn't in its way, and goes on as it is."""
    _activate_nexus("ops")
    _activate_research("ideas live")
    before = _seen()
    engine = RestoreEngine("default", ["checkpoint"], [{
        "journal": [[1, kind, "root"], [2, kind + "_state", "CLEANED"]],
        "payloads": {kind: {"root": {}}, kind + "_state": {"CLEANED": {"state": "CLEANED"}}},
    }])

    report = engine.restore()
    engine.cleanup()

    assert report.describe()["status"] == "complete"
    assert _seen() == before


def test_refusal_names_everything_and_each_step_clears_one(tmp_path: Path) -> None:
    """
    A root ends in a running program that has a Nexus, a MutationResearch and a second root with one of its classes. The
    first error names all four things. Each step that it names takes one of them away, and after the last one the load
    goes through with what was saved.
    """
    world = SavedWorld(tmp_path)
    root = world.build()
    _activate_nexus("ops")
    _activate_research("ideas saved")
    world.save(root)
    root.permanent_cleanup()
    mine = _root("other", "mine", Order)
    words = ["The frame 'ops' already exists", ".Order is already bound", "MutationResearch is active", "Nexus is active"]

    with _refused(*words):
        world.load(CHECKPOINT)
    Aether().find_frame("ops").cleanup()
    with _refused(*words[1:]):
        world.load(CHECKPOINT)
    mine.permanent_cleanup()
    with _refused(*words[2:]):
        world.load(CHECKPOINT)
    Aether().mutation_research.deactivate()
    with _refused(*words[3:]):
        world.load(CHECKPOINT)
    Aether().nexus.deactivate()

    _assert_loaded(world.load(CHECKPOINT))
    assert Aether().nexus.activated is True
    assert "ideas saved" in Aether().mutation_research.list_research_set_names()


# ----------------------------------------------------------------------------------------------------------------
# What is free
# ----------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("what", [CHECKPOINT, FRAME, CONDUIT])
def test_load_goes_beside_another_frame_with_the_same_names(saved: SavedWorld, what: str) -> None:
    """The name of a conduit or a cluster counts in its own frame only."""
    mine = _root("other", "saved", Shelf)
    Aether().get_frame("other").conduit_cloud.create_cluster("team")

    root = _assert_loaded(saved.load(what))

    assert root is not mine
    assert isinstance(mine.meld(Shelf), Shelf)


def test_saved_conduit_loads_into_a_live_frame_beside_what_is_there(saved: SavedWorld) -> None:
    """A frame that exists is only in the way of a load that brings the frame."""
    mine = _root("ops", "mine", Shelf)

    _assert_loaded(saved.load(CONDUIT))

    assert isinstance(mine.meld(Shelf), Shelf)


def test_class_in_another_frame_is_free_where_ids_count_for_each_frame(tmp_path: Path) -> None:
    """With `with_process_wide_unique_spell_ids(False)` only the class in the same frame is in the way."""
    world = SavedWorld(tmp_path, process_wide_ids=False)
    world.save(world.build())
    world.start_again()
    mine = _root("other", "mine", Cart, Order)

    _assert_loaded(world.load(CHECKPOINT))
    assert isinstance(mine.meld(Cart), Cart)

    world.start_again()
    _root("ops", "mine", Cart)
    with _refused(__name__ + ".Cart is already bound in the conduit 'mine' of the frame 'ops'"):
        world.load(CONDUIT)


# ----------------------------------------------------------------------------------------------------------------
# A load that fails halfway
# ----------------------------------------------------------------------------------------------------------------


def _break_order(monkeypatch: pytest.MonkeyPatch) -> None:
    """Change Order as a developer does: it wants a Cart under a name that nobody has bound, so conjure fails."""

    def changed(self: Order, cart: object = SpellMap(Cart, binding_name="nobody bound this")) -> None:
        """Want a Cart that isn't there."""
        self.is_new = False

    monkeypatch.setattr(Order, "__init__", changed)


def _break_bind(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the name Order stand for a number, which nobody can bind."""
    monkeypatch.setattr(sys.modules[__name__], "Order", 5)


def _break_cluster(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the cluster fail, as it does when another thread makes one of that name in the meantime."""

    def taken(self: ConduitCloud, cluster_name: str) -> None:
        """Refuse every cluster."""
        raise ValueError("The cluster {0!r} was made by another thread.".format(cluster_name))

    monkeypatch.setattr(ConduitCloud, "create_cluster", taken)


@pytest.mark.parametrize("in_parallel", [True, False])
@pytest.mark.parametrize("what", [CHECKPOINT, FRAME])
@pytest.mark.parametrize("break_it", [_break_bind, _break_order, _break_cluster])
def test_load_that_fails_leaves_nothing_and_the_next_try_can_succeed(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        break_it: Callable[[pytest.MonkeyPatch], None],
        what: str,
        in_parallel: bool,
) -> None:
    """
    A load fails while it binds, while it conjures, or at its cluster. Its frame used to stay, empty, and could never be
    configured again. Now nothing is left: a new world of the same name can be built in the same process, and the same
    load goes through as soon as its cause is gone.
    """
    world = SavedWorld(tmp_path, in_parallel=in_parallel)
    world.save(world.build())
    world.start_again()

    with monkeypatch.context() as broken:
        break_it(broken)
        with pytest.raises(RuntimeError, match="restore failed at stage"):
            world.load(what)
        assert Aether().list_frame_names() == ()

    own = _root("ops", "own", Cart, Order)
    assert isinstance(own.meld(Order), Order)
    own.permanent_cleanup()
    Aether().find_frame("ops").cleanup()
    _assert_loaded(world.load(what))


def test_saved_conduit_that_fails_in_a_live_frame_leaves_that_frame_alone(
        saved: SavedWorld, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The load didn't make the frame, so it doesn't end it. What it had bound by then is free again."""
    mine = _root("ops", "mine", Shelf)
    shelf = mine.meld(Shelf)
    before = _seen()
    _break_order(monkeypatch)

    with pytest.raises(RuntimeError, match="restore failed at stage"):
        saved.load(CONDUIT)

    assert _seen() == before
    assert mine.meld(Shelf) is shelf
    assert isinstance(_root("ops", "next", Cart).meld(Cart), Cart)


def test_saved_conduit_that_fails_takes_the_frame_back_that_it_made(
        saved: SavedWorld, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A saved conduit makes its frame when nobody has made it yet, and then it has to end it, too."""
    _break_order(monkeypatch)

    with pytest.raises(RuntimeError, match="restore failed at stage"):
        saved.load(CONDUIT)

    assert Aether().list_frame_names() == ()


@pytest.mark.parametrize("in_parallel", [True, False])
def test_failed_load_switches_nexus_and_research_off_and_the_program_goes_on(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, in_parallel: bool,
) -> None:
    """
    A load that failed used to end the Nexus and the MutationResearch of the program, and then no Spellbook could be
    built any more. Now both are only off again, without anything that the load has put in, and the program can build its
    world and switch them on.
    """
    world = SavedWorld(tmp_path, in_parallel=in_parallel)
    root = world.build()
    _activate_nexus("ops")
    _activate_research("ideas saved")
    world.save(root)
    world.start_again()
    empty = Aether().mutation_research.list_research_set_names()

    with monkeypatch.context() as broken:
        _break_order(broken)
        with pytest.raises(RuntimeError, match="restore failed at stage"):
            world.load(CHECKPOINT)

    assert (Aether().nexus.activated, Aether().mutation_research.activated) == (False, False)
    assert Aether().mutation_research.list_research_set_names() == empty
    recorder = Aether().crystallizer
    recorded = recorder.checkpoint_replay_data(recorder.create_checkpoint())["payloads"]
    assert {"frame", "spellbook", "conduit", "cluster", "spell_crystal"}.isdisjoint(recorded)
    assert "ideas saved" not in str(recorded["mutation_research"])
    assert isinstance(_root("other", "mine", Order).meld(Order), Order)
    _activate_nexus("other")
    _activate_research("ideas live")
    assert "ideas saved" not in Aether().mutation_research.list_research_set_names()


def test_only_the_settings_of_an_aether_without_any_outlive_a_failed_load(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A load gives the saved settings to an Aether that has none. They stay when it fails, and the program's own win."""
    world = SavedWorld(tmp_path, process_wide_ids=False)
    world.save(world.build())
    monkeypatch.setenv("MELDER_HOME", str(tmp_path))
    Aether().cleanup()
    Aether().crystallizer.activate(CrystallizerConfiguration().with_defaults().activate())
    Aether().crystallizer.reload_cached_checkpoint(world.checkpoint_id)
    assert Aether().configured is False
    _break_order(monkeypatch)

    with pytest.raises(RuntimeError, match="restore failed at stage"):
        world.load(CHECKPOINT)

    assert Aether().process_wide_unique_spell_ids is False
    Aether().activate(AetherConfiguration().with_defaults().activate())
    assert Aether().process_wide_unique_spell_ids is True


@pytest.mark.parametrize("activate", [_activate_nexus, _activate_research])
def test_one_that_another_thread_switches_on_during_the_load_stays_on(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, activate: Callable[..., None],
) -> None:
    """It was off when the load looked. The load then fails, and doesn't take back what it hasn't done."""
    world = SavedWorld(tmp_path)
    root = world.build()
    _activate_nexus("ops")
    _activate_research("ideas saved")
    world.save(root)
    world.start_again()
    monkeypatch.setattr(RestoreEngine, "_replay_crystallizer_policy", lambda self: activate("other"))

    with pytest.raises(RuntimeError, match="restore failed at stage"):
        world.load(CHECKPOINT)

    if activate is _activate_nexus:
        assert Aether().nexus.activated is True
        assert tuple(Aether().nexus.configuration.get_property("allowed_target_frame_names")) == ("other",)
    else:
        assert Aether().mutation_research.activated is True
        assert "other" in Aether().mutation_research.list_research_set_names()
    assert Aether().list_frame_names() == ()


def test_failed_load_puts_back_the_settings_and_the_research_that_were_switched_off(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    A program switches its own Nexus and MutationResearch off, as the refusal says, and then the load fails. Both are as
    it left them: the same settings, the same research with its whole history, which is longer than what the record
    keeps of it, and the program only has to switch them on again.
    """
    world = SavedWorld(tmp_path)
    root = world.build()
    _activate_nexus("ops")
    _activate_research("ideas saved")
    world.save(root)
    world.start_again()
    _activate_nexus("other")
    _activate_research("ideas live")
    ideas = Aether().mutation_research.research_set("ideas live")
    for number in range(ideas.TWIN_JOURNAL_WINDOW + 1):
        ideas.create_lane("lane {0}".format(number))
    Aether().nexus.deactivate()
    Aether().mutation_research.deactivate()
    before, research_before = _seen(), _whole_research()
    _break_order(monkeypatch)

    with pytest.raises(RuntimeError, match="restore failed at stage"):
        world.load(CHECKPOINT)

    assert _seen() == before
    assert _whole_research() == research_before
    Aether().nexus.activate()
    Aether().mutation_research.activate()
    assert tuple(Aether().nexus.configuration.get_property("allowed_target_frame_names")) == ("other",)
    assert "ideas live" in Aether().mutation_research.list_research_set_names()
