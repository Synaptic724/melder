import hashlib
import threading
from types import SimpleNamespace
from typing import Any, Dict, Iterable, Optional

import pytest

from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets import manifest_creation_cache
from melder.aether.conduit.meld.creation_context.creation_context_factory import (
    CreationContextFactory,
)
from melder.aether.spellbook.spell_compiler.structural_snapshot.structural_snapshot import (
    StructuralSnapshot,
)
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbook import Spellbook
from melder.aether.spellbook.spellbook_creation_system import SpellbookCreationSystem


class _StubCachingSystem:
    """Minimal cache utility surface for unit cache-orchestration tests."""

    def __init__(self, payloads: Optional[Dict[str, Any]] = None) -> None:
        self._payloads: Dict[str, Any] = dict(payloads or {})
        self.emit_calls = 0
        self.fail_emit = False
        # A save the operating system refuses: `CachingSystem.emit()` returns False instead of raising.
        self.refuse_emit = False
        # Mirror the envelope's world stamp: "" until a staging records one.
        self.world_stamp = ""

    @property
    def cached_spell_ids(self):  # type: ignore[no-untyped-def]
        return self._payloads.keys()

    def has_spell_payload(self, spell_id: str) -> bool:
        return spell_id in self._payloads

    def get_spell_payload(self, spell_id: str) -> Optional[Any]:
        return self._payloads.get(spell_id)

    def upsert_spell_payload(self, spell_id: str, spell_payload: Any) -> None:
        self._payloads[spell_id] = spell_payload

    def remove_spell_payload(self, spell_id: str) -> bool:
        return self._payloads.pop(spell_id, None) is not None

    def set_world_stamp(self, world_stamp: str) -> bool:
        if self.world_stamp == world_stamp:
            return False
        self.world_stamp = world_stamp
        return True

    def emit(self) -> bool:
        """Mirror `CachingSystem.emit()`: True when written, False when the save is refused."""
        self.emit_calls += 1
        if self.fail_emit:
            raise RuntimeError("emit failed")
        return not self.refuse_emit


class _RecordingSpell:
    """Small spell stub with cache-facing behavior hooks."""

    def __init__(
            self,
            *,
            spell_id: str = "spell-a",
            caching_enabled: bool = True,
            emit_result: bool = True,
    ) -> None:
        """Mirror native cache eligibility and execution fields on a resolvable spell."""
        self.spell_id = spell_id
        self.resolvable = True
        self.spell_name = spell_id
        # The world stamp reads the id, and what the parameters mean from the profile, when there is one (#464).
        self.spell_id = spell_id
        self.profile = None
        # The binding hash the world stamp and the structural key read (`Spell.binding_hash`, S2).
        self.binding_hash = hashlib.sha256(("binding:" + spell_id).encode("utf-8")).hexdigest()
        self._caching_enabled = caching_enabled
        self._dynamic_environment = False
        self._creation_context = object()
        # Mirror the live Spell contract: fast-meld-door invalidation epoch
        # bumped by the cache-rehydration regating chokepoint.
        self._door_epoch = 0
        # Mirror the live Spell contract consumed by the cache-state live-set
        # filter: constructed spells are payload-eligible.
        self.is_existing_creation = False
        self._compiler_artifact = SimpleNamespace(
            _spell_codegen_creation=SimpleNamespace(metadata={})
        )
        self._creation_context_factory = SimpleNamespace(
            _resolve_runtime_gate_for_spell=lambda spell: (None, None)
        )
        self.resolution_complete = False
        self.resolution_required = True
        self.emit_calls = 0
        self._emit_result = emit_result

    def emit_cache(self) -> bool:
        self.emit_calls += 1
        return self._emit_result


def _make_spellbook_stub(
        *,
        live_spell_ids: Iterable[str],
        caching_enabled: bool = True,
        caching_system: Optional[_StubCachingSystem] = None,
) -> Any:
    """Build a Spellbook-shaped stub for cache-state helpers."""
    payload = {
        spell_id: _RecordingSpell(spell_id=spell_id)
        for spell_id in live_spell_ids
    }
    spellbook = SimpleNamespace(
        _lock=threading.RLock(),
        _cache_emit_required=False,
        _spell_id_pool=payload,
        # The world stamp reads the posture and the borrowed ids: none bound here.
        _aetheric_frame_configuration=None,
        _contracted_spells={},
        _system_caching_enabled_in_aether=lambda: caching_enabled,
        _get_or_create_caching_system=lambda conduit_name=None: caching_system,
        _logger=SimpleNamespace(error=lambda *args, **kwargs: None),
    )
    spellbook._emit_cache_file_if_required = lambda: Spellbook._emit_cache_file_if_required(
        spellbook
    )
    return spellbook


def _give_manifest(spell: _RecordingSpell) -> None:
    """Mark the stub's phase-11 creation as manifest-first, as every codegen family is."""
    spell._compiler_artifact._spell_codegen_creation.metadata[
        manifest_creation_cache.MANIFEST_METADATA_KEY
    ] = {}


@pytest.mark.parametrize(
    ("caching_enabled", "is_full_hit", "is_mixed", "expected"),
    [
        (False, False, False, "disabled"),
        (True, True, False, "full_hit"),
        (True, False, True, "mixed"),
        (True, False, False, "full_miss"),
    ],
)
def test_resolve_conjure_cache_path_reports_expected_label(
        caching_enabled: bool,
        is_full_hit: bool,
        is_mixed: bool,
        expected: str,
) -> None:
    """Verify cache-path labels are derived only from the classification flags."""
    assert (
        SpellbookCreationSystem._resolve_conjure_cache_path(
            caching_enabled=caching_enabled,
            is_full_hit=is_full_hit,
            is_mixed=is_mixed,
        )
        == expected
    )


@pytest.mark.parametrize(
    ("caching_enabled", "cached_ids", "stamp", "expected_path", "expected_full_hit", "expected_mixed", "expected_full_miss"),
    [
        (False, (), "live", "disabled", False, False, True),
        (True, ("spell-a", "spell-b"), "live", "full_hit", True, False, False),
        (True, ("spell-a", "spell-b", "stale-spell"), "live", "full_hit", True, False, False),
        (True, ("spell-a",), "live", "mixed", False, True, False),
        (True, (), "live", "full_miss", False, False, True),
        (True, ("stale-spell",), "live", "full_miss", False, False, True),
        # A bundle staged in another world (or never stamped) is never a full hit, however
        # complete its payload set: every payload matched is the mixed path, none the full miss.
        (True, ("spell-a", "spell-b"), "other", "mixed", False, True, False),
        (True, ("spell-a", "spell-b", "stale-spell"), "", "mixed", False, True, False),
        (True, ("spell-a",), "other", "mixed", False, True, False),
        (True, (), "other", "full_miss", False, False, True),
        (True, ("stale-spell",), "", "full_miss", False, False, True),
    ],
)
def test_build_conjure_cache_state_classifies_live_vs_cached_spell_sets(
        monkeypatch: pytest.MonkeyPatch,
        caching_enabled: bool,
        cached_ids: tuple[str, ...],
        stamp: str,
        expected_path: str,
        expected_full_hit: bool,
        expected_mixed: bool,
        expected_full_miss: bool,
) -> None:
    """Verify cache-state classification is driven by live subset coverage and the world stamp."""
    caching_system = _StubCachingSystem({spell_id: {"spell_id": spell_id} for spell_id in cached_ids})
    spellbook = _make_spellbook_stub(
        live_spell_ids=("spell-a", "spell-b"),
        caching_enabled=caching_enabled,
        caching_system=caching_system,
    )
    live_stamp = StructuralSnapshot.world_stamp(spellbook)
    caching_system.world_stamp = live_stamp if stamp == "live" else ("x" * 64 if stamp == "other" else "")

    cache_state = SpellbookCreationSystem._build_conjure_cache_state(
        spellbook=spellbook,
        dynamic=False,
        conduit_name="root",
    )

    assert cache_state["cache_path"] == expected_path
    assert cache_state["is_full_hit"] is expected_full_hit
    assert cache_state["is_mixed"] is expected_mixed
    assert cache_state["is_full_miss"] is expected_full_miss
    assert cache_state["world_stamp"] == (live_stamp if caching_enabled else "")
    assert cache_state["world_matches"] is (caching_enabled and stamp == "live")


@pytest.mark.parametrize("dynamic", [True, False])
def test_build_conjure_cache_state_preserves_runtime_posture(
        dynamic: bool,
) -> None:
    """Verify cache-state includes the dynamic/automatic posture flags."""
    spellbook = _make_spellbook_stub(
        live_spell_ids=("spell-a",),
        caching_enabled=False,
    )

    cache_state = SpellbookCreationSystem._build_conjure_cache_state(
        spellbook=spellbook,
        dynamic=dynamic,
        conduit_name="root",
    )

    assert cache_state["dynamic_mode"] is dynamic
    assert cache_state["automatic_mode"] is (not dynamic)


def test_build_conjure_cache_state_passes_conduit_name_into_cache_system(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify conjure cache classification uses the requested conduit namespace."""
    seen_conduit_names = []
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=("spell-a",),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._get_or_create_caching_system = lambda conduit_name=None: (
        seen_conduit_names.append(conduit_name) or caching_system
    )

    SpellbookCreationSystem._build_conjure_cache_state(
        spellbook=spellbook,
        dynamic=False,
        conduit_name="common",
    )

    assert seen_conduit_names == ["common"]


def test_emit_cache_file_if_required_returns_false_when_not_required() -> None:
    """Verify no file emit happens when no payload was newly staged."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True)
    result = Spellbook._emit_cache_file_if_required(spellbook)
    assert result is False


def test_emit_cache_file_if_required_emits_once_when_required() -> None:
    """Verify one staged operation emits exactly once."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True

    result = Spellbook._emit_cache_file_if_required(spellbook)

    assert result is True
    assert caching_system.emit_calls == 1


def test_emit_cache_file_if_required_clears_emit_required_on_success() -> None:
    """Verify the emit-required flag clears after successful file emission."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True

    Spellbook._emit_cache_file_if_required(spellbook)

    assert spellbook._cache_emit_required is False


def test_emit_cache_file_if_required_restores_emit_required_on_failure() -> None:
    """Verify the emit-required flag is restored when file emission fails."""
    caching_system = _StubCachingSystem()
    caching_system.fail_emit = True
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True

    with pytest.raises(RuntimeError, match="emit failed"):
        Spellbook._emit_cache_file_if_required(spellbook)

    assert spellbook._cache_emit_required is True


def test_emit_cache_file_if_required_returns_false_and_keeps_the_flag_cleared_when_the_save_is_refused() -> None:
    """
    A save the operating system refuses returns False and leaves the emit-required flag cleared.

    Contract (TASK-2026-10-24-cache_file_write_failure_fails_meld, 0.2.8266):
        `CachingSystem.emit()` reports a refused save as False; the Book passes it on and does not restore the
        flag, so the meld that triggered the save returns its object and no later meld retries it. Until 0.2.8266
        the refusal raised out of the meld and the flag came back set.
    """
    caching_system = _StubCachingSystem()
    caching_system.refuse_emit = True
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True

    result = Spellbook._emit_cache_file_if_required(spellbook)

    assert result is False
    assert caching_system.emit_calls == 1
    assert spellbook._cache_emit_required is False


def test_emit_cache_file_if_required_does_not_retry_a_refused_save_until_cache_is_staged_again() -> None:
    """
    After a refused save the next operation boundary does not save again until new cache is staged.

    Contract:
        No retry storm: a lasting refusal (a read-only folder) costs one save per staging, not one per meld.
    """
    caching_system = _StubCachingSystem()
    caching_system.refuse_emit = True
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True
    Spellbook._emit_cache_file_if_required(spellbook)

    second = Spellbook._emit_cache_file_if_required(spellbook)
    spellbook._cache_emit_required = True
    caching_system.refuse_emit = False
    after_new_staging = Spellbook._emit_cache_file_if_required(spellbook)

    assert second is False
    assert after_new_staging is True
    assert caching_system.emit_calls == 2


@pytest.mark.parametrize(
    ("caching_enabled", "emit_result", "expected_emit_calls"),
    [
        (False, True, 0),
        (True, True, 1),
        (True, False, 1),
        (False, False, 0),
    ],
)
def test_stage_cache_after_publish_only_stages_at_publish_time(
        caching_enabled: bool,
        emit_result: bool,
        expected_emit_calls: int,
) -> None:
    """Verify publish-time cache handling never emits a file directly."""
    spell = _RecordingSpell(
        caching_enabled=caching_enabled,
        emit_result=emit_result,
    )
    spell.emit_cache_file = lambda: (_ for _ in ()).throw(AssertionError("should not flush in factory"))

    CreationContextFactory._stage_cache_after_publish(
        spell=spell,
        creation_context=object(),
    )

    assert spell.emit_calls == expected_emit_calls


def test_emit_spell_cache_returns_false_when_spell_cache_disabled(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify disabled spell cache posture short-circuits staging."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True)
    spell = _RecordingSpell(caching_enabled=False)
    spell._spellbook = spellbook

    assert Spellbook._emit_spell_cache(spellbook, spell) is False


def test_emit_spell_cache_raises_for_foreign_spellbook(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify stage requests must come from the owning Spellbook."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True)
    spell = _RecordingSpell()
    spell._spellbook = object()

    with pytest.raises(RuntimeError, match="belong to this Spellbook"):
        Spellbook._emit_spell_cache(spellbook, spell)


def test_emit_spell_cache_returns_false_when_payload_already_exists(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify duplicate spell ids do not restage payloads."""
    caching_system = _StubCachingSystem({"spell-a": {"package": 1}})
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spell = _RecordingSpell(spell_id="spell-a")
    spell._spellbook = spellbook

    assert Spellbook._emit_spell_cache(spellbook, spell) is False


def test_emit_spell_cache_returns_false_when_artifact_is_missing() -> None:
    """Verify cache staging needs a live compiler artifact."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True, caching_system=_StubCachingSystem())
    spell = _RecordingSpell()
    spell._spellbook = spellbook
    spell._compiler_artifact = None

    assert Spellbook._emit_spell_cache(spellbook, spell) is False


def test_emit_spell_cache_returns_false_when_codegen_creation_is_missing() -> None:
    """Verify cache staging requires phase-11 output on the compiler artifact."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True, caching_system=_StubCachingSystem())
    spell = _RecordingSpell()
    spell._spellbook = spellbook
    spell._compiler_artifact = SimpleNamespace(_spell_codegen_creation=None)

    assert Spellbook._emit_spell_cache(spellbook, spell) is False


def test_emit_spell_cache_returns_false_without_a_manifest() -> None:
    """A creation without a manifest has no cache payload (the legacy codec is retired)."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spell = _RecordingSpell()
    spell._spellbook = spellbook

    assert Spellbook._emit_spell_cache(spellbook, spell) is False
    assert caching_system.has_spell_payload(spell.spell_id) is False
    assert spellbook._cache_emit_required is False


def test_emit_spell_cache_returns_false_when_package_build_fails(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify package build failures do not stage broken cache payloads."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spell = _RecordingSpell()
    spell._spellbook = spellbook
    _give_manifest(spell)
    monkeypatch.setattr(
        manifest_creation_cache,
        "build_package",
        lambda spell: (_ for _ in ()).throw(RuntimeError("boom")),
    )

    assert Spellbook._emit_spell_cache(spellbook, spell) is False
    assert caching_system.has_spell_payload(spell.spell_id) is False
    assert spellbook._cache_emit_required is False


def test_emit_spell_cache_stages_payload_and_sets_emit_required(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify successful staging stores the payload and marks emit required."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spell = _RecordingSpell()
    spell._spellbook = spellbook
    _give_manifest(spell)
    monkeypatch.setattr(
        manifest_creation_cache,
        "build_package",
        lambda spell: {"spell_id": spell.spell_id},
    )

    assert Spellbook._emit_spell_cache(spellbook, spell) is True
    assert caching_system.get_spell_payload(spell.spell_id) == {"spell_id": spell.spell_id}
    assert spellbook._cache_emit_required is True


def test_emit_spell_cache_second_call_returns_false_for_same_spell_id(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify duplicate staging attempts are ignored after the first success."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spell = _RecordingSpell()
    spell._spellbook = spellbook
    _give_manifest(spell)
    monkeypatch.setattr(
        manifest_creation_cache,
        "build_package",
        lambda spell: {"spell_id": spell.spell_id},
    )

    assert Spellbook._emit_spell_cache(spellbook, spell) is True
    assert Spellbook._emit_spell_cache(spellbook, spell) is False


def test_emit_spell_cache_file_returns_false_when_spell_cache_disabled() -> None:
    """Verify explicit spell-facing file emit short-circuits when disabled."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True)
    spell = _RecordingSpell(caching_enabled=False)
    spell._spellbook = spellbook

    assert Spellbook._emit_cache_file(spellbook, spell) is False


def test_emit_spell_cache_file_raises_for_foreign_spellbook() -> None:
    """Verify explicit file emit still enforces spell ownership."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True)
    spell = _RecordingSpell()
    spell._spellbook = object()

    with pytest.raises(RuntimeError, match="belong to this Spellbook"):
        Spellbook._emit_cache_file(spellbook, spell)


def test_emit_spell_cache_file_returns_true_when_the_save_is_written() -> None:
    """Verify the explicit file emit reports a written save as True."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True
    spell = _RecordingSpell()
    spell._spellbook = spellbook

    assert Spellbook._emit_cache_file(spellbook, spell) is True
    assert caching_system.emit_calls == 1


def test_emit_spell_cache_file_returns_false_when_the_save_is_refused() -> None:
    """
    The explicit file emit reports a refused save as False instead of raising (D2, 0.2.8266).
    """
    caching_system = _StubCachingSystem()
    caching_system.refuse_emit = True
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True
    spell = _RecordingSpell()
    spell._spellbook = spellbook

    assert Spellbook._emit_cache_file(spellbook, spell) is False
    assert caching_system.emit_calls == 1
    assert spellbook._cache_emit_required is False


def test_spell_emit_cache_file_returns_false_when_the_book_save_is_refused() -> None:
    """
    `Spell.emit_cache_file()`, the public explicit save, returns False for a refused save (D2, 0.2.8266).

    Contract:
        The Spell delegates to its owning Spellbook and returns what the Book returned; until 0.2.8266 a save the
        operating system refused raised its OSError out of this call.
    """
    caching_system = _StubCachingSystem()
    caching_system.refuse_emit = True
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True
    spell = SimpleNamespace(check_cleaned=lambda: None, _caching_enabled=True, _spellbook=spellbook)
    spellbook._emit_cache_file = lambda requesting_spell: Spellbook._emit_cache_file(spellbook, requesting_spell)

    assert Spell.emit_cache_file(spell) is False
    assert caching_system.emit_calls == 1


def test_emit_conduit_cache_file_at_conjure_end_noops_when_disabled() -> None:
    """Verify conjure-end emit does nothing when frame caching is disabled."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=False)
    SpellbookCreationSystem._emit_conduit_cache_file_at_conjure_end(
        spellbook=spellbook,
    )


def test_emit_conduit_cache_file_at_conjure_end_noops_when_not_required() -> None:
    """Verify conjure-end emit does not write without newly staged cache."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )

    SpellbookCreationSystem._emit_conduit_cache_file_at_conjure_end(
        spellbook=spellbook,
    )

    assert caching_system.emit_calls == 0


def test_emit_conduit_cache_file_at_conjure_end_emits_when_required() -> None:
    """Verify conjure-end emit writes once after staged cache."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True

    SpellbookCreationSystem._emit_conduit_cache_file_at_conjure_end(
        spellbook=spellbook,
    )

    assert caching_system.emit_calls == 1


def test_emit_conduit_cache_file_at_conjure_end_swallows_emit_failure() -> None:
    """Verify conjure-end emit logs and continues on file-write failure."""
    caching_system = _StubCachingSystem()
    caching_system.fail_emit = True
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._cache_emit_required = True

    SpellbookCreationSystem._emit_conduit_cache_file_at_conjure_end(
        spellbook=spellbook,
    )

    assert spellbook._cache_emit_required is True


def test_emit_conduit_cache_file_at_conjure_end_leaves_the_flag_cleared_when_the_save_is_refused() -> None:
    """
    A refused end-of-conjure save is no error: conjure logs nothing itself and the flag stays cleared.

    Contract (0.2.8266):
        The cache utility logs the refusal and returns False, so conjure's own error log stays silent and the first
        meld does not retry the save; the staged payloads are saved at the next staging.
    """
    caching_system = _StubCachingSystem()
    caching_system.refuse_emit = True
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    errors: list[tuple[Any, ...]] = []
    spellbook._logger = SimpleNamespace(error=lambda *args, **kwargs: errors.append(args))
    spellbook._cache_emit_required = True

    SpellbookCreationSystem._emit_conduit_cache_file_at_conjure_end(
        spellbook=spellbook,
    )

    assert caching_system.emit_calls == 1
    assert spellbook._cache_emit_required is False
    assert errors == []


@pytest.mark.parametrize(
    ("package_by_spell_id", "expected_complete", "expected_required"),
    [
        ({"spell-a": {"package": 1}}, True, False),
        ({}, False, True),
        ({"spell-a": RuntimeError("bad package")}, False, True),
        ({"spell-b": {"package": 2}}, False, True),
    ],
)
def test_load_cached_creation_contexts_for_conjure_updates_runtime_flags(
        monkeypatch: pytest.MonkeyPatch,
        package_by_spell_id: Dict[str, Any],
        expected_complete: bool,
        expected_required: bool,
) -> None:
    """Verify full-hit cache load marks spells ready only on successful reload."""
    caching_system = _StubCachingSystem(package_by_spell_id)
    spell = _RecordingSpell(spell_id="spell-a")
    spellbook = _make_spellbook_stub(
        live_spell_ids=("spell-a",),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._spell_id_pool = {"spell-a": spell}

    def _load_creation_context(spell_obj: Any, package: Any, publish: bool = True) -> Any:
        if isinstance(package, Exception):
            raise package
        return object()

    monkeypatch.setattr(manifest_creation_cache, "is_manifest_package", lambda payload: True)
    monkeypatch.setattr(
        manifest_creation_cache,
        "load_creation_context_lazy",
        _load_creation_context,
    )

    SpellbookCreationSystem._load_cached_creation_contexts_for_conjure(
        spellbook=spellbook,
        cache_state={
            "caching_system": caching_system,
            "live_spell_ids": {"spell-a"},
        },
    )

    assert spell.resolution_complete is expected_complete
    assert spell.resolution_required is expected_required


def test_load_cached_creation_contexts_for_conjure_skips_missing_spell_objects(
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify full-hit load ignores live spell ids missing from the spell pool."""
    caching_system = _StubCachingSystem({"spell-a": {"package": 1}})
    spellbook = _make_spellbook_stub(
        live_spell_ids=(),
        caching_enabled=True,
        caching_system=caching_system,
    )
    spellbook._spell_id_pool = {}

    load_calls = []
    monkeypatch.setattr(manifest_creation_cache, "is_manifest_package", lambda payload: True)
    monkeypatch.setattr(
        manifest_creation_cache,
        "load_creation_context_lazy",
        lambda spell, package, publish=True: load_calls.append((spell, package)),
    )

    SpellbookCreationSystem._load_cached_creation_contexts_for_conjure(
        spellbook=spellbook,
        cache_state={
            "caching_system": caching_system,
            "live_spell_ids": {"spell-a"},
        },
    )

    assert load_calls == []


def _stage(spellbook: Any, caching_system: _StubCachingSystem, world_stamp: str) -> None:
    """Run the conjure-end staging with no live spells and the given live stamp."""
    SpellbookCreationSystem._stage_spell_payloads_at_conjure_end(
        spellbook=spellbook,
        cache_state={
            "caching_system": caching_system,
            "live_spell_ids": set(),
            "world_stamp": world_stamp,
        },
    )


def test_stage_spell_payloads_records_the_world_stamp_and_flags_the_emit_when_it_changed() -> None:
    """A changed world reaches the disk even when no payload was removed or re-staged."""
    caching_system = _StubCachingSystem()
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True, caching_system=caching_system)

    _stage(spellbook, caching_system, "s" * 64)

    assert caching_system.world_stamp == "s" * 64
    assert spellbook._cache_emit_required is True


def test_stage_spell_payloads_does_not_flag_the_emit_for_an_unchanged_stamp() -> None:
    """Re-staging an unchanged world with nothing to remove writes nothing."""
    caching_system = _StubCachingSystem()
    caching_system.world_stamp = "s" * 64
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True, caching_system=caching_system)

    _stage(spellbook, caching_system, "s" * 64)

    assert caching_system.world_stamp == "s" * 64
    assert spellbook._cache_emit_required is False


def test_stage_spell_payloads_still_flags_the_emit_for_a_pruned_payload() -> None:
    """A stale payload removed under an unchanged stamp is persisted as before."""
    caching_system = _StubCachingSystem({"stale-spell": {"spell_id": "stale-spell"}})
    caching_system.world_stamp = "s" * 64
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=True, caching_system=caching_system)

    _stage(spellbook, caching_system, "s" * 64)

    assert tuple(caching_system.cached_spell_ids) == ()
    assert spellbook._cache_emit_required is True


def test_stage_spell_payloads_noops_without_a_cache_utility() -> None:
    """Caching off: no stamp is read or written."""
    spellbook = _make_spellbook_stub(live_spell_ids=(), caching_enabled=False)

    SpellbookCreationSystem._stage_spell_payloads_at_conjure_end(
        spellbook=spellbook,
        cache_state={"caching_system": None, "live_spell_ids": set(), "world_stamp": "s" * 64},
    )

    assert spellbook._cache_emit_required is False
