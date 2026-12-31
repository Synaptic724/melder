"""
Integration: a crystallizer load holds its Aetheric Mediator claim for its whole span (patch
plane_load_claims_2026_12_17; GitHub #209, point 1 the 0.2.8336 C13/C14 fixes left open; the owner's decisions of
2026-12-19).

`load_checkpoint` claims `world` EXCLUSIVE (CHECKPOINT_LOAD) and `restore_formation_record` its target frame
(FORMATION_LOAD: `world` INTENT plus `frame:<target>` EXCLUSIVE, or `world` EXCLUSIVE with no target), before load
authority and until after its release. Frame births take FRAME_CREATE through both of Aether's doors, so a birth on a
thread outside the load waits for it; the load's own threads - the loading thread and its enrolled restore workers -
are covered by its claim. Until this patch a load held only the LoadGate, which parks transactions inside frames but
not frame births, and a birth on another thread inside the span could decide the restored world:
- a first frame sealed the spell-id regime before the load's `aether_configuration` stage, so a record needing
  per-frame ids refused ("binds one spell id in two frames"), where the same load alone completes;
- Nexus's create of a recorded frame froze its own posture before the frames stage, so the restored frame ran under
  Nexus's posture and gained Nexus's root.
The restore also reports a recorded frame posture it cannot apply (`live_frame_posture_kept_recorded_posture_skipped`).
Since 0.2.8359 only a saved conduit gets there, because a load that brings a frame needs a free name (GitHub #499).

Each test pauses a real load right after it takes load authority (`CrystalLoaderSystem._enroll_restore_cohort`, which
runs after both claims) and acts on another thread. Runs only on 3.14t (melder package root import chain).
"""
import pathlib
import threading
from typing import Callable, Dict, Iterator, List, Optional, Tuple

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.aetheric_frame.aetheric_frame_configuration import AethericFrameConfiguration
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.configuration.system_state import SystemState
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystal_loader_system.crystal_loader_system import CrystalLoaderSystem
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus


class PlaneClaimTenantService:
    """Importable restore target bound in the recorded tenant frames."""

    def __init__(self) -> None:
        """Initialize the marker service."""
        self.alive: bool = True


def _reset_world() -> None:
    """Reset every world singleton and rebind the static Aether references, as a new process would start."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def reset_world_singletons() -> Iterator[None]:
    """Isolate each test behind fresh Aether, Nexus and Crystallizer singletons."""
    _reset_world()
    yield
    _reset_world()


@pytest.fixture()
def cache_root(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """Route the crystallizer cache into a per-test directory."""
    from melder.crystallizer.asset_management import crystallizer_cache

    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root),
    )
    return root


def _activate_crystallizer() -> Crystallizer:
    """Activate the Aether-hosted crystallizer with default knobs (the parallel restore driver)."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _install_regime(process_wide: bool) -> None:
    """Configure and activate the live Aether with one spell-id regime before any frame exists."""
    policy = AetherConfiguration().with_defaults().with_process_wide_unique_spell_ids(process_wide)
    policy.activate()
    Aether().activate(policy)


def _tenant(frame: str, root: str) -> Conduit:
    """Build one tenant: a Book in `frame`, postured dynamic with caching off, with one bind; return its named root."""
    book = Spellbook(aetheric_frame=frame, configuration=SpellbookConfiguration(frame).with_defaults())
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None, system_caching_enabled=False,
    )
    book.bind(spell=PlaneClaimTenantService, existence="many")
    return book.conjure(name=root, dynamic=True)


def _record(crystallizer: Crystallizer) -> str:
    """Seal and flush one checkpoint of the current world; return its id."""
    checkpoint_id = crystallizer.create_checkpoint()
    crystallizer.flush_checkpoint(checkpoint_id)
    return checkpoint_id


def _record_tenant_world() -> str:
    """Record one tenant frame "tenant_a" under the default regime; return the checkpoint id."""
    crystallizer = _activate_crystallizer()
    _tenant("tenant_a", "root_a")
    return _record(crystallizer)


def _record_per_frame_world() -> str:
    """Record a per-frame-id world binding one class in two frames; return the checkpoint id."""
    _install_regime(False)
    crystallizer = _activate_crystallizer()
    _tenant("tenant_a", "root_a")
    _tenant("tenant_b", "root_b")
    return _record(crystallizer)


def _rebooted(checkpoint_id: str) -> Crystallizer:
    """Reset the world as a new process would and reload the flushed checkpoint; return the new crystallizer."""
    _reset_world()
    rebooted = _activate_crystallizer()
    rebooted.reload_cached_checkpoint(checkpoint_id)
    return rebooted


def _enable_nexus() -> Nexus:
    """Activate Nexus the way the frame-authoring component tests do (indexed frames, eight at most)."""
    nexus = Nexus()
    configuration = nexus.create_configuration()
    configuration.with_rift_creation_enabled(True)
    configuration.with_direct_rift_access(True)
    configuration.with_nexus_frame_mode("indexed")
    configuration.with_max_nexus_frame_count(8)
    nexus.activate(configuration)
    return nexus


def _start(work: Callable[[], object]) -> Tuple[threading.Thread, Dict[str, object]]:
    """Run `work` on a daemon thread; return the thread and its outcome ("result" or "error") once done."""
    outcome: Dict[str, object] = {}

    def run() -> None:
        """Record the call's result or its error."""
        try:
            outcome["result"] = work()
        except BaseException as error:
            outcome["error"] = error

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, outcome


class PausedLoad:
    """
    A real crystallizer load run on its own thread and held right after it takes load authority.

    Contract:
        - `_enroll_restore_cohort` runs after the load's plane claim and its LoadGate acquire and drain, before
          admission and the replay; the pause holds the load there until `resume()`.
        - `on_pause`, when given, runs on the loading thread inside the pause (for a nested call).
    """

    def __init__(
            self,
            monkeypatch: pytest.MonkeyPatch,
            load: Callable[[], Dict[str, object]],
            on_pause: Optional[Callable[[], None]] = None,
    ) -> None:
        """
        Start `load` on a thread and wait until it reaches the pause.

        Args:
            monkeypatch: The test's monkeypatch, used to wrap `CrystalLoaderSystem._enroll_restore_cohort`.
            load: The load call, run on the loading thread.
            on_pause: Optional call run on the loading thread while it is paused.
        """
        self.paused: threading.Event = threading.Event()
        self._resume: threading.Event = threading.Event()
        self.outcome: Dict[str, object] = {}
        original = CrystalLoaderSystem._enroll_restore_cohort
        resume = self._resume
        paused = self.paused

        def pause_then_enroll(loader: CrystalLoaderSystem) -> None:
            """Hold the load here, after its claims and before admission, then enrol as usual."""
            if not paused.is_set():
                paused.set()
                if on_pause is not None:
                    on_pause()
                resume.wait(30.0)
            original(loader)

        monkeypatch.setattr(CrystalLoaderSystem, "_enroll_restore_cohort", pause_then_enroll)

        def run() -> None:
            """Run the load and record its report or its error."""
            try:
                self.outcome["report"] = load()
            except BaseException as error:
                self.outcome["error"] = error

        self.thread: threading.Thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        assert self.paused.wait(30.0), "the load never reached its pause"

    def finish(self) -> Dict[str, object]:
        """Let the load go on and wait for it; return its outcome."""
        self._resume.set()
        self.thread.join(120.0)
        assert not self.thread.is_alive(), "the load did not finish"
        return self.outcome


def _messages(error: Optional[BaseException]) -> List[str]:
    """Return the messages of one exception and its chained causes."""
    messages: List[str] = []
    while error is not None:
        messages.append(str(error))
        error = error.__cause__ or error.__context__
    return messages


def test_a_checkpoint_load_holds_world_exclusive_on_the_plane_for_its_span(
        cache_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Contract: while a checkpoint load runs, the plane's claim table holds `world` EXCLUSIVE ("x") for a crystallizer
    holder; once the load ends no scope is held.
    """
    checkpoint_id = _record_tenant_world()
    rebooted = _rebooted(checkpoint_id)
    aether = Aether()
    paused = PausedLoad(monkeypatch, lambda: rebooted.load_checkpoint(checkpoint_id))

    scopes = aether.aetheric_mediator.describe()["claims"]["scopes"]
    outcome = paused.finish()

    assert list(scopes) == ["world"]
    [(holder, mode)] = scopes["world"]
    assert mode == "x"
    assert "crystallizer" in str(holder)
    assert outcome["report"]["status"] == "complete"
    assert aether.aetheric_mediator.describe()["claims"]["scope_count"] == 0


def test_frame_births_on_other_threads_wait_for_a_checkpoint_load_and_proceed_after_it(
        cache_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Contract: during a checkpoint load another thread's `_ensure_frame` of a new name and `_create_frame` both wait;
    after the load they create their frames, and the load completes untouched.
    """
    checkpoint_id = _record_tenant_world()
    rebooted = _rebooted(checkpoint_id)
    aether = Aether()
    paused = PausedLoad(monkeypatch, lambda: rebooted.load_checkpoint(checkpoint_id))

    ensure, ensure_outcome = _start(lambda: aether._ensure_frame("late_ensure"))
    create, create_outcome = _start(lambda: aether._create_frame("late_create"))
    ensure.join(1.0)
    create.join(1.0)
    ensure_waited, create_waited = ensure.is_alive(), create.is_alive()
    frames_during_load = list(aether.list_frame_names())
    outcome = paused.finish()
    ensure.join(30.0)
    create.join(30.0)

    assert ensure_waited and create_waited, "a frame birth did not wait for the load"
    assert frames_during_load == []
    assert outcome["report"]["status"] == "complete"
    assert "error" not in ensure_outcome and "error" not in create_outcome
    assert {"tenant_a", "late_ensure", "late_create"} <= set(aether.list_frame_names())


def test_a_per_frame_record_loads_complete_although_another_thread_births_a_frame_during_it(
        cache_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Regression (#209, point 1): a frame born on another thread right after a load took authority sealed the default
    (process-wide) spell-id regime before the load's `aether_configuration` stage, so a record binding one class in two
    frames under per-frame ids failed ("binds one spell id in two frames"). The birth now waits for the load, the load
    installs the recorded per-frame regime and completes, and the birth then runs under it.
    """
    checkpoint_id = _record_per_frame_world()
    rebooted = _rebooted(checkpoint_id)
    aether = Aether()
    paused = PausedLoad(monkeypatch, lambda: rebooted.load_checkpoint(checkpoint_id))

    birth, birth_outcome = _start(lambda: aether._ensure_frame("born_during_load"))
    birth.join(1.0)
    birth_waited = birth.is_alive()
    outcome = paused.finish()
    birth.join(30.0)

    assert birth_waited, "the birth did not wait for the load"
    error = outcome.get("error")
    assert error is None, _messages(error if isinstance(error, BaseException) else None)
    assert outcome["report"]["status"] == "complete"
    assert aether.process_wide_unique_spell_ids is False
    assert "error" not in birth_outcome
    assert {"tenant_a", "tenant_b", "born_during_load"} <= set(aether.list_frame_names())


def test_nexus_creating_a_recorded_frame_during_a_load_waits_then_finds_it_restored(
        cache_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Regression (#209, point 1, the same-name case): Nexus's `create_dynamic_frame` of a recorded frame name, made on
    another thread during a load, created the frame and froze its own posture before the load's frames stage, so the
    restored root ran under Nexus's posture (AI-native, rift and caching on) and Nexus added its root to the frame. Its
    `_create_frame` now waits for the load and then refuses the name the load restored; the frame keeps the recorded
    posture and only the restored root.
    """
    checkpoint_id = _record_tenant_world()
    rebooted = _rebooted(checkpoint_id)
    nexus = _enable_nexus()
    aether = Aether()
    paused = PausedLoad(monkeypatch, lambda: rebooted.load_checkpoint(checkpoint_id))

    create, create_outcome = _start(
        lambda: nexus.frame_manager.create_dynamic_frame("tenant_a", root_conduit_name="nexus_root"),
    )
    create.join(1.0)
    frames_during_load = list(aether.list_frame_names())
    outcome = paused.finish()
    create.join(30.0)

    assert frames_during_load == [], "Nexus created the recorded frame inside the load"
    assert outcome["report"]["status"] == "complete"
    error = create_outcome.get("error")
    assert isinstance(error, ValueError)
    assert "already exists" in str(error)
    frame = aether.get_frame("tenant_a")
    posture = frame.frame_configuration
    assert (posture.ai_native_enabled, posture.rift_enabled, posture.system_caching_enabled) == (False, False, False)
    assert sorted(frame._conduit_ids_by_name) == ["root_a"]


def test_a_recorded_frame_posture_the_load_cannot_apply_is_reported(cache_root: pathlib.Path) -> None:
    """
    Contract: when a saved conduit goes into a live frame that holds a frozen posture other than the one that the load
    would give it, the load keeps the live posture, as it always has, and reports it: the shortfall
    `live_frame_posture_kept_recorded_posture_skipped` for that frame.
    """
    formation = _saved_formation_world()
    _reset_world()
    rebooted = _activate_crystallizer()
    aether = Aether()
    frame = aether._create_frame("formation_home")
    live = AethericFrameConfiguration(
        origin_spellbook_id=None, system_state=SystemState.dynamic, ai_native_enabled=False, rift_enabled=True,
        shared_framewide_spellbook_configuration=False,
    )
    live.with_system_caching_enabled(True)
    frame.bind_frame_configuration(live)

    report = rebooted.restore_formation(formation)

    assert report["status"] == "complete"
    assert {
        "kind": "frame", "key": "formation_home", "reason": "live_frame_posture_kept_recorded_posture_skipped",
    } in report["shortfalls"]
    assert frame.frame_configuration.rift_enabled is True


def test_a_failed_load_releases_its_plane_claim(
        cache_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Contract: a load that fails - a per-frame record a process-wide host refuses at `aether_configuration` - ends its
    plane session through `fail`: the birth that waited on it proceeds once it fails, and no scope stays held.
    """
    checkpoint_id = _record_per_frame_world()
    _reset_world()
    _install_regime(True)
    rebooted = _activate_crystallizer()
    rebooted.reload_cached_checkpoint(checkpoint_id)
    aether = Aether()
    paused = PausedLoad(monkeypatch, lambda: rebooted.load_checkpoint(checkpoint_id))

    birth, birth_outcome = _start(lambda: aether._ensure_frame("after_failure"))
    birth.join(1.0)
    birth_waited = birth.is_alive()
    outcome = paused.finish()
    birth.join(30.0)

    assert birth_waited, "the birth did not wait for the load"
    error = outcome.get("error")
    assert isinstance(error, RuntimeError)
    assert any("aether_configuration" in message for message in _messages(error))
    assert "error" not in birth_outcome
    assert "after_failure" in aether.list_frame_names()
    assert aether.aetheric_mediator.describe()["claims"]["scope_count"] == 0


def _saved_formation_world() -> str:
    """Record a formation of one root conduit in frame "formation_home"; return the formation's name."""
    crystallizer = _activate_crystallizer()
    keeper = _tenant("formation_home", "keeper")
    crystallizer.save_formation("plane-claims-formation", conduit_id=keeper._id, description="probe formation")
    return "plane-claims-formation"


def test_a_formation_load_with_a_target_frame_claims_that_frame_only(
        cache_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Contract: `restore_formation(target_frame_name=...)` claims `world` INTENT plus its target frame EXCLUSIVE: another
    thread's create of the target waits and then finds it restored ("already exists"), while a create of an unrelated
    frame proceeds during the load.
    """
    formation = _saved_formation_world()
    _reset_world()
    rebooted = _activate_crystallizer()
    aether = Aether()
    paused = PausedLoad(
        monkeypatch, lambda: rebooted.restore_formation(formation, target_frame_name="formation_target"),
    )

    scopes = dict(aether.aetheric_mediator.describe()["claims"]["scopes"])
    target, target_outcome = _start(lambda: aether._create_frame("formation_target"))
    unrelated, unrelated_outcome = _start(lambda: aether._create_frame("unrelated_frame"))
    unrelated.join(5.0)
    target.join(1.0)
    unrelated_done, target_waited = not unrelated.is_alive(), target.is_alive()
    outcome = paused.finish()
    target.join(30.0)

    assert [mode for _, mode in scopes["frame:formation_target"]] == ["x"]
    assert unrelated_done and "error" not in unrelated_outcome
    assert target_waited, "the create of the formation's target did not wait for the load"
    assert outcome["report"]["status"] == "complete"
    error = target_outcome.get("error")
    assert isinstance(error, ValueError)
    assert "already exists" in str(error)


def test_a_formation_load_without_a_target_claims_the_whole_world(
        cache_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Contract: a formation load with no target frame claims `world` EXCLUSIVE, its family's fallback: another thread's
    birth of any frame waits for it.
    """
    formation = _saved_formation_world()
    _reset_world()
    rebooted = _activate_crystallizer()
    aether = Aether()
    paused = PausedLoad(monkeypatch, lambda: rebooted.restore_formation(formation))

    scopes = dict(aether.aetheric_mediator.describe()["claims"]["scopes"])
    birth, birth_outcome = _start(lambda: aether._create_frame("any_frame"))
    birth.join(1.0)
    birth_waited = birth.is_alive()
    outcome = paused.finish()
    birth.join(30.0)

    assert [mode for _, mode in scopes["world"]] == ["x"]
    assert birth_waited, "a birth did not wait for the untargeted formation load"
    assert outcome["report"]["status"] == "complete"
    assert "error" not in birth_outcome


def test_a_nested_load_on_the_holding_thread_is_refused_and_leaves_the_outer_claim(
        cache_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Contract: a load started on the thread already running one joins that thread's plane session, is refused by the
    LoadGate as before ("already held"), and leaves the outer load's claim in place; the outer load completes.
    """
    checkpoint_id = _record_tenant_world()
    rebooted = _rebooted(checkpoint_id)
    aether = Aether()
    nested: Dict[str, object] = {}

    def nested_load() -> None:
        """On the loading thread, inside the outer load, start the same load again."""
        try:
            rebooted.load_checkpoint(checkpoint_id)
        except RuntimeError as error:
            nested["error"] = error
        nested["scopes_after"] = dict(aether.aetheric_mediator.describe()["claims"]["scopes"])

    paused = PausedLoad(monkeypatch, lambda: rebooted.load_checkpoint(checkpoint_id), on_pause=nested_load)
    outcome = paused.finish()

    assert "already held" in str(nested.get("error"))
    assert [mode for _, mode in nested["scopes_after"]["world"]] == ["x"]
    assert outcome["report"]["status"] == "complete"
    assert aether.aetheric_mediator.describe()["claims"]["scope_count"] == 0
