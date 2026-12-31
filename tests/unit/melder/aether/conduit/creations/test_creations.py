from unittest.mock import patch

import pytest

from melder.aether.conduit.creations.creations import Creations, ManyDisposalBucket


class Probe:
    """
    Minimal disposable object used to verify cleanup ordering.
    """

    def __init__(self) -> None:
        """
        Initialize one empty call log.
        """
        self.calls: list[str] = []

    def cleanup(self) -> None:
        """
        Record one cleanup call.
        """
        self.calls.append("cleanup")

    def close(self) -> None:
        """
        Record one close call.
        """
        self.calls.append("close")

    def dispose(self) -> None:
        """
        Record one dispose call.
        """
        self.calls.append("dispose")


class ProbeRaises:
    """
    Disposable probe that fails on one configured disposal method.
    """

    def __init__(self, *, method: str, exc: Exception) -> None:
        """
        Configure which disposal method should raise.
        """
        self.calls: list[str] = []
        self._method: str = method
        self._exc: Exception = exc

    def cleanup(self) -> None:
        """
        Record cleanup and optionally raise.
        """
        self.calls.append("cleanup")
        if self._method == "cleanup":
            raise self._exc

    def close(self) -> None:
        """
        Record close and optionally raise.
        """
        self.calls.append("close")
        if self._method == "close":
            raise self._exc

    def dispose(self) -> None:
        """
        Record dispose and optionally raise.
        """
        self.calls.append("dispose")
        if self._method == "dispose":
            raise self._exc


@pytest.fixture()
def creations() -> Creations:
    """
    Build one base scoped creations registry for direct unit checks.
    """
    return Creations(
        owner_conduit_id="conduit-normal",
        id="scope-a",
    )


def _disposable_entry(value: object, *methods: str) -> tuple[object, list[str]]:
    """
    Build one expected disposal metadata tuple.
    """
    return value, list(methods)


def test_init_exposes_owner_and_scope_ids(creations: Creations) -> None:
    """
    Verify base creations exposes the injected owner and scope ids.
    """
    assert creations.owner_conduit_id == "conduit-normal"
    assert creations.id == "scope-a"


def test_add_creation_records_disposal_metadata(creations: Creations) -> None:
    """
    Verify singleton creation registration mirrors disposal metadata.
    """
    obj = object()

    creations.add_creation(
        "spell-1",
        obj,
        has_disposal_methods=True,
        disposal_methods=["cleanup", "close"],
    )

    assert creations.get_creation("spell-1") is obj
    assert creations._disposable_creations["spell-1"] == _disposable_entry(
        obj,
        "cleanup",
        "close",
    )


def test_add_many_creations_records_disposal_metadata(creations: Creations) -> None:
    """
    Verify many-scope registration stores live and disposal entries in order.
    """
    obj = object()

    creations.add_many_creations(
        "spell-many",
        obj,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )

    assert creations._creations["spell-many"] == [obj]
    record = creations._disposable_creations["spell-many"]
    assert isinstance(record, ManyDisposalBucket)
    assert record.entries is creations._creations["spell-many"]
    assert record.methods == ["dispose"]


def test_add_creation_duplicate_key_raises(creations: Creations) -> None:
    """
    Verify singleton registration rejects duplicate keys.
    """
    creations.add_creation("spell-dup", object())

    with pytest.raises(ValueError, match="already exists"):
        creations.add_creation("spell-dup", object())


def test_add_many_creations_non_list_slot_raises(creations: Creations) -> None:
    """
    Verify many registration rejects collisions with singleton slots.
    """
    creations.add_creation("spell-collision", object())

    with pytest.raises(ValueError, match="non-list slot"):
        creations.add_many_creations("spell-collision", object())


def test_extract_unique_returns_scope_and_is_destructive(creations: Creations) -> None:
    """
    Verify unique extraction returns one local payload and removes it.
    """
    obj = object()
    creations.add_creation("spell-1", obj)

    extracted = creations.extract_spell_creations("spell-1")

    assert extracted == [
        {
            "key": "spell-1",
            "scope": "unique",
            "disposable": False,
            "stored": obj,
        }
    ]
    assert creations.extract_spell_creations("spell-1") == []


def test_extract_many_returns_all_entries_in_order(creations: Creations) -> None:
    """
    Verify many extraction preserves insertion order.
    """
    first = object()
    second = object()
    third = object()

    creations.add_many_creations("spell-many", first)
    creations.add_many_creations("spell-many", second)
    creations.add_many_creations("spell-many", third)

    extracted = creations.extract_spell_creations("spell-many")

    assert [entry["stored"] for entry in extracted] == [first, second, third]
    assert {entry["scope"] for entry in extracted} == {"many"}


def test_restore_unique_is_refused_where_many_entries_are(creations: Creations) -> None:
    """
    Verify a unique entry replaces nothing, and the refusal leaves the store as it was (D71).
    """
    first, second = object(), object()
    creations.add_many_creations("spell-x", first)
    creations.add_many_creations("spell-x", second)

    with pytest.raises(RuntimeError, match="has another object already"):
        creations.restore_spell_creations(
            "spell-x",
            [{"scope": "unique", "disposable": False, "stored": object()}],
        )

    assert [entry["stored"] for entry in creations.extract_spell_creations("spell-x")] == [first, second]


def test_restore_many_rebuilds_values_in_order(creations: Creations) -> None:
    """
    Verify restoring many-scope entries preserves payload order.
    """
    first = object()
    second = object()

    creations.restore_spell_creations(
        "spell-many",
        [
            {"scope": "many", "disposable": False, "stored": first},
            {"scope": "many", "disposable": False, "stored": second},
        ],
    )

    extracted = creations.extract_spell_creations("spell-many")

    assert [entry["stored"] for entry in extracted] == [first, second]
    assert {entry["scope"] for entry in extracted} == {"many"}


def test_restore_unknown_scope_raises(creations: Creations) -> None:
    """
    Verify unknown restore payload scopes are rejected.
    """
    with pytest.raises(RuntimeError, match="Unknown creation scope"):
        creations.restore_spell_creations(
            "spell-x",
            [{"scope": "unknown", "disposable": False, "stored": object()}],
        )


def test_clear_all_disposes_unique_and_many(creations: Creations) -> None:
    """
    Verify reusable clear disposes tracked entries and preserves the object.
    """
    unique_obj = Probe()
    many_a = Probe()
    many_b = Probe()

    creations.add_creation(
        "spell-u",
        unique_obj,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )
    creations.add_many_creations(
        "spell-m",
        many_a,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )
    creations.add_many_creations(
        "spell-m",
        many_b,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )

    creations.clear_all()

    assert unique_obj.calls == ["dispose"]
    assert many_a.calls == ["dispose"]
    assert many_b.calls == ["dispose"]
    assert creations._creations == {}
    assert creations._disposable_creations == {}


def test_reset_for_pool_aliases_clear_all(creations: Creations) -> None:
    """
    Verify reset_for_pool uses the same reusable clear semantics.
    """
    obj = Probe()
    creations.add_creation(
        "spell-u",
        obj,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )

    creations.reset_for_pool()

    assert obj.calls == ["dispose"]
    assert creations._creations == {}
    assert creations._disposable_creations == {}


def test_reset_for_pool_skips_disposal_flow_when_no_disposable_entries(
        creations: Creations,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify reset_for_pool clears live state directly when no disposal work exists.
    """
    obj = Probe()
    creations.add_creation(
        "spell-u",
        obj,
        has_disposal_methods=False,
        disposal_methods=None,
    )

    def boom(self: Creations, registry: dict[str, object]) -> list[Exception]:
        del self
        del registry
        raise AssertionError("reset_for_pool should not enter disposal flow.")

    monkeypatch.setattr(Creations, "_dispose_disposable_registry", boom)

    creations.reset_for_pool()

    assert obj.calls == []
    assert creations._creations == {}
    assert creations._disposable_creations == {}


def test_reset_for_pool_unlocked_clears_live_state_without_locking(
        creations: Creations,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify the unlocked managed-exit clear empties live state lock-free.

    Contract:
        - Same observable result as `reset_for_pool()` on the
          no-disposables path: live registry emptied, object untouched.
        - The instance lock is never acquired on that path (the
          thread-confinement contract makes it unnecessary).
    """
    obj = Probe()
    creations.add_creation(
        "spell-u",
        obj,
        has_disposal_methods=False,
        disposal_methods=None,
    )

    class _PoisonLock:
        """Lock stand-in that fails the test if entered."""

        def __enter__(self) -> "_PoisonLock":
            raise AssertionError(
                "reset_for_pool_unlocked must not take the instance lock "
                "on the no-disposables path."
            )

        def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
            return None

    monkeypatch.setattr(creations, "_lock", _PoisonLock())

    creations.reset_for_pool_unlocked()

    assert obj.calls == []
    assert creations._creations == {}
    assert creations._disposable_creations == {}

    # Empty repeat call stays lock-free and is a no-op.
    creations.reset_for_pool_unlocked()
    assert creations._creations == {}


def test_reset_for_pool_unlocked_routes_disposables_through_locked_clear(
        creations: Creations,
) -> None:
    """
    Verify disposal-bearing stores fall back to the fully locked clear.

    Contract:
        - Disposal of user objects is never run lock-free: when disposable
          metadata exists, the unlocked variant delegates to `clear_all()`,
          which detaches under the instance lock and runs disposal methods.
    """
    obj = Probe()
    creations.add_creation(
        "spell-u",
        obj,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )

    creations.reset_for_pool_unlocked()

    assert obj.calls == ["dispose"]
    assert creations._creations == {}
    assert creations._disposable_creations == {}


def test_cleanup_is_idempotent(creations: Creations) -> None:
    """
    Verify cleanup only disposes tracked entries once.
    """
    obj = Probe()
    creations.add_creation(
        "spell-1",
        obj,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )

    creations.cleanup()
    creations.cleanup()

    assert obj.calls == ["dispose"]


def test_cleanup_records_fatal_sequence_error_and_tears_down(
        creations: Creations,
        monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Verify cleanup still tears down fields when disposal aggregation crashes.
    """

    def boom(self: Creations, registry: dict[str, object]) -> list[Exception]:
        del registry
        raise RuntimeError("boom")

    monkeypatch.setattr(Creations, "_dispose_disposable_registry", boom)

    with pytest.raises(ExceptionGroup) as eg:
        creations.cleanup()

    assert len(eg.value.exceptions) == 1
    assert isinstance(eg.value.exceptions[0], RuntimeError)
    assert not hasattr(creations, "_creations")
    assert not hasattr(creations, "_owner_conduit_id")


def test_cleanup_raises_exceptiongroup_when_disposal_fails(
        creations: Creations,
) -> None:
    """
    Verify cleanup aggregates disposal failures after best-effort teardown.
    """
    bad_unique = ProbeRaises(method="dispose", exc=ValueError("u"))
    bad_many = ProbeRaises(method="dispose", exc=ValueError("m"))

    creations.add_creation(
        "spell-u",
        bad_unique,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )
    creations.add_many_creations(
        "spell-m",
        bad_many,
        has_disposal_methods=True,
        disposal_methods=["dispose"],
    )

    with pytest.raises(ExceptionGroup) as eg:
        creations.cleanup()

    assert len(eg.value.exceptions) == 2
    assert all(isinstance(exc, RuntimeError) for exc in eg.value.exceptions)


def test_public_methods_fail_after_cleanup(creations: Creations) -> None:
    """
    Verify post-clean access fails.

    Reads fail through deleted fields. Publication is refused explicitly with
    `RuntimeError` (2026-09-25): builds hold slot guards rather than the store
    lock, so a build can legitimately finish after cleanup and must be told.
    """
    creations.cleanup()

    assert not hasattr(creations, "_creations")
    with pytest.raises(RuntimeError):
        creations.add_creation("spell-x", object())
    with pytest.raises(RuntimeError):
        creations.add_many_creations("spell-x", object())
    with pytest.raises(AttributeError):
        creations.get_creation("spell-x")


def test_attempt_cleanup_missing_method_returns_one_chained_runtimeerror(
        creations: Creations,
) -> None:
    """
    Verify a method that cannot be resolved is one wrapped failure.

    Since 2026-09-27 the helper returns every failure as a list, and each
    wrapped error is chained from the exception the method lookup raised.
    """
    result = creations._attempt_cleanup((object(), ["dispose"]))

    assert len(result) == 1
    assert isinstance(result[0], RuntimeError)
    assert "Failed to dispose object" in str(result[0])
    assert isinstance(result[0].__cause__, AttributeError)


def test_attempt_cleanup_no_methods_returns_no_errors(creations: Creations) -> None:
    """
    Verify empty disposal method lists are treated as no-op (no errors returned).
    """
    probe = Probe()

    assert creations._attempt_cleanup((probe, [])) == []
