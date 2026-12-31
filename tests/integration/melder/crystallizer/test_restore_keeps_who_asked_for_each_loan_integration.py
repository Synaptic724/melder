"""
Integration tests: a load replays each loan with who had asked for it, so it is taken back as before the save (#548).

Before this, a load replayed every loan as made by hand: after it, deleting a cluster or leaving it left the cluster's
loans in place, and taking back a pulled root left its dependencies. The record already names who had asked; a load
now replays that, translating the ids inside it as it translates the id of what is lent.
"""
import gzip
import importlib
import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, cast

import pytest

from melder.aether.aether import Aether
from melder.aether.aether_utility_system import AetherUtilitySystem
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook.configuration.spellbook_configuration import SpellbookConfiguration
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.configuration.crystallizer_configuration import CrystallizerConfiguration
from melder.crystallizer.crystallizer import Crystallizer
from melder.nexus.nexus import Nexus
from tests._frame_posture_test_support import apply_dynamic_defaults_for_spellbook_configuration

_CHANGING_MODULE = '''"""Spells whose code changes between a save and a load."""


class Dep:
    """What Root needs."""{extra}


class Root:
    """A root that needs a Dep."""

    def __init__(self, dep: Dep) -> None:
        """Keep the dep."""
        self.dep = dep{extra}


class Shared:
    """One object for a cluster."""{extra}


class Own:
    """The borrower's own spell."""
'''

_SECOND_MODULE = '''"""Version two of Shared, in a module of its own, so that it keeps Shared's name."""


class Shared:
    """Version two."""

    def marker(self) -> int:
        """Tell the versions apart."""
        return 2
'''


def _reset_world() -> None:
    """Fresh singletons, as a new process would have them."""
    Aether._reset_singleton_for_tests()
    AetherUtilitySystem._reset_singleton_for_tests()
    Nexus._reset_singleton_for_tests()
    Crystallizer._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


@pytest.fixture(autouse=True)
def reset_world_singletons() -> Iterator[None]:
    """Give each test fresh runtime singletons, and leave fresh ones behind."""
    _reset_world()
    yield
    _reset_world()


@pytest.fixture()
def cache_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Route the crystallizer cache into a folder of its own."""
    from melder.crystallizer.asset_management import crystallizer_cache

    root = tmp_path / "__melder_cache__" / "__crystallizer_cache__"
    monkeypatch.setattr(
        crystallizer_cache.CrystallizerCache, "resolve_cache_root_path", staticmethod(lambda: root),
    )
    return root


def _recorder() -> Crystallizer:
    """Switch the crystallizer on with its defaults."""
    configuration = CrystallizerConfiguration().with_defaults()
    configuration.activate()
    crystallizer = Crystallizer()
    crystallizer.activate(configuration)
    return crystallizer


def _dynamic_book() -> Spellbook:
    """Return a book on the default frame in dynamic mode."""
    configuration = SpellbookConfiguration()
    apply_dynamic_defaults_for_spellbook_configuration(configuration)
    configuration.set_property("phase_scheduler_workers_per_spellbook", 1)
    configuration.finalize()
    return Spellbook(configuration=configuration)


class Lending:
    """
    Alpha owns `Dep`, `Root` and `Shared`; beta borrows from it, by hand, with a root, and through a cluster.

    Contract:
        - `alpha.link(beta)`; nothing is borrowed until a method says so.
        - `things` is the module of the spells, written into a folder of the test's own, so that a test can change its
          code between the save and the load.
    """

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
        """
        Write the module, and make the two roots.

        Args:
            tmp_path: The test's folder.
            monkeypatch: Keeps the module importable while the test runs.
            name: The module's name, one for each test.
        """
        self.name: str = f"melder_548_{name}"
        self.path: Path = tmp_path / f"{self.name}.py"
        self.monkeypatch: pytest.MonkeyPatch = monkeypatch
        monkeypatch.syspath_prepend(str(tmp_path))
        (tmp_path / f"{self.name}_second.py").write_text(_SECOND_MODULE, encoding="utf-8")
        things = self._write("")
        _recorder()
        owner_book, borrower_book = _dynamic_book(), _dynamic_book()
        owner_book.bind(spell=things.Dep, existence=Existence.unique, permissions="create")
        self.root_id: str = owner_book.bind(spell=things.Root, existence=Existence.unique, permissions="create")
        self.shared_id: str = owner_book.bind(
            spell=things.Shared, existence=Existence.unique_per_conduit_cluster, permissions="create",
        )
        self.alpha: Conduit = owner_book.conjure(dynamic=True, name="alpha")
        borrower_book.bind(spell=things.Own, existence=Existence.unique, permissions="create")
        self.beta: Conduit = borrower_book.conjure(dynamic=True, name="beta")
        self.alpha.link(self.beta)
        self.things: Any = things

    def _write(self, extra: str) -> Any:
        """
        Write the module with `extra` added to its classes, and import it anew.

        Args:
            extra: Code added to each class body, which changes their spell ids.

        Returns:
            Any: The imported module.
        """
        self.path.write_text(_CHANGING_MODULE.format(extra=extra), encoding="utf-8")
        self.monkeypatch.delitem(sys.modules, self.name, raising=False)
        importlib.invalidate_caches()
        return importlib.import_module(self.name)

    def pull_root(self) -> None:
        """Beta borrows Root, and with it Dep as its dependency."""
        self.beta.add_spell_to_contract(spell_id=self.root_id, conduit=self.alpha, link_dependencies=True)

    def cluster(self) -> None:
        """Alpha and beta make a cluster, which lends Shared to beta."""
        cloud = Aether()._aetheric_frames["default"].conduit_cloud
        cloud.create_cluster("workers")
        cloud.add_conduit_to_cluster(self.alpha, "workers")
        cloud.add_conduit_to_cluster(self.beta, "workers")

    def move_shared_on(self) -> None:
        """Stage version two of Shared, notch to it and let the cluster lend it: version one stays parked at beta."""
        index = self.alpha.get_spell_by_spell_id(self.shared_id).spell_index
        second_version = importlib.import_module(f"{self.name}_second").Shared
        second = self.alpha.bind_inactive(
            spell=second_version, spell_index=index, existence=Existence.unique_per_conduit_cluster,
            permissions="create",
        )
        self.alpha.notch_spell(spell_index=index, spell_id=second)
        Aether()._aetheric_frames["default"].conduit_cloud.refresh_cluster_shares_for_conduit(self.alpha)

    def save_and_load(
            self,
            extra: str = "",
            cache_root: Optional[Path] = None,
            edit: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        """
        Save the world, start afresh, and load it.

        Args:
            extra: Code added to the classes before the load, so that their ids change.
            cache_root: Where the checkpoint is saved; needed to edit it.
            edit: Changes the saved records before the load.
        """
        crystallizer = Crystallizer()
        checkpoint_id = crystallizer.create_checkpoint()
        crystallizer.flush_checkpoint(checkpoint_id)
        if edit is not None:
            path = next(cast(Path, cache_root).rglob(f"{checkpoint_id}.json.gz"))
            saved = json.loads(gzip.decompress(path.read_bytes()))
            edit(saved["captured_payloads"])
            path.write_bytes(gzip.compress(json.dumps(saved).encode("utf-8")))
        self.things = self._write(extra)
        _reset_world()
        rebooted = _recorder()
        rebooted.reload_cached_checkpoint(checkpoint_id)
        report = rebooted.load_checkpoint(checkpoint_id)
        assert report["status"] == "complete"
        cloud = Aether()._aetheric_frames["default"].conduit_cloud
        self.alpha = cloud.get_conduit("alpha")
        self.beta = cloud.get_conduit("beta")

    def held(self) -> List[str]:
        """
        Name what beta holds from alpha, parked copies too, read from the contract.

        Returns:
            List[str]: The class names, sorted, one for each loan.
        """
        contract = self.beta._conduit_ward._find_contract(self.alpha)
        if contract is None:
            return []
        details = contract._get_detail_map(self.alpha._conduit_ward)
        return sorted(cast(Any, self.alpha.get_spell_by_spell_id(spell_id)).spell.__name__ for spell_id in details)

    def delete_cluster(self) -> None:
        """Delete the cluster."""
        Aether()._aetheric_frames["default"].conduit_cloud.delete_cluster("workers")

    def take_root_back(self) -> None:
        """Beta gives back Root, and what came with it."""
        root = next(
            spell_id for spell_id in self.beta._conduit_ward._find_contract(self.alpha)._get_detail_map(
                self.alpha._conduit_ward)
            if self.alpha.get_spell_by_spell_id(spell_id).spell.__name__ == "Root"
        )
        with self.beta.transaction("link", conduits=[self.beta, self.alpha]):
            self.beta.remove_root_from_contracts(root_spell_id=root, conduit=self.alpha)


def test_a_loaded_cluster_loan_is_taken_back_when_the_cluster_is_deleted(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """After a load, deleting the cluster left the member with the cluster's loan."""
    world = Lending(tmp_path, monkeypatch, "deleted")
    world.cluster()
    world.save_and_load()
    assert world.held() == ["Shared"]

    world.delete_cluster()

    assert world.held() == []


def test_a_loaded_cluster_loan_is_taken_back_when_the_member_leaves(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """After a load, leaving the cluster left the member with the cluster's loan."""
    world = Lending(tmp_path, monkeypatch, "leaves")
    world.cluster()
    world.save_and_load()

    Aether()._aetheric_frames["default"].conduit_cloud.remove_conduit_from_cluster(world.beta, "workers")

    assert world.held() == []


def test_a_loaded_dependency_loan_goes_with_its_root(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """After a load, taking back a root left the dependency that came with it."""
    world = Lending(tmp_path, monkeypatch, "root")
    world.pull_root()
    world.save_and_load()
    assert world.held() == ["Dep", "Root"]

    world.take_root_back()

    assert world.held() == []


def test_a_loaded_parked_cluster_loan_stays_the_clusters(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """After a load, a parked version that the cluster had lent came back as made by hand."""
    world = Lending(tmp_path, monkeypatch, "parked")
    world.cluster()
    world.move_shared_on()
    world.save_and_load()
    assert world.held() == ["Shared", "Shared"]

    world.delete_cluster()

    assert world.held() == []


def test_a_loan_held_by_hand_and_through_a_cluster_comes_back_as_both(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """A loan made by hand and lent by a cluster stays by hand when the cluster goes, before and after a load."""
    world = Lending(tmp_path, monkeypatch, "both")
    world.cluster()
    world.beta.add_spell_to_contract(spell_id=world.shared_id, conduit=world.alpha)
    world.save_and_load()

    world.delete_cluster()

    assert world.held() == ["Shared"]


def test_loans_are_taken_back_after_a_load_whose_spell_ids_changed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """The ids inside who had asked for a loan were the saved ones, so nothing took the loan back after a change."""
    world = Lending(tmp_path, monkeypatch, "changed")
    world.pull_root()
    world.cluster()
    saved_root = world.root_id
    changed = '\n\n    def changed(self) -> int:\n        """Change the code."""\n        return 1'
    world.save_and_load(extra=changed)
    loaded = world.beta._conduit_ward._find_contract(world.alpha)._get_detail_map(world.alpha._conduit_ward)
    assert saved_root not in loaded

    world.delete_cluster()
    world.take_root_back()

    assert world.held() == []


def test_a_cluster_mark_whose_conduit_is_not_rebuilt_is_left_out(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """A mark that names a conduit the load doesn't rebuild is not asked for again; the cluster lends on rejoin."""
    world = Lending(tmp_path, monkeypatch, "lost_mark")
    world.cluster()

    def point_elsewhere(payloads: Dict[str, Any]) -> None:
        """Make every cluster mark name a conduit that isn't in the save."""
        for record in payloads["contract"].values():
            for detail in record.get("details_a", []) + record.get("details_b", []):
                detail["sources"] = [
                    source if not source.startswith("cluster:")
                    else "cluster:workers:01AAAAAAAAAAAAAAAAAAAAAAAA:" + source.rsplit(":", 1)[1]
                    for source in detail.get("sources", [])
                ]

    world.save_and_load(cache_root=cache_root, edit=point_elsewhere)

    world.delete_cluster()

    assert world.held() == []


def test_a_save_whose_cluster_marks_name_spell_ids_still_leaves_cleanly(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """
    Before #599 a cluster marked what it lent by itself with the spell id, and followed no index. Such a save loads,
    the cluster's switch lends it too, and deleting the cluster takes it all back.
    """
    world = Lending(tmp_path, monkeypatch, "spell_id_marks")
    world.cluster()
    rewritten: List[str] = []

    def as_saved_before(payloads: Dict[str, Any]) -> None:
        """Write the cluster's marks and links the way a save from before did."""
        for record in payloads["contract"].values():
            for side in ("a", "b"):
                for detail in record.get(f"details_{side}", []):
                    rewritten.extend(source for source in detail.get("sources", []) if source.startswith("cluster:"))
                    detail["sources"] = [
                        source if not source.startswith("cluster:")
                        else f"{source.rsplit(':', 1)[0]}:{detail['spell_id']}"
                        for source in detail.get("sources", [])
                    ]
                record[f"index_details_{side}"] = [
                    entry for entry in record.get(f"index_details_{side}", [])
                    if not all(source.startswith("cluster:") for source in entry.get("sources", []))
                ]
        for record in payloads["cluster"].values():
            record.pop("share_by", None)

    world.save_and_load(cache_root=cache_root, edit=as_saved_before)
    assert rewritten and all(source.endswith(":all") for source in rewritten)
    assert world.held() == ["Shared"]

    world.delete_cluster()

    assert world.held() == []


def test_a_loaded_cluster_mark_names_the_rebuilt_conduit_that_shares(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cache_root: Path,
) -> None:
    """A mark left naming the saved conduit stays behind a later transfer, which takes back by the owner's mark."""
    world = Lending(tmp_path, monkeypatch, "owner_mark")
    world.cluster()
    world.save_and_load()

    details = world.beta._conduit_ward._find_contract(world.alpha)._get_detail_map(world.alpha._conduit_ward)

    # What a cluster shares by itself is lent over its switch on the link, under the switch's mark (#599).
    assert [sorted(detail.sources) for detail in details.values()] == [[f"cluster:workers:{world.alpha.id}:all"]]
