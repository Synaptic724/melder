"""Unit contracts for key-set plan lowering and the override runtime (override design S3a)."""

import functools
import re
import sys
import threading
from collections import Counter
from types import FunctionType, SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Tuple

import pytest

from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.override_key_resolver import (
    OverrideKeyResolver,
)
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.site_plan_lowering import (
    SitePlanLowering,
    SitePlanRuntimeHelpers,
    SitePlanStep,
)
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.site_plan_override_runtime import (
    SitePlanOverrideRuntime,
)
from melder.aether.spellbook.spell_compiler.dag.socket_kind import SocketKind
from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import (
    SpellLocalTopology,
    SpellSocketDescriptor,
)
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError

Key = Tuple[str, Optional[int]]


class FakeStore:
    """A creations store with the attributes emitted plans read and write."""

    def __init__(self) -> None:
        """Start empty."""
        self._creations: Dict[str, Any] = {}
        self._slot_guards: Dict[str, threading.RLock] = {}
        self.disposal_adds: List[Tuple[str, Any]] = []

    def slot_guard(self, spell_id: str) -> threading.RLock:
        """Return one RLock per slot."""
        return self._slot_guards.setdefault(spell_id, threading.RLock())

    def add_creation(self, key: str, item: Any, *, has_disposal_methods: bool = False,
                     disposal_methods: Optional[List[str]] = None) -> None:
        """Publish one singleton and record the disposal registration."""
        self._creations[key] = item
        self.disposal_adds.append((key, item))

    def add_many_creations(self, key: str, item: Any, *, has_disposal_methods: bool = False,
                           disposal_methods: Optional[List[str]] = None) -> None:
        """Record one disposal-bearing many instance."""
        self.disposal_adds.append((key, item))

    def register_many(self, key: str, item: Any, disposal_methods: List[str]) -> None:
        """Record one disposal-bearing many instance registered through the hot verb (2026-10-01)."""
        self.disposal_adds.append((key, item))

    def register_slot(self, key: str, item: Any) -> None:
        """Publish one singleton without disposal methods, as the plans' former inline store did."""
        self._creations[key] = item


def _factory(name: str, built: Counter) -> Callable[..., Any]:
    """Return a constructor that counts builds and keeps its arguments."""

    def construct(*args: Any, **kwargs: Any) -> SimpleNamespace:
        built[name] += 1
        return SimpleNamespace(name=name, args=args, kwargs=kwargs)

    return construct


def _spell(spell_id: str, built: Counter, existence: Existence = Existence.many,
           disposal: Tuple[str, ...] = ()) -> SimpleNamespace:
    """Build a fake spell with the attributes the lowering and the generic helpers read."""
    return SimpleNamespace(
        spell=_factory(spell_id, built),
        spell_id=spell_id,
        store_key=spell_id,  # its own shelf (STORY-2026-10-25-creations_store_slots_by_binding)
        spell_index=SimpleNamespace(selected_spell_id=spell_id),
        spell_name=spell_id,
        is_class_spell=True,
        is_method_spell=False,
        is_lambda_spell=False,
        is_existing_creation=False,
        # Its Book holds nothing back for a lender's block (#569), which a missing-input error looks at.
        _spellbook=SimpleNamespace(_held_back_contracted_spells={}),
        has_disposal_methods=bool(disposal),
        disposal_method_names=list(disposal),
        existence=existence,
        _lock=threading.RLock(),
        _owner_creations=FakeStore(),
        # Mirror the live Spell: False until an owning conduit stamps a dynamic environment.
        _dynamic_environment=False,
    )


def _step(key: Key, spell: SimpleNamespace, *deps: Tuple[str, Tuple[Key, ...]],
          collections: Tuple[str, ...] = (), lock_hint: bool = False) -> SitePlanStep:
    """Build one step view."""
    return SitePlanStep(
        instance_key=key,
        spell=spell,
        existence=spell.existence,
        dependency_resolution_order=tuple(deps),
        collection_param_names=frozenset(collections),
        uses_positional_override=False,
        contract_positional_override=None,
        has_contract_payload=False,
        contract_payload=None,
        use_spell_lock_hint=lock_hint,
    )


def _socket(spell_id: str, name: str, position: int, kind: str = "POSITIONAL_OR_KEYWORD",
            collection: bool = False, optional: bool = False) -> SpellSocketDescriptor:
    """Build one Phase-3 socket descriptor."""
    return SpellSocketDescriptor(
        spell_id=spell_id, param_name=name, position=position, socket_kind=SocketKind.NORMAL,
        is_collection=collection, is_optional=optional, target_spell_ids=(), parameter_kind=kind,
    )


class World:
    """Root(a: A(x: X), b: B, limit=3), all many unless a test swaps steps."""

    def __init__(self) -> None:
        """Build spells, steps and topologies."""
        self.built: Counter = Counter()
        self.spells = {name: _spell(name, self.built) for name in ("x", "a", "b", "root")}
        self.steps = (
            _step(("x", 3), self.spells["x"]),
            _step(("a", 1), self.spells["a"], ("x", (("x", 3),))),
            _step(("b", 2), self.spells["b"]),
            _step(("root", None), self.spells["root"], ("a", (("a", 1),)), ("b", (("b", 2),))),
        )
        self.topologies = {
            "root": SpellLocalTopology("root", (
                _socket("root", "a", 0), _socket("root", "b", 1), _socket("root", "limit", 2, optional=True),
            )),
            "a": SpellLocalTopology("a", (_socket("a", "x", 0),)),
            "b": SpellLocalTopology("b", ()),
            "x": SpellLocalTopology("x", ()),
        }

    def graph(self) -> Any:
        """Build the site graph from the steps."""
        return SitePlanLowering.build_site_graph(
            root_spell_id="root", root_instance_key=("root", None), steps=self.steps,
            topology_for=self.topologies.get,
        )

    def plan(self, keys: Tuple[str, ...], arity: int = 0) -> Tuple[Callable[..., Any], str]:
        """Resolve, emit and compile one plan; return it with its source."""
        graph = self.graph()
        resolution = OverrideKeyResolver.resolve(graph, keys, arity)
        source, namespace, _ = SitePlanLowering.emit(
            steps=self.steps, site_graph=graph, resolution=resolution, root_instance_key=("root", None),
            root_spell_id="root", root_spell_name="root", arity=arity,
        )
        exec(compile(source, "<test>", "exec"), namespace)
        graph.cleanup()
        return namespace[SitePlanLowering.PLAN_FUNCTION_NAME], source

    def runtime(self) -> SitePlanOverrideRuntime:
        """Build one site-plan runtime over the steps (it compiles its normal plan)."""
        root = self.spells["root"]
        root._spellbook = SimpleNamespace(
            _spell_system_states=SimpleNamespace(get_local_topology_by_id=self.topologies.get),
            _held_back_contracted_spells={},
        )
        return SitePlanOverrideRuntime(
            steps=self.steps, root_spell=root, root_instance_key=("root", None),
        )


def test_site_graph_from_steps_is_parents_first_with_every_parameter() -> None:
    """Steps plus topologies give the S1 section: root first, dependencies later, plain params kept."""
    world = World()
    graph = world.graph()
    assert graph.sites[0].instance_key == ("root", None)
    assert [param.name for param in graph.sites[0].params] == ["a", "b", "limit"]
    order = [site.instance_key for site in graph.sites]
    assert order.index(("a", 1)) < order.index(("x", 3))
    graph.cleanup()


def test_demand_skips_everything_only_the_supplied_parameter_needed() -> None:
    """A winning key on `a` removes A and X from the demanded set (P1)."""
    world = World()
    graph = world.graph()
    resolution = OverrideKeyResolver.resolve(graph, ("a",))
    assert SitePlanLowering.demanded_instance_keys(graph, resolution) == {("root", None), ("b", 2)}
    graph.cleanup()


def test_plan_reads_supplied_value_by_key_and_builds_only_the_rest() -> None:
    """The supplied object is passed positionally; A and X are never constructed (B1)."""
    world = World()
    plan, source = world.plan(("a",))
    supplied = object()
    result = plan(None, {"a": supplied})
    assert "ov['a']" in source
    assert result.args[0] is supplied and result.args[1].name == "b"
    assert world.built == Counter({"b": 1, "root": 1})


def test_plain_parameter_override_keeps_every_dependency() -> None:
    """A plain parameter after two dependencies is passed in order; nothing is cut."""
    world = World()
    plan, _ = world.plan(("limit",))
    result = plan(None, {"limit": 9})
    assert result.args[2] == 9
    assert world.built == Counter({"x": 1, "a": 1, "b": 1, "root": 1})


def test_positional_payload_supplies_leading_parameters_and_cuts_them() -> None:
    """`__args__` of length 1 fills `a`; B is still built (B5)."""
    world = World()
    plan, _ = world.plan(("__args__",), arity=1)
    first = object()
    result = plan(None, {"__args__": [first]})
    assert result.args[0] is first and result.args[1].name == "b"
    assert world.built == Counter({"b": 1, "root": 1})


def test_extra_positional_values_pass_through_star_args() -> None:
    """A payload longer than the positional parameters is passed as `*args`."""
    world = World()
    plan, source = world.plan(("__args__",), arity=4)
    result = plan(None, {"__args__": (1, 2, 3, 4)})
    assert "*args" in source
    assert result.args == (1, 2, 3, 4)
    assert world.built == Counter({"root": 1})


def test_collection_parameter_receives_a_list_for_every_member_count() -> None:
    """Two members give a two-item list; a required collection with no members gets []."""
    built: Counter = Counter()
    spells = {name: _spell(name, built) for name in ("m1", "m2", "holder", "empty")}
    steps = (
        _step(("m1", 1), spells["m1"]),
        _step(("m2", 2), spells["m2"]),
        _step(("empty", 4), spells["empty"], ("items", ()), collections=("items",)),
        _step(("holder", None), spells["holder"], ("members", (("m1", 1), ("m2", 2))),
              ("empty", (("empty", 4),)), collections=("members",)),
    )
    topologies = {
        "holder": SpellLocalTopology("holder", (
            _socket("holder", "members", 0, collection=True), _socket("holder", "empty", 1),
        )),
        "empty": SpellLocalTopology("empty", (_socket("empty", "items", 0, collection=True),)),
    }
    graph = SitePlanLowering.build_site_graph(
        root_spell_id="holder", root_instance_key=("holder", None), steps=steps, topology_for=topologies.get,
    )
    resolution = OverrideKeyResolver.resolve(graph, ())
    source, namespace, _ = SitePlanLowering.emit(
        steps=steps, site_graph=graph, resolution=resolution, root_instance_key=("holder", None),
        root_spell_id="holder", root_spell_name="holder", arity=0,
    )
    exec(compile(source, "<test>", "exec"), namespace)
    result = namespace[SitePlanLowering.PLAN_FUNCTION_NAME](None, {})
    assert [member.name for member in result.args[0]] == ["m1", "m2"]
    assert result.args[1].args == ([],)
    assert built == Counter({"m1": 1, "m2": 1, "empty": 1, "holder": 1})
    graph.cleanup()


def _shared_world(lock_hint: bool = False, existence: Existence = Existence.unique_per_conduit) -> Tuple[Any, ...]:
    """Root(s: S(x: X)) with S shared; returns (built, steps, topologies)."""
    built: Counter = Counter()
    spells = {"x": _spell("x", built), "s": _spell("s", built, existence), "root": _spell("root", built)}
    steps = (
        _step(("x", 2), spells["x"]),
        _step(("s", None), spells["s"], ("x", (("x", 2),)), lock_hint=lock_hint),
        _step(("root", 0), spells["root"], ("s", (("s", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "s", 0),)),
        "s": SpellLocalTopology("s", (_socket("s", "x", 0),)),
    }
    return built, spells, steps, topologies


def _shared_plan(steps: Tuple[SitePlanStep, ...], topologies: Dict[str, Any], keys: Tuple[str, ...]) -> Any:
    """Compile one plan over the shared world."""
    graph = SitePlanLowering.build_site_graph(
        root_spell_id="root", root_instance_key=("root", 0), steps=steps, topology_for=topologies.get,
    )
    resolution = OverrideKeyResolver.resolve(graph, keys)
    source, namespace, _ = SitePlanLowering.emit(
        steps=steps, site_graph=graph, resolution=resolution, root_instance_key=("root", 0),
        root_spell_id="root", root_spell_name="root", arity=0,
    )
    exec(compile(source, "<test>", "exec"), namespace)
    graph.cleanup()
    return namespace[SitePlanLowering.PLAN_FUNCTION_NAME]


def test_shared_step_publishes_on_miss_and_reuses_on_hit() -> None:
    """A stored shared instance is reused; a key on its own parameter then raises today's P2 error."""
    built, spells, steps, topologies = _shared_world()
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    first = _shared_plan(steps, topologies, ("s>x",))(meld, {"s>x": "given"})
    assert first.args[0].args[0] == "given"
    assert meld._conduit_creations._creations["s"] is first.args[0]
    with pytest.raises(MeldExecutionError, match="spell instance that already exists"):
        _shared_plan(steps, topologies, ("s>x",))(meld, {"s>x": "again"})
    assert built == Counter({"s": 1, "root": 1})


def test_supplied_shared_dependency_never_touches_its_store() -> None:
    """Supplying `s` builds only the root; S and X are neither built nor published."""
    built, spells, steps, topologies = _shared_world()
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    result = _shared_plan(steps, topologies, ("s",))(meld, {"s": "given"})
    assert result.args == ("given",)
    assert meld._conduit_creations._creations == {}
    assert built == Counter({"root": 1})


def test_unique_with_lock_hint_uses_the_owner_store_and_spell_lock() -> None:
    """A `unique` step publishes into its owner store under `Spell._lock`."""
    built, spells, steps, topologies = _shared_world(lock_hint=True, existence=Existence.unique)
    plan = _shared_plan(steps, topologies, ("s>x",))
    result = plan(SimpleNamespace(), {"s>x": 1})
    assert spells["s"]._owner_creations._creations["s"] is result.args[0]


def test_disposal_bearing_many_step_registers_in_the_innermost_scope() -> None:
    """A many step with disposal methods is appended to the spellspace store, else the conduit store."""
    built: Counter = Counter()
    spells = {"d": _spell("d", built, disposal=("close",)), "root": _spell("root", built)}
    steps = (
        _step(("d", 1), spells["d"]),
        _step(("root", None), spells["root"], ("d", (("d", 1),))),
    )
    topologies = {"root": SpellLocalTopology("root", (_socket("root", "d", 0), _socket("root", "limit", 1)))}
    graph = SitePlanLowering.build_site_graph(
        root_spell_id="root", root_instance_key=("root", None), steps=steps, topology_for=topologies.get,
    )
    source, namespace, _ = SitePlanLowering.emit(
        steps=steps, site_graph=graph, resolution=OverrideKeyResolver.resolve(graph, ("limit",)),
        root_instance_key=("root", None), root_spell_id="root", root_spell_name="root", arity=0,
    )
    exec(compile(source, "<test>", "exec"), namespace)
    plan = namespace[SitePlanLowering.PLAN_FUNCTION_NAME]
    conduit_store, space_store = FakeStore(), FakeStore()
    first = plan(SimpleNamespace(_spellspace_creations=None, _conduit_creations=conduit_store), {"limit": 1})
    second = plan(SimpleNamespace(_spellspace_creations=space_store, _conduit_creations=conduit_store), {"limit": 2})
    assert conduit_store.disposal_adds == [("d", first.args[0])]
    assert space_store.disposal_adds == [("d", second.args[0])]
    graph.cleanup()


def _compile_plan(steps: Tuple[SitePlanStep, ...], topologies: Dict[str, Any], root_key: Key,
                  keys: Tuple[str, ...] = ()) -> Callable[..., Any]:
    """Build the site graph, resolve `keys`, emit and compile one plan over `steps`."""
    graph = SitePlanLowering.build_site_graph(
        root_spell_id=root_key[0], root_instance_key=root_key, steps=steps, topology_for=topologies.get,
    )
    resolution = OverrideKeyResolver.resolve(graph, keys)
    source, namespace, _ = SitePlanLowering.emit(
        steps=steps, site_graph=graph, resolution=resolution, root_instance_key=root_key,
        root_spell_id=root_key[0], root_spell_name=root_key[0], arity=0,
    )
    exec(compile(source, "<test>", "exec"), namespace)
    graph.cleanup()
    return namespace[SitePlanLowering.PLAN_FUNCTION_NAME]


def test_warm_plan_skips_the_children_of_a_stored_shared_site() -> None:
    """With S stored, a warm meld builds neither S nor X, the many only S needs (B2)."""
    built: Counter = Counter()
    spells = {
        "x": _spell("x", built), "s": _spell("s", built, Existence.unique_per_conduit), "root": _spell("root", built),
    }
    steps = (
        _step(("x", 2), spells["x"]),
        _step(("s", None), spells["s"], ("x", (("x", 2),))),
        _step(("root", 0), spells["root"], ("s", (("s", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "s", 0), _socket("root", "limit", 1, optional=True))),
        "s": SpellLocalTopology("s", (_socket("s", "x", 0),)),
    }
    plan = _compile_plan(steps, topologies, ("root", 0), ("limit",))
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    first = plan(meld, {"limit": 1})
    second = plan(meld, {"limit": 2})
    assert second.args == (first.args[0], 2)
    assert built == Counter({"x": 1, "s": 1, "root": 2})


def _nested_world() -> Tuple[Counter, Tuple[SitePlanStep, ...], Dict[str, Any]]:
    """Root(t: T(p: P(s: S), q: Q(s: S))) with T and S shared, P and Q many."""
    built: Counter = Counter()
    shared = Existence.unique_per_conduit
    spells = {
        "s": _spell("s", built, shared), "p": _spell("p", built), "q": _spell("q", built),
        "t": _spell("t", built, shared), "root": _spell("root", built),
    }
    steps = (
        _step(("s", None), spells["s"]),
        _step(("p", 1), spells["p"], ("s", (("s", None),))),
        _step(("q", 2), spells["q"], ("s", (("s", None),))),
        _step(("t", None), spells["t"], ("p", (("p", 1),)), ("q", (("q", 2),))),
        _step(("root", 0), spells["root"], ("t", (("t", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "t", 0),)),
        "t": SpellLocalTopology("t", (_socket("t", "p", 0), _socket("t", "q", 1))),
        "p": SpellLocalTopology("p", (_socket("p", "s", 0),)),
        "q": SpellLocalTopology("q", (_socket("q", "s", 0),)),
    }
    return built, steps, topologies


def test_shared_site_needed_only_inside_one_miss_is_read_there() -> None:
    """S, needed only by T's children, is read inside T's miss: stored T skips it; a stored S is reused (L1)."""
    built, steps, topologies = _nested_world()
    plan = _compile_plan(steps, topologies, ("root", 0))
    store = FakeStore()
    meld = SimpleNamespace(_conduit_creations=store)
    first = plan(meld, {})
    p, q = first.args[0].args
    shared = store._creations["s"]
    assert p.args[0] is shared and q.args[0] is shared
    del store._creations["s"]
    plan(meld, {})
    assert built == Counter({"s": 1, "p": 1, "q": 1, "t": 1, "root": 2})
    store._creations["s"] = shared
    del store._creations["t"]
    third = plan(meld, {})
    assert third.args[0] is not first.args[0]
    assert all(child.args[0] is shared for child in third.args[0].args)
    assert built == Counter({"s": 1, "p": 2, "q": 2, "t": 2, "root": 3})


def test_sibling_misses_receive_one_shared_value_read_before_them() -> None:
    """S used by two shared siblings is read once at their common (top) context and passed into both misses."""
    built: Counter = Counter()
    shared = Existence.unique_per_conduit
    spells = {
        "s": _spell("s", built, shared), "p": _spell("p", built, shared), "q": _spell("q", built, shared),
        "root": _spell("root", built),
    }
    steps = (
        _step(("s", None), spells["s"]),
        _step(("p", None), spells["p"], ("s", (("s", None),))),
        _step(("q", None), spells["q"], ("s", (("s", None),))),
        _step(("root", 0), spells["root"], ("p", (("p", None),)), ("q", (("q", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "p", 0), _socket("root", "q", 1))),
        "p": SpellLocalTopology("p", (_socket("p", "s", 0),)),
        "q": SpellLocalTopology("q", (_socket("q", "s", 0),)),
    }
    plan = _compile_plan(steps, topologies, ("root", 0))
    store = FakeStore()
    meld = SimpleNamespace(_conduit_creations=store)
    first = plan(meld, {})
    p, q = first.args
    assert p.args[0] is q.args[0]
    del store._creations["p"]
    second = plan(meld, {})
    assert second.args[0] is not p and second.args[0].args[0] is p.args[0] and second.args[1] is q
    assert built == Counter({"s": 1, "p": 2, "q": 1, "root": 2})


def test_supplied_rule_under_a_stored_parent_is_never_skipped() -> None:
    """A rule on S under T stays at top level: P2 when S is stored, built and published when it is not."""
    built: Counter = Counter()
    shared = Existence.unique_per_conduit
    spells = {
        "x": _spell("x", built), "s": _spell("s", built, shared), "t": _spell("t", built, shared),
        "root": _spell("root", built),
    }
    steps = (
        _step(("x", 3), spells["x"]),
        _step(("s", None), spells["s"], ("x", (("x", 3),))),
        _step(("t", None), spells["t"], ("s", (("s", None),))),
        _step(("root", 0), spells["root"], ("t", (("t", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "t", 0),)),
        "t": SpellLocalTopology("t", (_socket("t", "s", 0),)),
        "s": SpellLocalTopology("s", (_socket("s", "x", 0),)),
    }
    plan = _compile_plan(steps, topologies, ("root", 0), ("t>s>x",))
    store = FakeStore()
    meld = SimpleNamespace(_conduit_creations=store)
    first = plan(meld, {"t>s>x": "given"})
    assert first.args[0].args[0].args == ("given",)
    with pytest.raises(MeldExecutionError, match="spell instance that already exists"):
        plan(meld, {"t>s>x": "again"})
    del store._creations["s"]
    second = plan(meld, {"t>s>x": "again"})
    assert second.args[0] is first.args[0]
    assert store._creations["s"].args == ("again",)
    assert built == Counter({"s": 2, "t": 1, "root": 2})


class _RecordingLock:
    """A context-manager build lock that records enter and exit in a shared event list."""

    def __init__(self, name: str, events: List[Tuple[str, str]]) -> None:
        """Keep the slot name and the event list."""
        self._name = name
        self._events = events

    def __enter__(self) -> _RecordingLock:
        """Record the acquire."""
        self._events.append(("acquire", self._name))
        return self

    def __exit__(self, *exc: Any) -> None:
        """Record the release; exceptions propagate."""
        self._events.append(("release", self._name))


class _RecordingStore(FakeStore):
    """A store whose slot guards record their use."""

    def __init__(self, events: List[Tuple[str, str]]) -> None:
        """Start empty with a shared event list."""
        super().__init__()
        self._events = events

    def slot_guard(self, spell_id: str) -> Any:
        """Return one recording lock per slot."""
        return self._slot_guards.setdefault(spell_id, _RecordingLock(spell_id, self._events))


def _logging_spell(name: str, events: List[Tuple[str, str]], existence: Existence) -> SimpleNamespace:
    """Build a fake spell whose constructor records its build in `events`."""
    spell = _spell(name, Counter(), existence)

    def construct(*args: Any, **kwargs: Any) -> SimpleNamespace:
        events.append(("build", name))
        return SimpleNamespace(name=name, args=args, kwargs=kwargs)

    spell.spell = construct
    return spell


def test_miss_takes_its_guard_only_after_its_children_and_warm_hits_take_no_lock() -> None:
    """S, built inside T's miss, is built and released before T's guard is taken; a warm meld takes no lock."""
    events: List[Tuple[str, str]] = []
    shared = Existence.unique_per_conduit
    spells = {
        "s": _logging_spell("s", events, shared), "t": _logging_spell("t", events, shared),
        "root": _logging_spell("root", events, Existence.many),
    }
    steps = (
        _step(("s", None), spells["s"]),
        _step(("t", None), spells["t"], ("s", (("s", None),))),
        _step(("root", 0), spells["root"], ("t", (("t", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "t", 0),)),
        "t": SpellLocalTopology("t", (_socket("t", "s", 0),)),
    }
    plan = _compile_plan(steps, topologies, ("root", 0))
    meld = SimpleNamespace(_conduit_creations=_RecordingStore(events))
    plan(meld, {})
    assert events == [
        ("acquire", "s"), ("build", "s"), ("release", "s"),
        ("acquire", "t"), ("build", "t"), ("release", "t"), ("build", "root"),
    ]
    events.clear()
    plan(meld, {})
    assert events == [("build", "root")]


def test_generic_step_inside_a_miss_reads_inner_and_outer_values() -> None:
    """A contract-payload step built inside S's miss gets its inner many and the outer shared Z by key."""
    built: Counter = Counter()
    shared = Existence.unique_per_conduit
    spells = {
        "y": _spell("y", built), "z": _spell("z", built, shared), "x": _spell("x", built),
        "s": _spell("s", built, shared), "root": _spell("root", built),
    }
    generic = SitePlanStep(
        instance_key=("x", 3), spell=spells["x"], existence=Existence.many,
        dependency_resolution_order=(("y", (("y", 4),)), ("z", (("z", None),))),
        collection_param_names=frozenset(), uses_positional_override=False, contract_positional_override=None,
        has_contract_payload=True, contract_payload={"c": "contract"}, use_spell_lock_hint=False,
    )
    steps = (
        _step(("y", 4), spells["y"]),
        _step(("z", None), spells["z"]),
        generic,
        _step(("s", None), spells["s"], ("x", (("x", 3),))),
        _step(("root", 0), spells["root"], ("s", (("s", None),)), ("z", (("z", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "s", 0), _socket("root", "z", 1))),
        "s": SpellLocalTopology("s", (_socket("s", "x", 0),)),
        "x": SpellLocalTopology("x", (_socket("x", "y", 0), _socket("x", "z", 1))),
    }
    plan = _compile_plan(steps, topologies, ("root", 0))
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    first = plan(meld, {})
    x = first.args[0].args[0]
    assert x.kwargs["y"].name == "y" and x.kwargs["c"] == "contract"
    assert x.kwargs["z"] is first.args[1]
    second = plan(meld, {})
    assert second.args == first.args
    assert built == Counter({"y": 1, "z": 1, "x": 1, "s": 1, "root": 2})


def test_disposal_bearing_many_inside_a_miss_registers_in_the_melds_innermost_scope() -> None:
    """
    A disposal-bearing many built inside S's miss is recorded in the meld's innermost scope - the spellspace store
    under a SpellSpace meld, else the conduit store - exactly as a many root is, and nothing ties it to S.

    S is `unique_per_conduit`, published to the conduit store. The owner's decision (2026-10-24): a `many` belongs
    to the scope that built it. From 0.2.8235 to 0.2.8265 the child went to S's store instead and, from 0.2.8238,
    S's miss adopted it into S's disposal record.
    """
    built: Counter = Counter()
    spells = {
        "d": _spell("d", built, disposal=("close",)), "s": _spell("s", built, Existence.unique_per_conduit),
        "root": _spell("root", built),
    }
    steps = (
        _step(("d", 2), spells["d"]),
        _step(("s", None), spells["s"], ("d", (("d", 2),))),
        _step(("root", 0), spells["root"], ("s", (("s", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "s", 0),)),
        "s": SpellLocalTopology("s", (_socket("s", "d", 0),)),
    }
    plan = _compile_plan(steps, topologies, ("root", 0))
    first_store, second_store, space_store = FakeStore(), FakeStore(), FakeStore()
    first_meld = SimpleNamespace(_spellspace_creations=None, _conduit_creations=first_store)
    first = plan(first_meld, {})
    plan(first_meld, {})
    second = plan(SimpleNamespace(_spellspace_creations=space_store, _conduit_creations=second_store), {})
    assert first_store.disposal_adds == [("d", first.args[0].args[0])], "without a spellspace the conduit is innermost"
    assert space_store.disposal_adds == [("d", second.args[0].args[0])], "the spellspace is the innermost scope"
    assert second_store.disposal_adds == [], "S's own store records nothing for S's child"
    assert second_store._creations["s"] is second.args[0], "S itself is published to the conduit store"
    assert built == Counter({"d": 2, "s": 2, "root": 3})

def test_conflict_guard_accepts_identity_and_equal_scalars_only() -> None:
    """E1: same object or equal plain scalars pass; anything else raises the wrapped error."""
    marker = object()
    SitePlanRuntimeHelpers.conflict_guard(marker, marker, "s.x", "root", "Root")
    SitePlanRuntimeHelpers.conflict_guard(3, 3, "s.x", "root", "Root")
    with pytest.raises(MeldExecutionError, match="Failed to apply overrides") as caught:
        SitePlanRuntimeHelpers.conflict_guard([1], [1], "s.x", "root", "Root")
    assert "Conflicting overrides for socket s.x" in str(caught.value.__cause__)
    with pytest.raises(MeldExecutionError):
        SitePlanRuntimeHelpers.conflict_guard(1, True, "s.x", "root", "Root")


def test_existing_override_messages_distinguish_root_and_instance() -> None:
    """P2 keeps today's two messages."""
    spell = _spell("s", Counter())
    with pytest.raises(MeldExecutionError, match="root spell that already exists"):
        SitePlanRuntimeHelpers.raise_existing_override(spell, "s")
    with pytest.raises(MeldExecutionError, match="spell instance that already exists"):
        SitePlanRuntimeHelpers.raise_existing_override(spell, "root")


def test_masked_step_drops_overridden_dependencies_and_contract_values() -> None:
    """Masking removes supplied parameters from the dependency order and the contract payload."""
    step = SitePlanStep(
        instance_key=("r", None), spell=_spell("r", Counter()), existence=Existence.many,
        dependency_resolution_order=(("a", (("a", 1),)), ("b", (("b", 2),))),
        collection_param_names=frozenset(), uses_positional_override=True,
        contract_positional_override=(1,), has_contract_payload=True,
        contract_payload={"a": 1, "c": 2}, use_spell_lock_hint=False,
    )
    masked = step.masked(frozenset({"a"}), drop_contract_positional=True)
    assert [name for name, _ in masked.dependency_resolution_order] == ["b"]
    assert masked.contract_payload == {"c": 2}
    assert masked.contract_positional_override is None and masked.uses_positional_override is False
    masked.cleanup()
    masked.cleanup()
    assert masked.is_cleaned


def test_generic_construct_applies_supplied_values_last() -> None:
    """Supplied values win over dependency and contract operands; bad `__args__` raises today's error."""
    built: Counter = Counter()
    step = SitePlanStep(
        instance_key=("r", None), spell=_spell("r", built), existence=Existence.many,
        dependency_resolution_order=(("a", (("a", 1),)),), collection_param_names=frozenset(),
        uses_positional_override=False, contract_positional_override=None, has_contract_payload=True,
        contract_payload={"c": "contract"}, use_spell_lock_hint=False,
    )
    result = SitePlanRuntimeHelpers.construct_with_supplied_values(
        plan_step=step, instance_results={("a", 1): "dep"}, supplied_values={"c": "given", "__args__": [7]},
    )
    assert result.args == (7,) and result.kwargs == {"a": "dep", "c": "given"}
    with pytest.raises(MeldExecutionError, match="__args__ override must be a list or tuple"):
        SitePlanRuntimeHelpers.construct_with_supplied_values(
            plan_step=step, instance_results={("a", 1): "dep"}, supplied_values={"__args__": 7},
        )


def _count_emits(monkeypatch: pytest.MonkeyPatch) -> Counter:
    """Count plan emissions through the lowering entry."""
    calls: Counter = Counter()
    original = SitePlanLowering.emit.__func__

    def counting(cls: Any, **kwargs: Any) -> Any:
        calls["emit"] += 1
        return original(cls, **kwargs)

    monkeypatch.setattr(SitePlanLowering, "emit", classmethod(counting))
    return calls


def test_runtime_compiles_one_plan_per_key_set(monkeypatch: pytest.MonkeyPatch) -> None:
    """The normal plan compiles at construction; same keys reuse one plan; a new key set compiles once."""
    calls = _count_emits(monkeypatch)
    world = World()
    runtime = world.runtime()
    assert calls["emit"] == 1
    for value in range(3):
        assert runtime.execute_with_overrides(None, {"limit": value}).args[2] == value
    runtime.execute_with_overrides(None, {"a": object()})
    assert calls["emit"] == 3
    runtime.cleanup()


def test_runtime_wraps_bad_keys_and_does_not_store_them(monkeypatch: pytest.MonkeyPatch) -> None:
    """A bad key raises today's wrapped error on every call and never reaches emission."""
    calls = _count_emits(monkeypatch)
    runtime = World().runtime()
    for _ in range(2):
        with pytest.raises(MeldExecutionError, match="Failed to apply overrides") as caught:
            runtime.execute_with_overrides(None, {"nosuch": 1})
        assert "No sockets found for override path 'nosuch'" in str(caught.value.__cause__)
    assert calls["emit"] == 1
    runtime.cleanup()


def test_runtime_runs_the_normal_plan_without_winning_operands() -> None:
    """`None`, `{}` and empty positional payloads run the normal plan, which builds the whole graph (B8)."""
    world = World()
    runtime = world.runtime()
    for payload in (None, {}, {"__args__": []}, {"__args__": None}):
        result = runtime.execute_with_overrides(None, payload)
        assert [arg.name for arg in result.args] == ["a", "b"] and result.args[0].args[0].name == "x"
    assert runtime.execute_normal(None).args[1].name == "b"
    assert world.built == Counter({"x": 5, "a": 5, "b": 5, "root": 5})
    runtime.cleanup()


def test_runtime_compiles_per_arity_and_rejects_non_sequences() -> None:
    """Each `__args__` length gets its plan; a non-list payload raises today's error."""
    world = World()
    runtime = world.runtime()
    first = object()
    assert runtime.execute_with_overrides(None, {"__args__": [first]}).args[0] is first
    assert runtime.execute_with_overrides(None, {"__args__": (first, "b")}).args[:2] == (first, "b")
    with pytest.raises(MeldExecutionError, match="__args__ override must be a list or tuple"):
        runtime.execute_with_overrides(None, {"__args__": first})
    runtime.cleanup()


def test_runtime_evicts_the_oldest_key_set_at_the_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    """At the cap the first stored key set is dropped and recompiled on its next use."""
    monkeypatch.setattr(SitePlanOverrideRuntime, "MAX_PLANS", 2)
    calls = _count_emits(monkeypatch)
    runtime = World().runtime()
    for keys in (("limit",), ("b",), ("a",)):
        runtime.execute_with_overrides(None, {key: 1 for key in keys})
    runtime.execute_with_overrides(None, {"limit": 1})
    assert calls["emit"] == 5
    runtime.cleanup()


def test_runtime_cleanup_is_idempotent_and_refuses_new_compiles() -> None:
    """After cleanup a new key set cannot compile."""
    runtime = World().runtime()
    dispatcher = runtime.execute_with_overrides
    runtime.cleanup()
    runtime.cleanup()
    with pytest.raises(RuntimeError):
        dispatcher(None, {"limit": 1})


def test_runtime_requires_a_root_step() -> None:
    """A runtime over steps without the root instance key is refused."""
    world = World()
    with pytest.raises(RuntimeError, match="no step for root instance"):
        SitePlanOverrideRuntime(
            steps=world.steps[:3], root_spell=world.spells["root"], root_instance_key=("root", None),
        )


def test_normal_mode_emits_a_meld_only_plan_and_refuses_supplied_keys() -> None:
    """Normal mode gives `(meld) -> instance` for the empty key set; a key set that supplies anything is refused."""
    world = World()
    graph = world.graph()

    def emit(keys: Tuple[str, ...]) -> Tuple[str, Dict[str, Any], Tuple[SitePlanStep, ...]]:
        return SitePlanLowering.emit(
            steps=world.steps, site_graph=graph, resolution=OverrideKeyResolver.resolve(graph, keys),
            root_instance_key=("root", None), root_spell_id="root", root_spell_name="root", arity=0,
            normal_mode=True,
        )

    source, namespace, _ = emit(())
    exec(compile(source, "<test>", "exec"), namespace)
    result = namespace[SitePlanLowering.PLAN_FUNCTION_NAME](None)
    assert [arg.name for arg in result.args] == ["a", "b"]
    with pytest.raises(RuntimeError, match="supplies nothing"):
        emit(("a",))
    graph.cleanup()


def test_normal_plan_skips_the_children_of_a_stored_shared_site() -> None:
    """The runtime's normal plan reuses stored S without building X again (B2 on normal melds)."""
    built, spells, steps, topologies = _shared_world()
    root = spells["root"]
    root._spellbook = SimpleNamespace(
        _spell_system_states=SimpleNamespace(get_local_topology_by_id=topologies.get)
    )
    runtime = SitePlanOverrideRuntime(steps=steps, root_spell=root, root_instance_key=("root", 0))
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    first = runtime.execute_normal(meld)
    second = runtime.execute_normal(meld)
    assert second is not first and second.args[0] is first.args[0]
    assert built == Counter({"x": 1, "s": 1, "root": 2})
    runtime.cleanup()


def test_runtime_site_graph_errors_are_not_override_errors() -> None:
    """A step list whose dependency has no step fails construction unwrapped, not as "Failed to apply overrides"."""
    world = World()
    root = world.spells["root"]
    root._spellbook = SimpleNamespace(
        _spell_system_states=SimpleNamespace(get_local_topology_by_id=world.topologies.get)
    )
    steps = tuple(step for step in world.steps if step.instance_key != ("b", 2))
    with pytest.raises(RuntimeError) as caught:
        SitePlanOverrideRuntime(steps=steps, root_spell=root, root_instance_key=("root", None))
    assert not isinstance(caught.value, MeldExecutionError)


def _unresolved(spell_id: str, name: str, position: int) -> SpellSocketDescriptor:
    """Build one UNRESOLVED_INPUT socket descriptor."""
    return SpellSocketDescriptor(
        spell_id=spell_id, param_name=name, position=position, socket_kind=SocketKind.UNRESOLVED_INPUT,
        is_collection=False, is_optional=False, target_spell_ids=(), parameter_kind="POSITIONAL_OR_KEYWORD",
    )


def _needs_input(spell: SimpleNamespace, topology: SpellLocalTopology) -> None:
    """Let a fake spell answer the live-topology read the unresolved-input error makes."""
    spell._spell_system_states = SimpleNamespace(get_local_topology=lambda index: topology)


def test_plan_raises_an_unsupplied_unresolved_input_before_building_anything() -> None:
    """Root(a: A(x: X), t: T(work)): without a key nothing is built (B6); with `t>work` T gets the value."""
    built: Counter = Counter()
    spells = {name: _spell(name, built) for name in ("x", "a", "t", "root")}
    task_topology = SpellLocalTopology("t", (_unresolved("t", "work", 0),))
    _needs_input(spells["t"], task_topology)
    steps = (
        _step(("x", 3), spells["x"]),
        _step(("a", 1), spells["a"], ("x", (("x", 3),))),
        _step(("t", 2), spells["t"]),
        _step(("root", 0), spells["root"], ("a", (("a", 1),)), ("t", (("t", 2),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "a", 0), _socket("root", "t", 1))),
        "a": SpellLocalTopology("a", (_socket("a", "x", 0),)),
        "t": task_topology,
    }
    with pytest.raises(UnresolvedInputError) as caught:
        _compile_plan(steps, topologies, ("root", 0))(None, {})
    assert (caught.value.param_name, caught.value.unresolved_params) == ("work", ("work",))
    assert caught.value.__cause__ is None
    assert built == Counter()
    value = object()
    result = _compile_plan(steps, topologies, ("root", 0), ("t>work",))(None, {"t>work": value})
    assert result.args[1].args == (value,)
    assert built == Counter({"x": 1, "a": 1, "t": 1, "root": 1})


def test_shared_site_unresolved_input_is_checked_in_its_miss_before_its_children() -> None:
    """S(x: X, work) shared: a miss without a key raises before X is built; a stored S never demands."""
    built: Counter = Counter()
    spells = {"x": _spell("x", built), "s": _spell("s", built, Existence.unique_per_conduit),
              "root": _spell("root", built)}
    shared_topology = SpellLocalTopology("s", (_socket("s", "x", 0), _unresolved("s", "work", 1)))
    _needs_input(spells["s"], shared_topology)
    steps = (
        _step(("x", 2), spells["x"]),
        _step(("s", None), spells["s"], ("x", (("x", 2),))),
        _step(("root", 0), spells["root"], ("s", (("s", None),))),
    )
    topologies = {"root": SpellLocalTopology("root", (_socket("root", "s", 0),)), "s": shared_topology}
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    with pytest.raises(UnresolvedInputError):
        _compile_plan(steps, topologies, ("root", 0))(meld, {})
    assert built == Counter()
    value = object()
    first = _compile_plan(steps, topologies, ("root", 0), ("s>work",))(meld, {"s>work": value})
    assert first.args[0].args[1] is value
    second = _compile_plan(steps, topologies, ("root", 0))(meld, {})
    assert second.args[0] is first.args[0]
    assert built == Counter({"x": 1, "s": 1, "root": 2})


# --- Call shape (P5): positional only where the receiving code binds the position to that name ---


@pytest.fixture(autouse=True)
def _closure_fakes_are_plain_targets(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Let the fake spells' `construct(*args, **kwargs)` closures take positional operands.

    They stand for plain classes, and the plan contracts above read their `args`. Real classes and
    functions (the call-shape contracts below) go through the real `positional_run`.
    """
    real = SitePlanLowering.positional_run

    def positional_run(target: Any, names: Tuple[str, ...]) -> int:
        """Treat this file's closure fakes as plain targets; defer everything else."""
        if type(target) is FunctionType and target.__qualname__.endswith("<locals>.construct"):
            return len(names)
        return real(target, names)

    monkeypatch.setattr(SitePlanLowering, "positional_run", staticmethod(positional_run))


class _Dep:
    """A plain dependency."""

    def __init__(self) -> None:
        """Nothing to keep."""


class _PlainTarget:
    """A plain class: a positional call binds exactly as the keyword call would."""

    def __init__(self, a: _Dep, b: _Dep) -> None:
        """Keep the operands."""
        self.a = a
        self.b = b


class _NameReadingBase:
    """A base whose `__new__` records the call shape it receives."""

    def __new__(cls, *args: Any, **kwargs: Any) -> Any:
        """Record (positional count, keyword names), then allocate."""
        instance = super().__new__(cls)
        instance.shape = (len(args), tuple(sorted(kwargs)))
        return instance


class _NameReadingTarget(_NameReadingBase):
    """Its signature is its own `__init__`'s, but every call passes through the base `__new__`."""

    def __init__(self, a: _Dep, b: _Dep) -> None:
        """Keep the operands."""
        self.a = a
        self.b = b


class _PositionalOnlyNameReader(_NameReadingBase):
    """Positional-only parameters behind a name-reading `__new__`."""

    def __init__(self, a: _Dep, b: _Dep, /) -> None:
        """Keep the operands."""
        self.a = a
        self.b = b


class _RecordingMeta(type):
    """A metaclass whose `__call__` sees every construction."""

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        """Construct normally."""
        return super().__call__(*args, **kwargs)


class _MetaCallTarget(metaclass=_RecordingMeta):
    """Constructed through a custom metaclass `__call__`."""

    def __init__(self, a: _Dep, b: _Dep) -> None:
        """Keep the operands."""
        self.a = a
        self.b = b


class _Owner:
    """Owns a bound-method spell target; instances are callable too."""

    def method(self, a: _Dep, b: _Dep) -> Tuple[_Dep, _Dep]:
        """Return the operands."""
        return (a, b)

    def __call__(self, a: _Dep, b: _Dep) -> Tuple[_Dep, _Dep]:
        """Return the operands."""
        return (a, b)


def _plain_function(a: _Dep, b: _Dep) -> Tuple[_Dep, _Dep]:
    """A plain function spell target."""
    return (a, b)


def _name_reading_decorator(function: Callable[..., Any]) -> Callable[..., Any]:
    """Wrap `function` in a signature-preserving wrapper that reports the call shape it received."""

    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        """Return (positional count, keyword names, the wrapped result)."""
        return (len(args), tuple(sorted(kwargs)), function(*args, **kwargs))

    return wrapper


@_name_reading_decorator
def _wrapped_function(a: _Dep, b: _Dep) -> Tuple[_Dep, _Dep]:
    """A decorated function spell target."""
    return (a, b)


def _call_shape_plan(target: Any, keys: Tuple[str, ...] = (), arity: int = 0,
                     kind: str = "POSITIONAL_OR_KEYWORD") -> Tuple[Callable[..., Any], str]:
    """Emit and compile the plan of a root `target(a: _Dep, b: _Dep)` over two plain many dependencies."""
    built: Counter = Counter()
    dep_a = _spell("a", built)
    dep_a.spell = _Dep
    dep_b = _spell("b", built)
    dep_b.spell = _Dep
    root = _spell("root", built)
    root.spell = target
    steps = (
        _step(("a", 1), dep_a),
        _step(("b", 2), dep_b),
        _step(("root", None), root, ("a", (("a", 1),)), ("b", (("b", 2),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "a", 0, kind), _socket("root", "b", 1, kind))),
        "a": SpellLocalTopology("a", ()),
        "b": SpellLocalTopology("b", ()),
    }
    graph = SitePlanLowering.build_site_graph(
        root_spell_id="root", root_instance_key=("root", None), steps=steps, topology_for=topologies.get,
    )
    resolution = OverrideKeyResolver.resolve(graph, keys, arity)
    source, namespace, _ = SitePlanLowering.emit(
        steps=steps, site_graph=graph, resolution=resolution, root_instance_key=("root", None),
        root_spell_id="root", root_spell_name="root", arity=arity,
    )
    exec(compile(source, "<test>", "exec"), namespace)
    graph.cleanup()
    return namespace[SitePlanLowering.PLAN_FUNCTION_NAME], source


def test_positional_run_follows_the_code_that_receives_the_call() -> None:
    """Plain classes, functions and bound methods of plain functions bind positions by name; nothing else does."""
    run = SitePlanLowering.positional_run
    assert run(_PlainTarget, ("a", "b")) == 2
    assert run(_PlainTarget, ("a", "c")) == 1
    assert run(_PlainTarget, ("b", "a")) == 0
    assert run(_NameReadingTarget, ("a", "b")) == 0
    assert run(_MetaCallTarget, ("a", "b")) == 0
    assert run(_plain_function, ("a", "b")) == 2
    assert run(_wrapped_function, ("a", "b")) == 0
    assert run(_Owner().method, ("a", "b")) == 2
    assert run(_Owner(), ("a", "b")) == 0


def test_plain_class_root_receives_its_dependencies_positionally() -> None:
    """The fast positional call stays for a plain class."""
    plan, source = _call_shape_plan(_PlainTarget)
    result = plan(None, {})
    assert "(v0, v1)" in source
    assert isinstance(result.a, _Dep) and isinstance(result.b, _Dep)


def test_name_reading_class_receives_names_in_normal_and_override_plans() -> None:
    """A class whose inherited `__new__` sees the call gets its dependencies and supplied values by name."""
    plan, _ = _call_shape_plan(_NameReadingTarget)
    assert plan(None, {}).shape == (0, ("a", "b"))
    plan, _ = _call_shape_plan(_NameReadingTarget, ("a",))
    supplied = _Dep()
    result = plan(None, {"a": supplied})
    assert result.shape == (0, ("a", "b")) and result.a is supplied


def test_root_positional_payload_stays_positional_for_a_name_reading_class() -> None:
    """A caller's `__args__` values keep their positions; the dependency after them goes by name."""
    plan, _ = _call_shape_plan(_NameReadingTarget, ("__args__",), arity=1)
    first = _Dep()
    result = plan(None, {"__args__": [first]})
    assert result.shape == (1, ("b",)) and result.a is first


def test_signature_preserving_wrapper_receives_names() -> None:
    """A `functools.wraps(*args, **kwargs)` wrapper sees names, as the keyword call would give it."""
    plan, _ = _call_shape_plan(_wrapped_function)
    positional_count, names, (a, b) = plan(None, {})
    assert positional_count == 0 and names == ("a", "b")
    assert isinstance(a, _Dep) and isinstance(b, _Dep)


def test_positional_only_parameters_behind_a_name_reading_new_use_the_generic_helper() -> None:
    """A positional-only operand that cannot go positionally makes the step non-direct, as before S2b."""
    _, source = _call_shape_plan(_PositionalOnlyNameReader, kind="POSITIONAL_ONLY")
    assert "_construct_spell_instance(" in source
class _DisposalRecordingStore(FakeStore):
    """A FakeStore that also keeps the disposal list object each registration passed."""

    def __init__(self) -> None:
        """Start empty."""
        super().__init__()
        self.disposal_lists: List[Tuple[str, Optional[List[str]]]] = []

    def add_creation(self, key: str, item: Any, *, has_disposal_methods: bool = False,
                     disposal_methods: Optional[List[str]] = None) -> None:
        """Publish, then record the list passed."""
        super().add_creation(key, item, has_disposal_methods=has_disposal_methods, disposal_methods=disposal_methods)
        self.disposal_lists.append((key, disposal_methods))

    def add_many_creations(self, key: str, item: Any, *, has_disposal_methods: bool = False,
                           disposal_methods: Optional[List[str]] = None) -> None:
        """Record the many registration and the list passed."""
        super().add_many_creations(
            key, item, has_disposal_methods=has_disposal_methods, disposal_methods=disposal_methods,
        )
        self.disposal_lists.append((key, disposal_methods))

    def register_many(self, key: str, item: Any, disposal_methods: List[str]) -> None:
        """Record the hot-verb many registration and the list passed (2026-10-01)."""
        super().register_many(key, item, disposal_methods)
        self.disposal_lists.append((key, disposal_methods))


def test_registration_passes_each_spells_live_ordered_disposal_list() -> None:
    """A many dependency and a shared site both register with their Spell's own list object, order intact."""
    built: Counter = Counter()
    spells = {
        "d": _spell("d", built, disposal=("stop", "flush", "close")),
        "s": _spell("s", built, Existence.unique_per_conduit, disposal=("close", "stop")),
        "root": _spell("root", built),
    }
    steps = (
        _step(("d", 2), spells["d"]),
        _step(("s", None), spells["s"], ("d", (("d", 2),))),
        _step(("root", 0), spells["root"], ("s", (("s", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "s", 0),)),
        "s": SpellLocalTopology("s", (_socket("s", "d", 0),)),
    }
    plan = _compile_plan(steps, topologies, ("root", 0))
    store = _DisposalRecordingStore()
    plan(SimpleNamespace(_spellspace_creations=None, _conduit_creations=store), {})
    assert [key for key, _passed in store.disposal_lists] == ["d", "s"]
    for key, passed in store.disposal_lists:
        assert passed == spells[key].disposal_method_names
        assert passed is spells[key].disposal_method_names


class _ExplodingGuard:
    """A lock stand-in whose acquisition fails the test."""

    def __enter__(self) -> None:
        """Fail: the path under test must not take a lock."""
        raise AssertionError("a warm hit must not take a lock")

    def __exit__(self, *exc_info: Any) -> None:
        """Nothing to release."""
        return None


def test_unique_warm_hit_takes_neither_the_spell_lock_nor_a_slot_guard() -> None:
    """A stored `unique` dependency is read from its owner store without the Spell lock or a slot guard."""
    built: Counter = Counter()
    spells = {"s": _spell("s", built, Existence.unique), "root": _spell("root", built)}
    stored = object()
    owner_store = spells["s"]._owner_creations
    owner_store._creations["s"] = stored
    owner_store.slot_guard = lambda spell_id: _ExplodingGuard()
    spells["s"]._lock = _ExplodingGuard()
    steps = (
        _step(("s", None), spells["s"], lock_hint=True),
        _step(("root", 0), spells["root"], ("s", (("s", None),))),
    )
    topologies = {"root": SpellLocalTopology("root", (_socket("root", "s", 0),))}
    plan = _compile_plan(steps, topologies, ("root", 0))
    result = plan(SimpleNamespace(_spellspace_creations=None, _conduit_creations=FakeStore()), {})
    assert result.args == (stored,)
    assert built == Counter({"root": 1})


# ---------------------------------------------------------------------------------------------------------------
# Lazy instance_results (S8, 2026-10-03): no dict on the warm path; a literal per generic construction.


def _generic_miss_world() -> Tuple[Counter, Dict[str, SimpleNamespace], Tuple[SitePlanStep, ...], Dict[str, Any]]:
    """Root(s: S(x: X(y: Y, z: Z, c=contract)), z: Z) with S and Z shared and X generic (contract payload)."""
    built: Counter = Counter()
    shared = Existence.unique_per_conduit
    spells = {
        "y": _spell("y", built), "z": _spell("z", built, shared), "x": _spell("x", built),
        "s": _spell("s", built, shared), "root": _spell("root", built),
    }
    generic = SitePlanStep(
        instance_key=("x", 3), spell=spells["x"], existence=Existence.many,
        dependency_resolution_order=(("y", (("y", 4),)), ("z", (("z", None),))),
        collection_param_names=frozenset(), uses_positional_override=False, contract_positional_override=None,
        has_contract_payload=True, contract_payload={"c": "contract"}, use_spell_lock_hint=False,
    )
    steps = (
        _step(("y", 4), spells["y"]),
        _step(("z", None), spells["z"]),
        generic,
        _step(("s", None), spells["s"], ("x", (("x", 3),))),
        _step(("root", 0), spells["root"], ("s", (("s", None),)), ("z", (("z", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "s", 0), _socket("root", "z", 1))),
        "s": SpellLocalTopology("s", (_socket("s", "x", 0),)),
        "x": SpellLocalTopology("x", (_socket("x", "y", 0), _socket("x", "z", 1))),
    }
    return built, spells, steps, topologies


def _emit_source(steps: Tuple[SitePlanStep, ...], topologies: Dict[str, Any], root_key: Key,
                 keys: Tuple[str, ...] = ()) -> Tuple[Callable[..., Any], str]:
    """Resolve, emit and compile one override-mode plan; return it with its source."""
    graph = SitePlanLowering.build_site_graph(
        root_spell_id="root", root_instance_key=root_key, steps=steps, topology_for=topologies.get,
    )
    resolution = OverrideKeyResolver.resolve(graph, keys)
    source, namespace, _ = SitePlanLowering.emit(
        steps=steps, site_graph=graph, resolution=resolution, root_instance_key=root_key,
        root_spell_id="root", root_spell_name="root", arity=0,
    )
    exec(compile(source, "<test>", "exec"), namespace)
    graph.cleanup()
    return namespace[SitePlanLowering.PLAN_FUNCTION_NAME], source


def test_dict_mode_plan_builds_no_dict_on_the_warm_path_and_a_literal_in_the_miss() -> None:
    """The plan top allocates and stores nothing; X, built inside S's miss, gets a literal of exactly {y, z}."""
    built, _spells, steps, topologies = _generic_miss_world()
    plan, source = _emit_source(steps, topologies, ("root", 0))
    body = source[source.index(f"def {SitePlanLowering.PLAN_FUNCTION_NAME}"):]
    assert "instance_results" not in body
    assert "instance_results[" not in source
    assert re.search(r"def _miss3\(meld, ov, c3, v1\):", source), source
    assert source.count("instance_results = ") == 1
    assert "instance_results = {key0: v0, key1: v1}" in source
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    first = plan(meld, {})
    x = first.args[0].args[0]
    assert x.kwargs["y"].name == "y" and x.kwargs["c"] == "contract" and x.kwargs["z"] is first.args[1]
    second = plan(meld, {})
    assert second.args == first.args
    assert built == Counter({"y": 1, "z": 1, "x": 1, "s": 1, "root": 2})


def test_generic_step_without_dependencies_gets_an_empty_literal() -> None:
    """An existing-object site reads no key: its miss builds from `{}` and the warm hit reads the store only."""
    built: Counter = Counter()
    existing = _spell("e", built, Existence.unique)
    existing.is_existing_creation = True
    existing.user_created_object = object()
    spells = {"e": existing, "root": _spell("root", built)}
    steps = (_step(("e", None), spells["e"]), _step(("root", 0), spells["root"], ("e", (("e", None),))))
    topologies = {"root": SpellLocalTopology("root", (_socket("root", "e", 0),))}
    plan, source = _emit_source(steps, topologies, ("root", 0))
    assert source.count("instance_results = {}") == 1
    assert "instance_results[" not in source
    assert "instance_results" not in source[source.index(f"def {SitePlanLowering.PLAN_FUNCTION_NAME}"):]
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    first = plan(meld, {})
    assert first.args[0] is existing.user_created_object
    assert plan(meld, {}).args[0] is first.args[0]
    assert built == Counter({"root": 2})


def test_masked_generic_step_literal_omits_the_supplied_parameter() -> None:
    """With X's `y` supplied, X's literal carries only Z (Y is cut from the plan) and the value is applied last."""
    built, _spells, steps, topologies = _generic_miss_world()
    plan, source = _emit_source(steps, topologies, ("root", 0), ("s>x>y",))
    # The demand cuts Y, so the kept steps renumber (z=0, x=1, s=2, root=3): X's literal is Z alone.
    assert source.count("instance_results = ") == 1
    assert "instance_results = {key0: v0}" in source
    meld = SimpleNamespace(_conduit_creations=FakeStore())
    first = plan(meld, {"s>x>y": "given"})
    x = first.args[0].args[0]
    assert x.kwargs["y"] == "given" and x.kwargs["c"] == "contract" and x.kwargs["z"] is first.args[1]
    assert built == Counter({"z": 1, "x": 1, "s": 1, "root": 1})


def test_generic_collection_parameter_literal_carries_every_member_key() -> None:
    """A contract-payload step with a two-member list parameter gets both member keys and a two-element list."""
    built: Counter = Counter()
    spells = {
        "m1": _spell("m1", built), "m2": _spell("m2", built), "x": _spell("x", built), "root": _spell("root", built),
    }
    generic = SitePlanStep(
        instance_key=("x", 3), spell=spells["x"], existence=Existence.many,
        dependency_resolution_order=(("items", (("m1", 1), ("m2", 2))),), collection_param_names=frozenset({"items"}),
        uses_positional_override=False, contract_positional_override=None, has_contract_payload=True,
        contract_payload={"c": "contract"}, use_spell_lock_hint=False,
    )
    steps = (
        _step(("m1", 1), spells["m1"]), _step(("m2", 2), spells["m2"]), generic,
        _step(("root", 0), spells["root"], ("x", (("x", 3),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "x", 0),)),
        "x": SpellLocalTopology("x", (_socket("x", "items", 0, collection=True),)),
    }
    plan, source = _emit_source(steps, topologies, ("root", 0))
    assert "instance_results = {key0: v0, key1: v1}" in source
    first = plan(SimpleNamespace(_conduit_creations=FakeStore()), {})
    x = first.args[0]
    assert [member.name for member in x.kwargs["items"]] == ["m1", "m2"] and x.kwargs["c"] == "contract"
    assert built == Counter({"m1": 1, "m2": 1, "x": 1, "root": 1})


def _shared_source(steps: Tuple[SitePlanStep, ...], topologies: Dict[str, Any],
                   keys: Tuple[str, ...]) -> Tuple[str, Dict[str, Any]]:
    """Emit one plan over the shared world and return its (source, namespace) without executing it."""
    graph = SitePlanLowering.build_site_graph(
        root_spell_id="root", root_instance_key=("root", 0), steps=steps, topology_for=topologies.get,
    )
    resolution = OverrideKeyResolver.resolve(graph, keys)
    source, namespace, _ = SitePlanLowering.emit(
        steps=steps, site_graph=graph, resolution=resolution, root_instance_key=("root", 0),
        root_spell_id="root", root_spell_name="root", arity=0,
    )
    graph.cleanup()
    return source, namespace


def test_unique_site_of_an_automatic_provider_binds_its_owner_store_as_a_constant() -> None:
    """S9: the alias line is gone, `c1` is the owner store itself, and the plan publishes and reuses through it."""
    built, spells, steps, topologies = _shared_world(existence=Existence.unique)
    source, namespace = _shared_source(steps, topologies, ())

    assert "c1 = spells[1]._owner_creations" not in source
    assert "v1 = c1._creations.get(sid1)" in source
    assert namespace["c1"] is spells["s"]._owner_creations
    exec(compile(source, "<test>", "exec"), namespace)
    plan = namespace[SitePlanLowering.PLAN_FUNCTION_NAME]
    first = plan(SimpleNamespace(), {})
    second = plan(SimpleNamespace(), {})
    assert first.args[0] is second.args[0] is spells["s"]._owner_creations._creations["s"]
    assert built == Counter({"x": 1, "s": 1, "root": 2})


def test_unique_site_of_a_dynamic_provider_keeps_the_per_creation_store_read() -> None:
    """A provider owned by a dynamic conduit (transfer can repoint its store) is read as before."""
    built, spells, steps, topologies = _shared_world(existence=Existence.unique)
    spells["s"]._dynamic_environment = True
    source, namespace = _shared_source(steps, topologies, ())

    assert "    c1 = spells[1]._owner_creations" in source
    assert "c1" not in namespace
    exec(compile(source, "<test>", "exec"), namespace)
    result = namespace[SitePlanLowering.PLAN_FUNCTION_NAME](SimpleNamespace(), {})
    assert spells["s"]._owner_creations._creations["s"] is result.args[0]


def test_unique_site_of_an_unowned_provider_keeps_the_read() -> None:
    """A provider with no owner store yet emits today's line, so its failure mode is unchanged."""
    _built, spells, steps, topologies = _shared_world(existence=Existence.unique)
    spells["s"]._owner_creations = None
    source, namespace = _shared_source(steps, topologies, ())

    assert "    c1 = spells[1]._owner_creations" in source
    assert "c1" not in namespace


def test_per_conduit_site_read_is_unchanged_by_the_owner_store_constant() -> None:
    """The `meld.<store>` routes never bind a constant: the store is one attribute read on the parameter."""
    _built, _spells, steps, topologies = _shared_world()
    source, namespace = _shared_source(steps, topologies, ())

    assert "    c1 = meld._conduit_creations" in source
    assert "c1" not in namespace


def _miss_children_world() -> Tuple[Counter, Tuple[SitePlanStep, ...], Dict[str, Any]]:
    """
    Root(s: S(a: D1, b: N, c: D2, t: T), limit=1) with S and T `unique_per_conduit`, D1 and D2 disposal-bearing.

    Step indexes: D1 0, N 1, D2 2, T 3, S 4, root 5. N is a `many` without disposal methods and T a shared site
    nested in S's miss that builds no child; neither registers anywhere.
    """
    built: Counter = Counter()
    shared = Existence.unique_per_conduit
    spells = {
        "d1": _spell("d1", built, disposal=("close",)), "n": _spell("n", built),
        "d2": _spell("d2", built, disposal=("close",)), "t": _spell("t", built, shared),
        "s": _spell("s", built, shared), "root": _spell("root", built),
    }
    steps = (
        _step(("d1", 1), spells["d1"]),
        _step(("n", 2), spells["n"]),
        _step(("d2", 3), spells["d2"]),
        _step(("t", None), spells["t"]),
        _step(
            ("s", None), spells["s"],
            ("a", (("d1", 1),)), ("b", (("n", 2),)), ("c", (("d2", 3),)), ("t", (("t", None),)),
        ),
        _step(("root", 0), spells["root"], ("s", (("s", None),))),
    )
    topologies = {
        "root": SpellLocalTopology("root", (_socket("root", "s", 0), _socket("root", "limit", 1, optional=True))),
        "s": SpellLocalTopology(
            "s", (_socket("s", "a", 0), _socket("s", "b", 1), _socket("s", "c", 2), _socket("s", "t", 3)),
        ),
    }
    return built, steps, topologies


def _function_source(source: str, name: str) -> str:
    """Return the source of one emitted function (`_miss4`, `_site_plan_executor`, ...) up to the next def."""
    return source.split(f"def {name}(")[1].split("\ndef ")[0]


@pytest.mark.parametrize("keys", [(), ("limit",)], ids=["normal-key-set", "override-key-set"])
def test_a_miss_registers_its_disposal_bearing_children_through_the_innermost_scope(keys: Tuple[str, ...]) -> None:
    """
    S's miss selects the meld's innermost scope once, before its children, and registers D1 and D2 through it; N has
    no disposal methods and T's miss builds no child, so T selects nothing. No emitted function adopts children or
    registers a child in a holder's store (the owner's decision, 2026-10-24). An override key set that supplies none
    of S's parameters emits the same miss.
    """
    _built, steps, topologies = _miss_children_world()
    source, _namespace = _shared_source(steps, topologies, keys)

    assert "adopt_children" not in source
    miss = _function_source(source, "_miss4")
    assert miss.count("many_store = meld._spellspace_creations") == 1
    registrations = [line.strip() for line in miss.splitlines() if "register_many" in line]
    assert registrations == ["many_store.register_many(sid0, v0, dm0)", "many_store.register_many(sid2, v2, dm2)"]
    assert miss.index("many_store = meld._spellspace_creations") < miss.index("many_store.register_many(")
    assert "many_store" not in _function_source(source, "_miss3")
    assert "many_store" not in _function_source(source, SitePlanLowering.PLAN_FUNCTION_NAME)


def test_a_miss_registers_its_built_children_in_the_innermost_scope_once_per_build() -> None:
    """Run the plan: the innermost scope receives S's two disposal-bearing children once; a warm meld adds none."""
    built, steps, topologies = _miss_children_world()
    plan = _compile_plan(steps, topologies, ("root", 0))
    store = FakeStore()
    meld = SimpleNamespace(_spellspace_creations=None, _conduit_creations=store)

    first = plan(meld, {})
    plan(meld, {})

    held = first.args[0]
    values = list(held.args) + list(held.kwargs.values())
    children = {value.name: value for value in values}
    assert store.disposal_adds == [("d1", children["d1"]), ("d2", children["d2"])]
    assert built == Counter({"d1": 1, "n": 1, "d2": 1, "t": 1, "s": 1, "root": 2})


# --- An open contract, and what a parent hands down (0.2.8367, GitHub #532 and #536) ---
def _contract(spell_id: str, name: str, position: int) -> SpellSocketDescriptor:
    """Build one SPELL_CONTRACT socket descriptor."""
    return SpellSocketDescriptor(
        spell_id=spell_id, param_name=name, position=position, socket_kind=SocketKind.SPELL_CONTRACT,
        is_collection=False, is_optional=False, target_spell_ids=(), contract_key=("thing", "__default__"),
        parameter_kind="POSITIONAL_OR_KEYWORD",
    )


def _handing_step(key: Key, spell: SimpleNamespace, payload: Dict[str, Any]) -> SitePlanStep:
    """Build a step without dependencies whose parent hands `payload` down."""
    return SitePlanStep(
        instance_key=key, spell=spell, existence=spell.existence, dependency_resolution_order=(),
        collection_param_names=frozenset(), uses_positional_override="__args__" in payload,
        contract_positional_override=payload.get("__args__"), has_contract_payload=True, contract_payload=payload,
        use_spell_lock_hint=False,
    )


def test_plan_raises_an_open_contract_before_building_anything_and_builds_a_filled_one() -> None:
    """Root(t: T(work by contract)): raises without a dependency for it, and builds with one, or with a value."""
    built: Counter = Counter()
    spells = {name: _spell(name, built) for name in ("x", "t", "root")}
    topology = SpellLocalTopology("t", (_contract("t", "work", 0),))
    _needs_input(spells["t"], topology)
    topologies = {"root": SpellLocalTopology("root", (_socket("root", "t", 0),)), "t": topology}
    root = _step(("root", 0), spells["root"], ("t", (("t", 1),)))
    open_steps = (_step(("t", 1), spells["t"]), root)
    filled_steps = (_step(("x", 2), spells["x"]), _step(("t", 1), spells["t"], ("work", (("x", 2),))), root)

    with pytest.raises(UnresolvedInputError) as caught:
        _compile_plan(open_steps, topologies, ("root", 0))(None, {})
    assert (caught.value.param_name, caught.value.unresolved_params) == ("work", ("work",))
    assert built == Counter()
    value = object()
    handed = _compile_plan(open_steps, topologies, ("root", 0), ("t>work",))(None, {"t>work": value}).args[0]
    assert handed.args == (value,)
    filled = _compile_plan(filled_steps, topologies, ("root", 0))(None, {}).args[0]
    assert filled.args[0].name == "x"


@pytest.mark.parametrize("make", [_unresolved, _contract], ids=["by_type", "by_contract"])
def test_plan_takes_what_a_parent_hands_down_as_supplied(
        make: Callable[[str, str, int], SpellSocketDescriptor],
) -> None:
    """A payload supplies the inputs that it names or places. One that is left out is still missing."""
    built: Counter = Counter()
    spells = {name: _spell(name, built) for name in ("t", "root")}
    topology = SpellLocalTopology("t", (make("t", "work", 0), make("t", "rest", 1)))
    _needs_input(spells["t"], topology)
    topologies = {"root": SpellLocalTopology("root", (_socket("root", "t", 0),)), "t": topology}
    root = _step(("root", 0), spells["root"], ("t", (("t", 1),)))

    def missing(payload: Dict[str, Any]) -> Tuple[str, ...]:
        """Run the plan, and return what it asks for."""
        with pytest.raises(UnresolvedInputError) as caught:
            _compile_plan((_handing_step(("t", 1), spells["t"], payload), root), topologies, ("root", 0))(None, {})
        return caught.value.unresolved_params

    assert missing({"work": 1}) == ("rest",)
    assert missing({"rest": 1}) == ("work",)
    assert missing({"__args__": (1,)}) == ("rest",)
    assert built == Counter()
    for payload in ({"work": 1, "rest": 2}, {"__args__": (1, 2)}, {"__args__": (1,), "rest": 2}):
        plan = _compile_plan((_handing_step(("t", 1), spells["t"], payload), root), topologies, ("root", 0))
        made = plan(None, {}).args[0]
        assert [*made.args, *made.kwargs.values()] == [1, 2]


def _shared_chain(length: int) -> Tuple[Counter, Tuple[SitePlanStep, ...], Dict[str, Any]]:
    """
    Make a chain of shared sites, each taking the one before it, the last one the root.

    Args:
        length: How many sites.

    Returns:
        Tuple[Counter, Tuple[SitePlanStep, ...], Dict[str, Any]]: Build counts, providers-first steps, topologies.
    """
    built: Counter = Counter()
    names = [f"s{index}" for index in range(length)]
    steps = [_step((names[0], None), _spell(names[0], built, Existence.unique_per_conduit))]
    topologies: Dict[str, Any] = {}
    for below, name in zip(names, names[1:]):
        steps.append(
            _step((name, None), _spell(name, built, Existence.unique_per_conduit), ("dep", ((below, None),)))
        )
        topologies[name] = SpellLocalTopology(name, (_socket(name, "dep", 0),))
    return built, tuple(steps), topologies


def test_each_miss_is_written_after_the_misses_it_calls() -> None:
    """A miss function's source follows the misses its own build calls, the deepest one first."""
    _, steps, topologies = _shared_chain(5)
    graph = SitePlanLowering.build_site_graph(
        root_spell_id="s4", root_instance_key=("s4", None), steps=steps, topology_for=topologies.get,
    )
    source, _, _ = SitePlanLowering.emit(
        steps=steps, site_graph=graph, resolution=OverrideKeyResolver.resolve(graph, ()),
        root_instance_key=("s4", None), root_spell_id="s4", root_spell_name="s4", arity=0,
    )
    graph.cleanup()

    assert re.findall(r"^def (\w+)\(", source, re.MULTILINE) == [
        "_miss0", "_miss1", "_miss2", "_miss3", "_miss4", SitePlanLowering.PLAN_FUNCTION_NAME,
    ]


def test_a_chain_longer_than_the_recursion_limit_allows_is_emitted_and_built() -> None:
    """The writer no longer calls itself for every link, so the plan is written and builds the chain once (#574)."""
    built, steps, topologies = _shared_chain(300)
    previous = sys.getrecursionlimit()
    sys.setrecursionlimit(600)
    try:
        plan = _compile_plan(steps, topologies, ("s299", None))
        meld = SimpleNamespace(_conduit_creations=FakeStore(), _spellspace_creations=None)
        first = plan(meld, {})
        second = plan(meld, {})
    finally:
        sys.setrecursionlimit(previous)

    assert first is second
    assert len(built) == 300 and set(built.values()) == {1}
