import types
import uuid
from typing import List

import pytest

from melder.aether.aether import Aether
from melder.aether.conduit import conduit as conduit_module
from melder.aether.conduit.conduit import Conduit
from melder.aether.spellbook import spellbook as spellbook_module
from melder.aether.spellbook.bind.scan import scan_bind
from melder.aether.spellbook.bind.scan import Scan
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.spellbook import Spellbook
from tests._frame_posture_test_support import (
    apply_dynamic_defaults_for_spellbook_configuration,
)


@pytest.fixture(autouse=True)
def reset_aether_singleton_for_unit_scan_bind() -> None:
    """
    Purpose:
        Ensure unit scan_bind tests start with a clean Aether singleton.
    Contract:
        - Resets the Aether singleton before the test runs.
        - Rebinds Spellbook._aether and Conduit._aether to the new instance.
        - Resets the singleton again after the test for isolation.
    Returns:
        None.
    """
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether
    yield
    Aether._reset_singleton_for_tests()
    aether = Aether()
    Spellbook._aether = aether
    Conduit._aether = aether


def _make_spellbook() -> Spellbook:
    """
    Purpose:
        Create a Spellbook with a unique aetheric frame for scan tests.
    Contract:
        Returns a fresh Spellbook instance isolated by frame name.
    Returns:
        Spellbook: A new Spellbook instance.
    """
    frame = f"scan_bind_test_{uuid.uuid4().hex}"
    spellbook = Spellbook(aetheric_frame=frame)
    apply_dynamic_defaults_for_spellbook_configuration(
        spellbook.get_configuration()
    )
    return spellbook


def _make_module(name: str) -> types.ModuleType:
    """
    Purpose:
        Construct a simple module object for scan binding tests.
    Contract:
        Returns a ModuleType with the provided name.
    Args:
        name (str): Module name to assign.
    Returns:
        types.ModuleType: New module instance.
    """
    return types.ModuleType(name)


def test_scan_binds_marked_objects() -> None:
    """
    Purpose:
        Verify scan binds all scan_bind-decorated objects in a module.
    Contract:
        A module with two decorated classes yields two bound spell IDs.
    """
    spellbook = _make_spellbook()
    module = _make_module("scan_bind_mod_a")

    @scan_bind(existence=Existence.unique, permissions="create")
    class First:
        pass

    @scan_bind(existence=Existence.unique, permissions="create")
    class Second:
        pass

    First.__module__ = module.__name__
    Second.__module__ = module.__name__
    module.First = First
    module.Second = Second

    spell_ids = spellbook.scan(module)

    assert len(spell_ids) == 2
    assert len(spellbook.spells) == 2


def test_scan_rejects_reexports() -> None:
    """
    Purpose:
        Ensure scan rejects decorated objects not owned by the scanned module.
    Contract:
        A decorated object with a mismatched __module__ triggers ValueError.
    """
    spellbook = _make_spellbook()
    module = _make_module("scan_bind_mod_b")

    @scan_bind(existence=Existence.unique, permissions="create")
    class Exported:
        pass

    Exported.__module__ = "other_module"
    module.Exported = Exported

    with pytest.raises(ValueError):
        spellbook.scan(module)


def test_scan_bind_requires_explicit_metadata() -> None:
    """
    Purpose:
        Validate that scan_bind enforces explicit existence and permissions.
    Contract:
        Passing None for existence or permissions raises ValueError.
    """
    with pytest.raises(ValueError):
        scan_bind(existence=None, permissions="create")

    with pytest.raises(ValueError):
        scan_bind(existence=Existence.unique, permissions=None)


def test_scan_bind_defaults_profile_to_general() -> None:
    """
    Purpose:
        Verify scan_bind stores the default profile choice.
    Contract:
        - Missing explicit profile stores `general` in the metadata.
    """
    @scan_bind(existence=Existence.unique, permissions="create")
    class Target:
        pass

    metadata = getattr(Target, "__melder_scan_bind__")
    assert metadata.profile == "general"


def test_scan_bind_preserves_explicit_profile_override() -> None:
    """
    Purpose:
        Verify scan_bind stores an explicit profile override.
    Contract:
        - Explicit profile value is preserved in metadata and forwarded.
    """
    @scan_bind(existence=Existence.unique, permissions="create", profile="detailed")
    class Target:
        pass

    metadata = getattr(Target, "__melder_scan_bind__")
    assert metadata.profile == "detailed"


def test_scan_bind_rejects_invalid_hook_shapes() -> None:
    with pytest.raises(TypeError, match="pre_hooks must be a list or tuple of callables."):
        scan_bind(existence=Existence.unique, permissions="create", pre_hooks="bad")

    with pytest.raises(TypeError, match="activation_hooks must contain only callables."):
        scan_bind(
            existence=Existence.unique,
            permissions="create",
            activation_hooks=[object()],
        )

    with pytest.raises(TypeError, match="post_hooks must contain only callables."):
        scan_bind(
            existence=Existence.unique,
            permissions="create",
            post_hooks=[object()],
        )


def test_scan_bind_metadata_to_bind_kwargs_copies_hook_lists() -> None:
    pre_hook = lambda: None
    activation_hook = lambda instance: None
    post_hook = lambda: None

    @scan_bind(
        existence=Existence.unique,
        permissions="create",
        pre_hooks=[pre_hook],
        activation_hooks=[activation_hook],
        post_hooks=[post_hook],
        profile="detailed",
    )
    class Target:
        pass

    metadata = getattr(Target, "__melder_scan_bind__")
    bind_kwargs = metadata.to_bind_kwargs()

    assert bind_kwargs == {
        "pre_hooks": [pre_hook],
        "activation_hooks": [activation_hook],
        "post_hooks": [post_hook],
        "profile": "detailed",
    }
    assert bind_kwargs["pre_hooks"] is not metadata.pre_hooks
    assert bind_kwargs["activation_hooks"] is not metadata.activation_hooks
    assert bind_kwargs["post_hooks"] is not metadata.post_hooks


def test_scan_duplicate_binding_raises() -> None:
    """
    Purpose:
        Ensure duplicate binding keys raise during scan binding.
    Contract:
        Two decorated classes with the same frame/binding raise RuntimeError.
    """
    spellbook = _make_spellbook()
    module = _make_module("scan_bind_mod_dup")

    @scan_bind(
        existence=Existence.unique,
        permissions="create",
        spellframe="dup_frame",
        binding_name="primary",
    )
    class Alpha:
        pass

    @scan_bind(
        existence=Existence.unique,
        permissions="create",
        spellframe="dup_frame",
        binding_name="primary",
    )
    class Beta:
        pass

    Alpha.__module__ = module.__name__
    Beta.__module__ = module.__name__
    module.Alpha = Alpha
    module.Beta = Beta

    with pytest.raises(RuntimeError):
        spellbook.scan(module)


def test_conduit_scan_after_conjure() -> None:
    """
    Purpose:
        Confirm Conduit.scan delegates to Spellbook after conjure.
    Contract:
        Conduit.scan binds decorated objects and returns spell IDs.
    """
    spellbook = _make_spellbook()
    conduit = spellbook.conjure(name="root")
    module = _make_module("scan_bind_mod_conduit")

    @scan_bind(existence=Existence.unique, permissions="create")
    class ConduitSpell:
        pass

    ConduitSpell.__module__ = module.__name__
    module.ConduitSpell = ConduitSpell

    with conduit.transaction("bind"):
        spell_ids = conduit.scan(module)

    assert len(spell_ids) == 1
    assert len(spellbook.spells) == 1


def test_conduit_scan_after_conjure_validates_every_scanned_spell() -> None:
    """
    Purpose:
        Confirm post-conjure conduit scan validates every scanned spell.
    Contract:
        Nested `Spellbook.bind(...)` calls inside one conduit-side scan must not
        discard earlier staged spells from the outer bind transaction.
    """
    spellbook = _make_spellbook()
    conduit = spellbook.conjure(name="root_many")
    module = _make_module("scan_bind_mod_conduit_many")

    @scan_bind(existence=Existence.unique, permissions="create")
    class FirstConduitSpell:
        pass

    @scan_bind(existence=Existence.unique, permissions="create")
    class SecondConduitSpell:
        pass

    FirstConduitSpell.__module__ = module.__name__
    SecondConduitSpell.__module__ = module.__name__
    module.FirstConduitSpell = FirstConduitSpell
    module.SecondConduitSpell = SecondConduitSpell

    with conduit.transaction("bind"):
        spell_ids = conduit.scan(module)

    assert len(spell_ids) == 2
    assert len(spellbook.spells) == 2
    for spell_id in spell_ids:
        spell = conduit.get_spell_by_spell_id(spell_id)
        assert spell is not None
        assert spell.validation_result_phase4 is not None


def test_scan_requires_spellbook_and_module_and_valid_metadata() -> None:
    with pytest.raises(ValueError, match="Scan requires a valid Spellbook instance."):
        Scan(None)

    spellbook = _make_spellbook()
    scanner = Scan(spellbook)

    with pytest.raises(TypeError, match="scan_module requires a Python module object."):
        scanner.scan_module(object())

    module = _make_module("scan_bind_mod_invalid")

    @scan_bind(existence=Existence.unique, permissions="create")
    class Target:
        pass

    Target.__module__ = module.__name__
    module.Target = Target
    setattr(Target, "__melder_scan_bind__", object())

    with pytest.raises(TypeError, match="invalid or corrupted"):
        scanner.scan_module(module)


@pytest.mark.parametrize("fails", [False, True])
@pytest.mark.parametrize("through", ["spellbook", "conduit"])
def test_a_scans_helper_is_cleaned_when_the_scan_ends(
        monkeypatch: pytest.MonkeyPatch, through: str, fails: bool,
) -> None:
    """
    Purpose:
        What a scan builds to do its work ends with the scan, on both ways in and also when it fails
        (GitHub #489). Until then nobody cleaned it.
    Args:
        monkeypatch: Swaps the helper class for one that records itself.
        through: The surface that is called.
        fails: Whether a second target refuses its bind.
    Returns:
        None.
    """
    made: List[Scan] = []

    class _Recorded(Scan):
        """The real helper, which puts itself on the test's list."""

        def __init__(self, spellbook: Spellbook) -> None:
            """
            Build the real helper and record it.

            Args:
                spellbook: The Book it binds into.
            """
            super().__init__(spellbook)
            made.append(self)

    monkeypatch.setattr(spellbook_module, "Scan", _Recorded)
    monkeypatch.setattr(conduit_module, "Scan", _Recorded)

    class First:
        """The target that is bound."""

    class Second:
        """The target that collides with the first one when the scan is to fail."""

    module = _make_module("scan_helper_module")
    targets = (First, Second) if fails else (First,)
    for target in targets:
        target.__module__ = module.__name__
        scan_bind(existence="unique", permissions="create", spellframe="same", binding_name="same")(target)
        setattr(module, target.__name__, target)
    spellbook = _make_spellbook()
    surface = spellbook if through == "spellbook" else spellbook.conjure(dynamic=True, name="scan-helper-root")

    if fails:
        with pytest.raises(RuntimeError):
            surface.scan(module)
    else:
        assert len(surface.scan(module)) == 1

    assert len(made) == 1
    assert made[0].cleaned is True
