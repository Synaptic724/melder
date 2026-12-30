import inspect
import threading
import math
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Optional, Sequence, Tuple, Union, ClassVar, TypeVar

if TYPE_CHECKING:
    from melder.aether.spellbook.spellbook import Spellbook
    from melder.aether.spellbook.spell_compiler.spell_examiner.profiles.binding_profile import (
        SpellBindingProfile,
    )



# Melder Imports
from melder.aether.spellbook.spell_types.spell_types import SpellType
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
from melder.utilities.general_base.cleanable import Cleanable
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellframe_kind.spellframe_kind import SpellframeKind
from melder.utilities.helpers.general_helpers import SpellInputUtils
from melder._build_assets._bind_guard.bind_guard import INTERNAL_MANIFEST
from melder.utilities.custom_exceptions.internal_registration_error import InternalRegistrationError
from melder.utilities.custom_exceptions.hook_execution_error import HookExecutionError


BindHookSubject = TypeVar("BindHookSubject")
BindLifecycleHooks = tuple[
    tuple[Callable[[Any], object], ...],
    tuple[Callable[[Spell], object], ...],
    tuple[Callable[[Spell], object], ...],
]


def _internal_identity_of(candidate: Any) -> Tuple[str, str]:
    """
    Resolve the `(module, qualname)` identity used for manifest lookup.

    Contract:
        Classes answer for themselves; instances answer through `type(candidate)`,
        so binding an instance of an internal class is refused exactly like
        binding the class. Pure and deterministic - it reads two attributes and
        allocates nothing.

        `getattr` with a default is deliberate here and is NOT the defensive
        introspection the repo bans: `candidate` is arbitrary USER input whose
        attribute contract is not visible to us, which is the documented
        polymorphic/external exception. A target missing either attribute
        degrades to an empty string, which simply misses the manifest instead of
        raising - an unidentifiable object is not a melder internal.

    Args:
        candidate: The class or object being considered for registration.

    Returns:
        Tuple[str, str]: The candidate's module name and qualified name.
    """
    target_cls = candidate if isinstance(candidate, type) else type(candidate)
    module_name = getattr(target_cls, "__module__", "") or ""
    qualified_name = getattr(target_cls, "__qualname__", "") or ""
    return module_name, qualified_name


def assert_allowed(candidate: Any, context: str = "bind") -> None:
    """
    Refuse registration of a Melder-internal class as a spell.

    Purpose:
        The single enforcement seam for the internal-bind policy. `Bind` calls it
        once per registration; nothing else in the runtime consults the manifest.

    Contract:
        Membership is an EXACT `(module, qualname)` match against the generated
        `INTERNAL_MANIFEST` and does NOT walk the MRO. Listing `Cleanable` blocks
        `Cleanable` itself; a user subclass carries its own module and qualname,
        is absent from the manifest, and binds normally. That non-inheritance is
        precisely what allows the blanket "every class in the package is guarded"
        rule to exist without a curated exclusion list, and it is the accepted
        behaviour change from the retired `__melder_internal__` sentinel, which
        was read with `getattr` and therefore inherited.

        Guarding and exporting are ORTHOGONAL: this restricts REGISTRATION, never
        USE. Exported, user-constructible surfaces such as the custom exceptions
        and `ProtocolCrafter` stay importable and callable while being unbindable.

    Threading / Concurrency:
        Lock-free and safe under free-threaded 3.14t. `INTERNAL_MANIFEST` is an
        immutable module-level `frozenset`, so enforcement adds no contention to
        the bind path.

    Args:
        candidate: The class or object being offered for registration.
        context: Call-site label carried into the error message.

    Returns:
        None: Returns normally when the candidate is bindable.

    Raises:
        InternalRegistrationError: When the candidate's identity is present in
            the generated manifest.
    """
    module_name, qualified_name = _internal_identity_of(candidate)
    if (module_name, qualified_name) in INTERNAL_MANIFEST:
        raise InternalRegistrationError(
            f"Registration blocked for Melder internal object "
            f"(type={qualified_name}, module='{module_name}', context='{context}'). "
            f"Melder kernel/control-plane objects cannot be registered as spells."
        )

from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.spell_compiler.spell_examiner.spell_examiner import SpellExaminer
from melder.utilities.helpers.id_builder import IDBuilder
from melder.aether.spellbook.spell_compiler.spell_examiner.profiles.general_profile import (
    SpellGeneralProfile,
)
from melder.aether.spellbook.spell_compiler.spell_examiner.profiles.binding_profile import (
    ClassBindingProfile,
    CallableBindingProfile,
    InstanceBindingProfile,
    OtherBindingProfile,
)
from melder.aether.spellbook.bind.installed_packages import InstalledPackages
from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest


#region Bind

class Bind(Cleanable):
    """
    Spellbook registration gateway for classes, callables, and concrete objects.

    `Bind` is the public control-plane surface that turns an arbitrary binding
    target into a canonical `Spell`. It is where lifecycle scope
    (`Existence`), access policy (`Permissions`), spellframe grouping, and
    the spell's identity (the code digest) first come together.

    The registration pipeline involves:
    1.  **Reflection:** Examining the object using `SpellExaminer` to create a binding profile.
    2.  **Identity:** The `spell_id` is the SHA256 of the object's code (`SpellCodeDigest`); the bind
        call's values become the Spell's binding manifest, hashed apart.
    3.  **Validation:** Enforcing rules regarding naming conventions, existence, and spell type.
    4.  **Registration:** Creating the final `Spell` object, which encapsulates the component
        and its metadata for resolution and dependency injection.

    Contract:
    - `Bind` does not resolve spells; it registers them into one owning
      `Spellbook`.
    - Successful registration always flows through canonical profile
      examination and the code digest (`SpellCodeDigest`) rather than ad hoc ids.
    - One object is one spell: binding it again under any name, existence or
      spellframe gives the same spell_id, which the Spellbook's duplicate-id
      refusals refuse (EPIC-2026-10-18-spell_identity_is_the_code).
    - Decorator-style and direct-call usage share the same binding pipeline.
    - Resolution capability is native per-Spell policy, defaulting to True;
      disabling it does not change naming, lifetime, or ownership rules.
    - Classes and existing objects declared under a Protocol spellframe must
      satisfy its public members, those of its parent Protocols included,
      before Spell creation.
    - Owns the book's registration-hook sequences, distinct from application
      creation hooks. One immutable callback set is retained for each bind.
    - User callbacks execute synchronously outside the construction lock.
      Pre checks receive the input; activation receives the unpublished Spell.
      Spellbook signals post only after its registration work completes.

    Registration:
        MELDER KERNEL - guarded. Invoked through `Spellbook.bind(...)`; users
        call the spellbook, not this class.

    Subsystem Context:
        The registration gateway where lifecycle (`Existence`), access policy
        (`Permissions`), spellframe grouping, and the code digest
        first converge. It produces the `SpellIndex` + `Spell` pair the rest of
        the runtime resolves against.

    System Context:
        DETERMINISTIC IDENTITY is the property everything downstream depends on.
        The `spell_id` is the SHA256 of the object's code - its methods with their
        bodies, inherited code, class-level values and, for an existing object, its
        data - so it is CONTENT-DERIVED and stable across processes and sessions:
        the crystallizer can replay custody by recorded spell id while refusing to
        rehydrate ULIDs, the same object bound in two processes carries the same
        identity, and an edited method is a new version an agent stages and notches.
        The refusals are as load-bearing as the successes. Modules are rejected;
        Protocol targets require explicit `resolvable=False` because they have
        no construction contract. Method and lambda bindings are forced to `Existence.unique`
        because per-scope construction is meaningless for them. Rejecting at
        bind time is what keeps those errors adjacent to the mistake rather than
        surfacing deep inside a later meld.
        Bind is also a RECORDING moment: it is the structural emission point for
        the crystallizer, so custody is born here (gated on
        `activated AND dynamic posture`) rather than being swept up later.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Spellbook registration gateway for classes, callables, and concrete
        objects. Melder kernel machinery: read it to understand the runtime, do not drive it
        directly.
    """
    __slots__ = Cleanable.__slots__ + [
        "_id",
        "_lock",
        "_spellbook",
        "_spell_examiner",
        "_lifecycle_hooks",
        "_spell_code_digest",
    ]
    _EMPTY_HOOKS: ClassVar[BindLifecycleHooks] = ((), (), ())
    _HOOK_NAMES: ClassVar[tuple[str, ...]] = ("bind:pre", "bind:activation", "bind:post")
    # Managed options (Existence.managed_spell_quantity): the idle cap an elastic binding gets when it names
    # none, and the nine option names in signature order (a refusal names the ones the binding supplied). The
    # last five are the elastic pool's retention settings (0.2.8322, GitHub #351), in `_ELASTIC_RETENTION_NAMES`.
    _MANAGED_ELASTIC_DEFAULT_LIMIT: ClassVar[int] = 256
    _ELASTIC_RETENTION_NAMES: ClassVar[tuple[str, ...]] = (
        "managed_spell_baseline_idle",
        "managed_spell_stretch_percent",
        "managed_spell_settle_time_seconds",
        "managed_spell_decay_percent_per_interval",
        "managed_spell_decay_interval_seconds",
    )
    _MANAGED_OPTION_NAMES: ClassVar[tuple[str, ...]] = (
        "managed_spell_mode",
        "managed_spell_limit",
        "managed_spell_timeout_seconds",
        "managed_spell_reset_methods",
    ) + _ELASTIC_RETENTION_NAMES

    def __init__(
            self,
            spellbook: Spellbook,
            *,
            initial_hooks: Optional[BindLifecycleHooks] = None,
            installed_packages: Optional[InstalledPackages] = None,
    ) -> None:
        """
        Initialize the spell registration gateway for one spellbook.

        Args:
            spellbook: Owning spellbook that will receive newly registered
                `Spell` instances.
            initial_hooks: Validated immutable configuration seed, or None for
                empty stages. Captured once; later changes stay Book-local.
            installed_packages: The Aether's answers about installed packages,
                borrowed by this Bind's `SpellCodeDigest` and never cleaned here
                (GitHub #486). None lets the digest make its own.
        Contract:
            - Owns one `SpellExaminer` helper for profile creation and one
              `SpellCodeDigest` for spell_ids (its code-object memo lives as long as Bind).
            - Serializes registration work behind an internal lock.
            - Treats the supplied spellbook as the destination authority for
              all created spell bindings.
            - Owns callback tuple storage, but only borrows the callback objects;
              cleanup releases references without disposing user callbacks.

        Returns:
            None.
        """
        super().__init__()
        self._id: str = IDBuilder.create_id()
        self._spellbook: Spellbook = spellbook
        self._lock = threading.RLock()
        self._spell_examiner: SpellExaminer = SpellExaminer()
        self._spell_code_digest: SpellCodeDigest = SpellCodeDigest(installed_packages)
        self._lifecycle_hooks: BindLifecycleHooks = (
            self._EMPTY_HOOKS if initial_hooks is None else initial_hooks
        )

    def cleanup(self) -> None:
        """
        Cleans up resources held by the Bind instance.

        Bind itself does not own heavy resources beyond its lock, but we keep the
        cleanup pattern consistent with the rest of Melder. Once cleaned, the
        instance becomes inert and should not be reused.

        Contract:
        - Idempotent and lock-guarded.
        - Cleans the owned `SpellExaminer` and `SpellCodeDigest` before dropping references.
        - Releases stored callbacks without invoking their cleanup methods.
          An in-flight bind retains its own immutable callback set until it ends;
          callers must quiesce runtime work before destroying the owning book.
        - Leaves future callers to fail through `check_cleaned()`.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            if self._spell_examiner is not None:
                self._spell_examiner.cleanup()
            self._spell_code_digest.cleanup()
            del self._spellbook
            del self._spell_examiner
            del self._spell_code_digest
            del self._lifecycle_hooks
        del self._lock

    def add_hooks(
            self,
            *,
            pre: Optional[Sequence[Callable[[Any], object]]] = None,
            activation: Optional[Sequence[Callable[[Spell], object]]] = None,
            post: Optional[Sequence[Callable[[Spell], object]]] = None,
    ) -> None:
        """
        Append validated registration callbacks for this book's future binds.

        Contract:
            Validates all supplied stages before changing any. Preserves order
            and repeated registrations; None or an empty sequence adds nothing.
            Replaces the immutable registry under the Bind lock, then asks the
            owning Book to refresh its recording markers before releasing it.
            The Book emission seam takes no Book registry lock.

        Args:
            pre: Synchronous reference checks; reject by raising.
            activation: Callbacks receiving the newly constructed Spell.
            post: Callbacks receiving the completed active or parked binding.

        Returns:
            None. Callback return values do not replace the binding target.

        Raises:
            TypeError: If a supplied item is not callable.
            RuntimeError: If this Bind has been cleaned.
        """
        self.check_cleaned()
        additions: BindLifecycleHooks = (
            () if pre is None else tuple(pre),
            () if activation is None else tuple(activation),
            () if post is None else tuple(post),
        )
        for stage_name, callbacks in zip(self._HOOK_NAMES, additions):
            for callback in callbacks:
                if not callable(callback):
                    raise TypeError(f"{stage_name} hooks must contain only callable objects.")
        if not any(additions):
            return
        with self._lock:
            self.check_cleaned()
            self._lifecycle_hooks = (
                self._lifecycle_hooks[0] + additions[0],
                self._lifecycle_hooks[1] + additions[1],
                self._lifecycle_hooks[2] + additions[2],
            )
            self._spellbook._emit_bind_hook_presence()

    def clear_hooks(self) -> None:
        """
        Release all registered bind callbacks and refresh recorded presence.

        Contract:
            Serializes replacement and emission with registration. Already-running
            binds keep their captured tuple; later binds use the empty registry.
            Does not clean user callback objects. Clearing an empty registry is
            a no-op, including for the recording journal.

        Returns:
            None.

        Raises:
            RuntimeError: If this Bind has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            if not any(self._lifecycle_hooks):
                return
            self._lifecycle_hooks = self._EMPTY_HOOKS
            self._spellbook._emit_bind_hook_presence()

    def capture_hooks(self) -> BindLifecycleHooks:
        """
        Retain one immutable callback set for a complete binding operation.

        Contract:
            Returns the current tuple reference without copying its contents.
            Atomic tuple replacement keeps all three stages from one registration
            state, even if callbacks or other threads add/clear hooks mid-bind.
            This retention is required for operation consistency, not a defensive
            copy of an owned mutable registry.

        Returns:
            BindLifecycleHooks: Ordered pre, activation and post tuples.

        Raises:
            RuntimeError: If this Bind has been cleaned.
        """
        self.check_cleaned()
        return self._lifecycle_hooks

    def get_hook_names(self) -> tuple[str, ...]:
        """
        Describe nonempty registration stages using value-only record markers.

        Returns:
            tuple[str, ...]: Stage names in pre/activation/post order. Callback
            functions and their identities never enter the persistence payload.

        Raises:
            RuntimeError: If this Bind has been cleaned.
        """
        return tuple(
            name for name, callbacks in zip(self._HOOK_NAMES, self.capture_hooks()) if callbacks
        )

    @staticmethod
    def execute_post_hooks(spell: Spell, hooks: BindLifecycleHooks) -> None:
        """
        Notify the captured post stage after Book registration has completed.

        Args:
            spell: The actual active or parked Spell after normal publication.
            hooks: The callback set retained at this bind's entry.

        Contract:
            Runs outside Bind's construction lock. This is a registration
            notification, not an outer-transaction commit notification; failures
            do not undo published state or arbitrary external callback effects.

        Returns:
            None.

        Raises:
            HookExecutionError: A callback failed; later callbacks are skipped.
        """
        if hooks[2]:
            Bind._execute_bind_hooks(hooks[2], spell, "post_bind")

    @staticmethod
    def _execute_bind_hooks(
            hooks: Sequence[Callable[[BindHookSubject], object]],
            subject: BindHookSubject,
            phase: str,
    ) -> None:
        """
        Invoke one ordered synchronous stage with its unchanged subject.

        Args:
            hooks: Captured callbacks for this stage.
            subject: Original reference or actual Spell, according to the stage.
            phase: Stable phase name used by HookExecutionError.

        Returns:
            None. Return values are ignored; a check rejects by raising.

        Raises:
            HookExecutionError: Wraps and chains the first ordinary callback
                exception, preserving its name and phase. Later callbacks stop.
        """
        for hook in hooks:
            try:
                hook(subject)
            except Exception as error:
                # Callbacks are external callables; __name__ is not contractual.
                hook_name = getattr(hook, "__name__", repr(hook))
                raise HookExecutionError(phase, hook_name, error) from error

    @staticmethod
    def _cleanup_unpublished_spell(spell: Spell, spell_index: SpellIndex) -> None:
        """
        Retire a newly constructed Spell after failure before publication.

        Args:
            spell: Unpublished allocation owned by the failing bind operation.
            spell_index: Its newly allocated index, never an existing target index.

        Contract:
            Selects the existing local Spell teardown path; public Book removal
            requires a registered Spell and must not run here. Cleans the owned
            index even if Spell cleanup fails. Supplied application objects are
            references only and are never disposed by this teardown.

        Returns:
            None.
        """
        spell._spellbook_cleanup = True
        try:
            spell.cleanup()
        finally:
            spell_index.cleanup()

    def bind(
            self,
            permissions: Permissions,
            existence: Existence,
            *,
            aetheric_frame: str,
            spell: Any = None,
            spellframe: Any = None,
            binding_name: Optional[str] = None,
            configured_disposal_method_names: Optional[Sequence[str]] = None,
            profile: str = "general",
            disposal_method_names: Optional[Sequence[str]] = None,
            enforce_priority_disposal_methods: bool = False,
            resolvable: bool = True,
            managed_spell_mode: Optional[Union[ManagedSpellMode, str]] = None,
            managed_spell_limit: Optional[int] = None,
            managed_spell_timeout_seconds: Optional[float] = None,
            managed_spell_reset_methods: Optional[Sequence[str]] = None,
            managed_spell_baseline_idle: Optional[int] = None,
            managed_spell_stretch_percent: Optional[int] = None,
            managed_spell_settle_time_seconds: Optional[float] = None,
            managed_spell_decay_percent_per_interval: Optional[int] = None,
            managed_spell_decay_interval_seconds: Optional[float] = None,
            _lifecycle_hooks: Optional[BindLifecycleHooks] = None,
            **kwargs: Any,
    ) -> Union[Spell, Any]:
        """
        Register a class, function, or existing object as a `Spell`.

        This method supports two usage patterns:
        1. **Direct Call:** `bind(permissions, spell=MyClass, ...)`
        2. **Decorator:** `@Bind.bind(permissions, ...)` applied to a class or function.

        In both modes, the same binding pipeline is used: examine the target,
        digest its code into the spell_id, validate spellframe / existence rules,
        and register the canonical `Spell` into the owning spellbook.

        Args:
            permissions (Permissions): The access level for this spell (e.g., read, create, block).
            aetheric_frame (str): The Aetheric Frame (logical container) this spell belongs to.
            spell (Any, optional): The class, function, or existing object to bind. Required for direct usage.
            spellframe (Optional[Any]): The category half of the address: a string label, or a
                `typing.Protocol` that is both a label and a contract the spell is checked against.
                Anything else (a concrete class, an instance) is refused with TypeError.
            binding_name (Optional[str]): A specific key used to distinguish this spell among others in its frame.
            profile (str): Spell profile family to attach to the final Spell.
            existence (Existence): The lifecycle scope for this spell (default is `Existence.unique`).
            configured_disposal_method_names (Optional[Sequence[str]]): Ordered book-level disposal candidates.
            disposal_method_names (Optional[Sequence[str]]): Ordered candidates specific to this binding.
            enforce_priority_disposal_methods (bool): Place the matching book block first when
                True, last when False (default). Book order owns shared names in both modes.
            resolvable (bool): Native resolution capability for this Spell version.
                False permits descriptive Protocol targets; it does not relax other binding rules.
            managed_spell_mode (Optional[Union[ManagedSpellMode, str]]): Pool policy of an
                `Existence.managed_spell_quantity` binding - a member or its name; None means elastic.
            managed_spell_limit (Optional[int]): Elastic: the most idle objects kept (default 256).
                limited_quantity and queue: the most objects alive at once (required).
            managed_spell_timeout_seconds (Optional[float]): How long a queue lease waits for a
                release (queue only, required there).
            managed_spell_reset_methods (Optional[Sequence[str]]): Names of zero-argument methods of
                the class run, in order, on every release.
            managed_spell_baseline_idle (Optional[int]): Elastic only: idle objects the pool always
                keeps, 0 to the limit; None keeps min(20, limit) (0.2.8322, GitHub #351).
            managed_spell_stretch_percent (Optional[int]): Elastic only: headroom, in percent of the
                idle count, added when the pool stretches under pressure; None keeps 0.
            managed_spell_settle_time_seconds (Optional[float]): Elastic only: how long after the last
                miss the pool counts as under pressure; None keeps 1800.
            managed_spell_decay_percent_per_interval (Optional[int]): Elastic only: percent of the
                stretched target removed per decay step, 0 to 100; None keeps 10.
            managed_spell_decay_interval_seconds (Optional[float]): Elastic only: seconds between decay
                steps once settled, > 0; None keeps 600. All nine managed options must stay None on any
                other existence; `_normalize_managed_options` states every rule.
            _lifecycle_hooks: Internal Book-captured callback set, retained through
                its later post stage. None captures the current registry when the
                actual target is supplied, including deferred decorator calls.
        Contract:
            - When `spell` is omitted, returns a decorator that will bind the
              later target with the supplied policy and lifecycle settings.
            - When `spell` is supplied directly, runs the full binding pipeline
              immediately and returns the created `Spell`.
            - Decorator and direct-call modes are semantically equivalent once
              the target object is known.
            - A Protocol spellframe checks its public members, those of its
              parent Protocols included, on a class or supplied existing
              object. Callable bindings retain their separate factory/handler
              contract.
            - Matching book names form one ordered block, including names also supplied
              explicitly. Spell-only names keep their order before or after that block.
              Each matching name is retained once.
              An empty spell-specific group does not disable configured book candidates.

        Returns:
            Union[Spell, Any]:
                - If used without a target, returns a decorator that produces a Spell.
                - If used as a direct call, returns the newly created `Spell` instance.

        Raises:
            TypeError: If a class or supplied existing object lacks a member
                that the Protocol or one of its parents asks for, or exposes a non-callable
                value where that Protocol requires a callable, or resolvable is not a bool,
                or `spellframe` is neither None, a string nor a Protocol class, or a managed
                option has the wrong type or targets a non-class.
            ValueError: If a managed option is malformed or set on another existence.
        """
        self.check_cleaned()
        if spell is None:
            # Decorator usage
            def decorator(obj: Any) -> Spell:
                """
                Bind the target object with the specified policy and lifecycle settings.
                """

                return self._bind_logic(
                    obj,
                    spellframe,
                    binding_name,
                    existence,
                    permissions,
                    aetheric_frame,
                    configured_disposal_method_names,
                    profile,
                    disposal_method_names=disposal_method_names,
                    enforce_priority_disposal_methods=enforce_priority_disposal_methods,
                    resolvable=resolvable,
                    managed_spell_mode=managed_spell_mode,
                    managed_spell_limit=managed_spell_limit,
                    managed_spell_timeout_seconds=managed_spell_timeout_seconds,
                    managed_spell_reset_methods=managed_spell_reset_methods,
                    managed_spell_baseline_idle=managed_spell_baseline_idle,
                    managed_spell_stretch_percent=managed_spell_stretch_percent,
                    managed_spell_settle_time_seconds=managed_spell_settle_time_seconds,
                    managed_spell_decay_percent_per_interval=managed_spell_decay_percent_per_interval,
                    managed_spell_decay_interval_seconds=managed_spell_decay_interval_seconds,
                    _lifecycle_hooks=_lifecycle_hooks,
                    **kwargs,
                )

            return decorator
        else:
            # Direct usage
            return self._bind_logic(
                spell,
                spellframe,
                binding_name,
                existence,
                permissions,
                aetheric_frame,
                configured_disposal_method_names,
                profile,
                disposal_method_names=disposal_method_names,
                enforce_priority_disposal_methods=enforce_priority_disposal_methods,
                resolvable=resolvable,
                managed_spell_mode=managed_spell_mode,
                managed_spell_limit=managed_spell_limit,
                managed_spell_timeout_seconds=managed_spell_timeout_seconds,
                managed_spell_reset_methods=managed_spell_reset_methods,
                managed_spell_baseline_idle=managed_spell_baseline_idle,
                managed_spell_stretch_percent=managed_spell_stretch_percent,
                managed_spell_settle_time_seconds=managed_spell_settle_time_seconds,
                managed_spell_decay_percent_per_interval=managed_spell_decay_percent_per_interval,
                managed_spell_decay_interval_seconds=managed_spell_decay_interval_seconds,
                _lifecycle_hooks=_lifecycle_hooks,
                **kwargs,
            )

    def _bind_logic(
            self,
            spell: Any,
            spellframe: Optional[Any],
            binding_name: Optional[str],
            existence: Existence,
            permissions: Permissions,
            aetheric_frame: str,
            configured_disposal_method_names: Optional[Sequence[str]] = None,
            profile: str = "general",
            disposal_method_names: Optional[Sequence[str]] = None,
            enforce_priority_disposal_methods: bool = False,
            resolvable: bool = True,
            managed_spell_mode: Optional[Union[ManagedSpellMode, str]] = None,
            managed_spell_limit: Optional[int] = None,
            managed_spell_timeout_seconds: Optional[float] = None,
            managed_spell_reset_methods: Optional[Sequence[str]] = None,
            managed_spell_baseline_idle: Optional[int] = None,
            managed_spell_stretch_percent: Optional[int] = None,
            managed_spell_settle_time_seconds: Optional[float] = None,
            managed_spell_decay_percent_per_interval: Optional[int] = None,
            managed_spell_decay_interval_seconds: Optional[float] = None,
            _lifecycle_hooks: Optional[BindLifecycleHooks] = None,
            **kwargs: Any,
    ) -> Spell:
        """
        Internal logic for processing the binding of a spell object.

        This method performs the full binding pipeline:
        * Validates existence and method/lambda constraints.
        * Enforces Protocol/Spellframe semantics:
          - Protocol targets require explicit resolvable=False.
          - A spellframe is a string category or a Protocol contract; its kind
            is recorded on the Spell. Any other object is refused (TypeError).
          - Class-based and existing-object spells bound under a Protocol
            spellframe must satisfy its public members, those of its parent
            Protocols included (0.2.8363, GitHub #461).
            Existing objects are checked on the supplied value, not its class.
          - Method/lambda spells may also be grouped under Protocol or string
            spellframes (factory / handler semantics), but are not structurally
            validated against the Protocol.
        * Computes the spell_id - the SHA256 of the target's code (`SpellCodeDigest`), nothing
          from this call - and the SpellIndex from it. The index keeps this call's binding - the
          spellframe's kind and the address it gives (`SpellIndex.for_binding`) - and admits only
          versions bound the same way (2026-10-25,
          STORY-2026-10-17-notch_moves_signature_by_incoming_key_only).
        * Resolves disposal names once in group priority order and passes that list to Spell
          without another conversion; it enters the Spell's binding manifest, not the spell_id.
        * Validates and normalizes the nine managed options once
          (`_normalize_managed_options`), after the profile; the Spell keeps them. They are
          settings of the one spell, not its identity (owner ruling 2026-10-17): the spell_id
          never reads them, and they are part of the binding manifest.
        * Determines the canonical SpellType.
        * Constructs the final `Spell` instance.
        * Replaces the initial raw binding artifact with the combined
          spell-facing general profile once the `Spell` exists.

        Args:
            spell (Any): The class, function, or existing object to bind.
            spellframe (Optional[Any]): A string category label or a Protocol contract;
                None binds bare. Any other object is refused.
            binding_name (Optional[str]): A specific key used to distinguish this spell.
            profile (str): Spell profile family to attach after Spell creation.
            existence (Existence): The lifecycle scope for this spell.
            permissions (Permissions): The access level for this spell.
            aetheric_frame (str): The Aetheric Frame this spell belongs to.
            configured_disposal_method_names (Optional[Sequence[str]]): Ordered book candidates.
            disposal_method_names (Optional[Sequence[str]]): Ordered per-spell candidates.
            enforce_priority_disposal_methods (bool): Book block first when True, last otherwise.
            resolvable (bool): Immutable resolution capability, validated before target reflection.
            managed_spell_mode (Optional[Union[ManagedSpellMode, str]]): Managed pool policy, or None.
            managed_spell_limit (Optional[int]): Managed idle cap (elastic) or alive limit, or None.
            managed_spell_timeout_seconds (Optional[float]): Queue wait in seconds, or None.
            managed_spell_reset_methods (Optional[Sequence[str]]): Reset method names, or None.
            managed_spell_baseline_idle (Optional[int]): Elastic idle floor, or None.
            managed_spell_stretch_percent (Optional[int]): Elastic stretch headroom percent, or None.
            managed_spell_settle_time_seconds (Optional[float]): Elastic pressure window, or None.
            managed_spell_decay_percent_per_interval (Optional[int]): Elastic decay percent, or None.
            managed_spell_decay_interval_seconds (Optional[float]): Elastic decay interval, or None.
            _lifecycle_hooks: Optional callback set captured by Book for this operation.

        Hook contract:
            Pre receives the original reference before reflection. Activation
            receives the actual Spell immediately after construction and before
            profile completion. Both run outside the construction lock. Activation
            or profile failure retires the unpublished Spell and its fresh index.
            They never change the spell_id rule, and callback returns are ignored.

        Disposal contract:
            Retain declared profile methods and requested inherited callables,
            respecting the first class declaration in Python's MRO. Non-callable
            shadows and hidden dunders remain excluded; descriptors are not invoked
            during matching. The shallow profile does not expand. Missing names and
            non-class profiles contribute nothing. Book names
            own overlaps in both modes and keep their configured order. Spell-only
            names keep their supplied order, before or after the book block. Each
            matching name appears once in the single result list.
            The result is established before identity and registration; no method
            lookup, invocation, or policy recheck is added to the resolution path.

        Returns:
            Spell: The newly created and configured Spell instance.

        Raises:
            TypeError:
                - If resolvable is not a bool, or a Protocol target is resolvable.
                - If `spellframe` is neither None, a string nor a Protocol class.
                - If a class or existing object under a Protocol spellframe
                  lacks a public member of it or of a parent Protocol.
                - If a managed binding targets a non-class, or a managed option
                  has the wrong type.
            ValueError:
                - If the binding is otherwise invalid (existence errors, lambda
                  without name, etc.).
                - If a managed option is malformed, or set on another existence.
            HookExecutionError: A pre-bind or bind-activation callback failed.
        """
        hooks = self.capture_hooks() if _lifecycle_hooks is None else _lifecycle_hooks
        if hooks[0]:
            self._execute_bind_hooks(hooks[0], spell, "pre_bind")
        with self._lock:
            self.check_cleaned()
            Bind._validate_resolvable(resolvable)
            # 0. Block registration of Melder internal objects/classes.
            assert_allowed(spell, context="bind")
            # 0.1 Reject modules outright.
            if inspect.ismodule(spell):
                raise TypeError(
                    f"Cannot bind module '{spell.__name__}'. Provide a class/function/object instead."
                )

            # ------------------------------------------------------------------
            # 1. Reject Protocols as resolvable spells
            # ------------------------------------------------------------------
            # Protocols define *interfaces*, not constructible implementations.
            # A Protocol may be a spellframe or an explicitly non-resolvable
            # definition; it cannot be a concrete provider.
            if resolvable and Bind._is_protocol_type(spell):
                raise TypeError(
                    f"Cannot bind Protocol '{spell.__name__}' as a concrete spell. "
                    f"Use it as a spellframe (DI contract), or pass resolvable=False "
                    f"to register a non-resolvable definition."
                )

            # ------------------------------------------------------------------
            # 1.5 Classify the spellframe: category, contract, bare - or refused
            # ------------------------------------------------------------------
            # Owner ruling 2026-10-03: a spellframe is a label; a Protocol frame
            # is a label and a contract; a concrete class is not a spellframe.
            # The kind is recorded on the Spell so Phase 3 reads it instead of
            # inferring a meaning from the frame's name.
            spellframe_kind, implemented_protocols = Bind._classify_spellframe(spellframe)

            # ------------------------------------------------------------------
            # 2. Build the binding profile; the spell_id is the target's code
            # ------------------------------------------------------------------
            provisional_general_profile = self._spell_examiner.create_profile(
                spell,
                profile,
            )
            if not isinstance(provisional_general_profile, SpellGeneralProfile):
                raise TypeError(
                    "General profile creation must return SpellGeneralProfile."
                )
            binding_profile: SpellBindingProfile = provisional_general_profile.binding_profile
            spell_name = getattr(spell, "__name__", type(spell).__name__)
            resolved_disposal_method_names: list[str] = []
            if isinstance(binding_profile, ClassBindingProfile):
                # Establish book ownership of overlaps before placing spell-only names.
                if configured_disposal_method_names is not None:
                    for method_name in configured_disposal_method_names:
                        if (
                                Bind._matches_disposal_method(binding_profile, method_name)
                                and method_name not in resolved_disposal_method_names
                        ):
                            resolved_disposal_method_names.append(method_name)
                spell_position = len(resolved_disposal_method_names) if enforce_priority_disposal_methods else 0
                if disposal_method_names is not None:
                    for method_name in disposal_method_names:
                        if (
                                Bind._matches_disposal_method(binding_profile, method_name)
                                and method_name not in resolved_disposal_method_names
                        ):
                            resolved_disposal_method_names.insert(spell_position, method_name)
                            spell_position += 1
            # Managed options (Existence.managed_spell_quantity): validated and normalized here, once,
            # and kept by the Spell. They are settings, not identity: the spell_id below never reads them
            # (owner ruling 2026-10-17); they are part of the Spell's binding manifest. Any other existence
            # must leave all nine unset. Refusals happen before a Spell or index exists.
            (
                normalized_managed_mode,
                normalized_managed_limit,
                normalized_managed_timeout,
                normalized_managed_reset_methods,
                normalized_elastic_retention,
            ) = Bind._normalize_managed_options(
                spell,
                binding_profile,
                str(spell_name),
                existence,
                managed_spell_mode,
                managed_spell_limit,
                managed_spell_timeout_seconds,
                managed_spell_reset_methods,
                (
                    managed_spell_baseline_idle,
                    managed_spell_stretch_percent,
                    managed_spell_settle_time_seconds,
                    managed_spell_decay_percent_per_interval,
                    managed_spell_decay_interval_seconds,
                ),
            )
            # The spell_id is the SHA256 of the target's code - methods with their bodies, inherited code,
            # class-level values, an existing object's data - and of nothing from this bind call
            # (EPIC-2026-10-18-spell_identity_is_the_code). The call's values become the Spell's binding
            # manifest, hashed apart, so one object is one spell: the duplicate-id refusals downstream
            # refuse a second registration of it.
            spell_id: str = self._spell_code_digest.spell_id(spell)
            # Check if this should be treated as an "existing creation"
            is_instance = isinstance(
                binding_profile, (InstanceBindingProfile, OtherBindingProfile)
            )

            # ------------------------------------------------------------------
            # 3. Generic binding validation (existence + callable rules)
            # ------------------------------------------------------------------
            Bind._validate_binding(binding_profile, binding_name, existence)

            # ------------------------------------------------------------------
            # 4. Protocol spellframe semantics
            # ------------------------------------------------------------------
            # If the caller provided a Protocol as the spellframe (kind `contract`):
            #   * For classes and existing objects: check the actual target's
            #     members, including instance-only or shadowed implementations.
            #   * For callable spells: allow binding (factory/handler semantics),
            #     but do not run structural checks (no meaningful attribute set).
            if spellframe_kind is SpellframeKind.contract:
                if isinstance(binding_profile, ClassBindingProfile) or is_instance:
                    ok, missing_members = Bind._structurally_implements_protocol(
                        spell, spellframe
                    )
                    if not ok:
                        missing_str = ", ".join(sorted(missing_members))
                        target_kind = "Existing object" if is_instance else "Class"
                        raise TypeError(
                            f"{target_kind} '{spell_name}' does not structurally implement "
                            f"Protocol '{spellframe.__name__}'. "
                            f"Missing members: {missing_str}"
                        )
                # For CallableBindingProfile (functions/lambdas), we accept the
                # Protocol spellframe as a callable contract / grouping key without
                # structural validation at this stage.

            # ------------------------------------------------------------------
            # 5. Determine the spell type (enum classification)
            # ------------------------------------------------------------------
            spell_type = Bind._determine_spell_type(
                binding_profile=binding_profile,
                name=binding_name,
                spellframe=spellframe,
            )

            # ------------------------------------------------------------------
            # 6. Construct the Spell object
            # ------------------------------------------------------------------
            # The index is made only here, after every check that can refuse the bind, and it is ended when
            # `Spell` itself refuses (0.2.8371, GitHub #500).
            # The index keeps the binding of its first version - this one: the kind of spellframe and the
            # address it gives - and every later version of it must be bound the same way
            # (`SpellIndex.check_admits`, run before a version is staged or moved onto it).
            spell_index = SpellIndex.for_binding(
                spell_id,
                spellframe=spellframe,
                spell_name=str(spell_name),
                binding_name=binding_name,
            )
            constructed = False
            try:
                new_spell = Spell(
                    spell=spell,
                    spell_index=spell_index,
                    spellframe=spellframe,
                    binding_name=binding_name,
                    spell_name=str(spell_name),
                    existence=existence,
                    spell_type=spell_type,
                    profile=provisional_general_profile,
                    spell_id=spell_id,
                    permissions=permissions,
                    aetheric_frame=aetheric_frame,
                    existing_object=spell if is_instance else None,
                    spellbook=self._spellbook,
                    disposal_method_names=resolved_disposal_method_names,
                    resolvable=resolvable,
                    spellframe_kind=spellframe_kind,
                    implemented_protocols=implemented_protocols,
                    managed_spell_mode=normalized_managed_mode,
                    managed_spell_limit=normalized_managed_limit,
                    managed_spell_timeout_seconds=normalized_managed_timeout,
                    managed_spell_reset_methods=normalized_managed_reset_methods,
                    managed_spell_baseline_idle=normalized_elastic_retention[0],
                    managed_spell_stretch_percent=normalized_elastic_retention[1],
                    managed_spell_settle_time_seconds=normalized_elastic_retention[2],
                    managed_spell_decay_percent_per_interval=normalized_elastic_retention[3],
                    managed_spell_decay_interval_seconds=normalized_elastic_retention[4],
                    # Owner ruling 2026-07-19: leftover bind kwargs flow into
                    # Spell's OWN kwargs channel (Spell.__init__ stores them as
                    # spell.metadata). Native params stay sovereign: a colliding
                    # key fails loudly from Spell's signature.
                    **kwargs,
                )
                spell_index.remember_classes_of(spell, implemented_protocols)
                constructed = True
            finally:
                if not constructed:
                    spell_index.cleanup()

        # User callbacks may register hooks or bind recursively; do not hold the
        # construction lock while calling them. The captured tuples stay stable.
        completed = False
        try:
            if hooks[1]:
                self._execute_bind_hooks(hooks[1], new_spell, "bind_activation")
            provisional_general_profile.complete_with_spell(new_spell)
            completed = True
            return new_spell
        finally:
            if not completed:
                self._cleanup_unpublished_spell(new_spell, spell_index)

    @staticmethod
    def _matches_disposal_method(profile: ClassBindingProfile, method_name: str) -> bool:
        """
        Match one disposal candidate without expanding the class binding profile.

        Contract:
            Preserve existing declared-method eligibility. For other non-dunder
            names, inspect class namespaces in MRO order and stop at the first
            declaration, including a non-callable shadow. A local declaration
            excluded by the profile stays excluded. Raw inherited members use
            the same callable test as the profile builder; properties and raw
            classmethod descriptors remain unsupported. Never invoke descriptors
            or admit metaclass-only members as instance disposal methods.

        Args:
            profile: Binding-time profile of the registered class.
            method_name: Requested configured or per-spell disposal name.

        Returns:
            bool: Whether the class exposes an eligible disposal candidate.

        Lifecycle / Threading:
            Runs under the existing Bind lock before the spell_id is computed. Owns no
            state, invokes no cleanup and adds no work to ordinary resolution.
        """
        if method_name in profile.method_names:
            return True
        if method_name.startswith("__") and method_name.endswith("__"):
            return False
        for owner in profile.original_object.__mro__:
            if method_name in owner.__dict__:
                return owner is not profile.original_object and callable(owner.__dict__[method_name])
        return False

    #region Spell Inspector Helpers
    @staticmethod
    def spell_id_inspector(spell: Any, installed_packages: Optional[InstalledPackages] = None) -> str:
        """
        Return the spell_id bind gives a target, without registering it.

        Purpose:
            The read-only path for tooling and diagnostics, and for `Spellbook.inspect_spell`'s stage 3:
            re-derive the id an object is, or would be, registered under.

        Contract:
            - The spell_id is the SHA256 of the target's code (`SpellCodeDigest`), so the target alone decides
              it: the id is the same whatever binding the target is bound with (spellframe, binding name,
              existence, disposal names, resolvable, managed settings), and equals the id `_bind_logic` gives it.
            - Builds a fresh `SpellCodeDigest` per call and cleans it before returning: no memo of code that is
              shared, no state left behind. Registers nothing and checks no binding rule (that is bind's admission).
            - `installed_packages` changes how long it takes, and never the id. With it, the class of an installed
              package needs no search of all packages at each call (GitHub #486).

        Args:
            spell (Any): The class, function or object to identify.
            installed_packages (Optional[InstalledPackages]): The Aether's answers about installed packages, borrowed
                for this call. None lets the digest make its own.

        Returns:
            str: The 64-character spell_id.
        """
        digest = SpellCodeDigest(installed_packages)
        try:
            return digest.spell_id(spell)
        finally:
            digest.cleanup()

    def spell_id_for(self, spell: Any) -> str:
        """
        Return the spell_id this Bind would register a target under, from its own memoized digest.

        Purpose:
            `Spellbook.ensure_bound` asks for a target's id before it decides whether to bind it (GitHub #358). The
            Bind's own `SpellCodeDigest` keeps the digests of the code it has read, so the bind that may follow reads
            the same code from the memo instead of digesting it again; a fresh digest
            (`spell_id_inspector`) would read all of it twice.

        Contract:
            - Returns exactly the id `spell_id_inspector(spell)` returns and `_bind_logic` registers: the SHA256 of
              the target's code, the same whatever binding it is bound with.
            - The memo gains the target's code digests, weakly keyed by code object, as a bind of the target would add
              them. Registers nothing and checks no binding rule.

        Threading:
            Runs the digest under the Bind's own lock, where `_bind_logic` runs it, because the memo is not
            thread-safe on its own. The digest takes no lock of its own; as in `_bind_logic`, the only target code
            it may run is `repr()` of a target with no Python-visible state.

        Lifecycle / Cleanup:
            Guarded by `check_cleaned()`, before and under the lock.

        Args:
            spell (Any): The class, function or object to identify.

        Returns:
            str: The 64-character spell_id.

        Raises:
            RuntimeError: This Bind has been cleaned.
        """
        self.check_cleaned()
        with self._lock:
            self.check_cleaned()
            return self._spell_code_digest.spell_id(spell)

    def forget_code_memory(self) -> None:
        """
        Internal

        Let go of what the Bind's digest remembers about code.

        Purpose:
            The memory serves the binds that come together: from the first bind to the conjure, and after that one
            bind window each (GitHub #409). The Book calls this at the end of each of them.

        Contract:
            - The next bind reads the code again; its id is the same as before.
            - A cleaned Bind has nothing to forget, and the call returns at once, so that a window that ends beside
              the Book's cleanup doesn't fail for it.

        Threading:
            Runs under the Bind's lock, where the ids are worked out, because the memory isn't thread-safe.

        Returns:
            None.
        """
        if self._cleaned:
            return
        with self._lock:
            if not self._cleaned:
                self._spell_code_digest.forget_code_memory()

    @staticmethod
    def _validate_resolvable(resolvable: bool) -> None:
        """
        Reject a non-boolean capability input at bind's admission.

        Args:
            resolvable: Per-version resolution capability supplied by the caller.

        Returns:
            None. Accepts True and False without conversion or state changes.

        Raises:
            TypeError: If a number, string, None or other non-bool value is supplied.
        """
        if type(resolvable) is not bool:
            raise TypeError(
                f"resolvable must be a bool (True or False), got {type(resolvable).__name__}. "
                "Pass resolvable=False to register a non-resolvable definition."
            )

    @staticmethod
    def _normalize_managed_options(
            spell: Any,
            binding_profile: SpellBindingProfile,
            spell_name: str,
            existence: Existence,
            managed_spell_mode: Optional[Union[ManagedSpellMode, str]],
            managed_spell_limit: Optional[int],
            managed_spell_timeout_seconds: Optional[float],
            managed_spell_reset_methods: Optional[Sequence[str]],
            elastic_retention: Tuple[Any, Any, Any, Any, Any],
    ) -> Tuple[
        Optional[ManagedSpellMode],
        Optional[int],
        Optional[float],
        Tuple[str, ...],
        Tuple[Optional[int], Optional[int], Optional[float], Optional[int], Optional[float]],
    ]:
        """
        Validate and normalize the nine managed options of one binding.

        Purpose:
            The one place the options of `Existence.managed_spell_quantity` are checked, so a malformed binding
            fails at bind, next to the mistake, and the Spell, its binding manifest and the crystal all read the same
            normalized values.

        Contract:
            - Any other existence: every option must be None (an empty reset list counts as set); the result is
              (None, None, None, (), (None, None, None, None, None)).
            - Managed: the target must be a class - its pool builds and reuses instances of it. The mode defaults
              to elastic; the limit, timeout, reset names and the five elastic retention settings follow
              `_normalize_managed_limit`, `_normalize_managed_timeout`, `_normalize_managed_reset_methods` and
              `_normalize_elastic_retention`, checked in that order.
            - Reads the target class to check reset names and changes nothing.

        Args:
            spell: The binding target (the class for a managed binding).
            binding_profile: Its binding profile; a `ClassBindingProfile` for a class.
            spell_name: The target's name, used in error messages only.
            existence: The binding's existence.
            managed_spell_mode: A `ManagedSpellMode`, its name, or None.
            managed_spell_limit: An int, or None.
            managed_spell_timeout_seconds: A number of seconds, or None.
            managed_spell_reset_methods: A list or tuple of method names, or None.
            elastic_retention: The supplied `managed_spell_baseline_idle`, `managed_spell_stretch_percent`,
                `managed_spell_settle_time_seconds`, `managed_spell_decay_percent_per_interval` and
                `managed_spell_decay_interval_seconds`, in that order, each possibly None.

        Returns:
            Tuple: The normalized mode, limit, timeout, reset names and the five retention settings (each None
                where the binding left it unset, which keeps the pool's default).

        Raises:
            ValueError: An option on another existence, or a malformed option (see the four helpers).
            TypeError: A managed binding of a function, method, lambda or existing object, or an option of the
                wrong type.
        """
        if existence is not Existence.managed_spell_quantity:
            supplied = [
                option_name
                for option_name, option_value in zip(
                    Bind._MANAGED_OPTION_NAMES,
                    (
                        managed_spell_mode,
                        managed_spell_limit,
                        managed_spell_timeout_seconds,
                        managed_spell_reset_methods,
                    ) + tuple(elastic_retention),
                )
                if option_value is not None
            ]
            if supplied:
                existence_text = (
                    f"Existence.{existence.name}" if isinstance(existence, Existence) else repr(existence)
                )
                raise ValueError(
                    f"{', '.join(supplied)} only apply to Existence.managed_spell_quantity, but '{spell_name}' is "
                    f"bound as {existence_text}. Remove {'it' if len(supplied) == 1 else 'them'}, or bind "
                    f"'{spell_name}' with existence=Existence.managed_spell_quantity."
                )
            return None, None, None, (), (None, None, None, None, None)
        if not isinstance(binding_profile, ClassBindingProfile):
            target_kind = (
                "an existing object"
                if isinstance(binding_profile, (InstanceBindingProfile, OtherBindingProfile))
                else "a function or method"
            )
            raise TypeError(
                "Existence.managed_spell_quantity binds classes only: its pool builds and reuses instances of a "
                f"class, and '{spell_name}' is {target_kind}. Bind the class itself as managed, or bind "
                f"'{spell_name}' with Existence.unique."
            )
        mode = Bind._normalize_managed_mode(managed_spell_mode)
        limit = Bind._normalize_managed_limit(mode, managed_spell_limit, spell_name)
        timeout = Bind._normalize_managed_timeout(mode, managed_spell_timeout_seconds, spell_name)
        reset_methods = Bind._normalize_managed_reset_methods(spell, managed_spell_reset_methods, spell_name)
        retention = Bind._normalize_elastic_retention(mode, limit, elastic_retention, spell_name)
        return mode, limit, timeout, reset_methods, retention

    @staticmethod
    def _normalize_elastic_retention(
            mode: ManagedSpellMode,
            limit: int,
            elastic_retention: Tuple[Any, Any, Any, Any, Any],
            spell_name: str,
    ) -> Tuple[Optional[int], Optional[int], Optional[float], Optional[int], Optional[float]]:
        """
        Resolve a managed binding's five elastic retention settings (0.2.8322, GitHub #351).

        Purpose:
            An elastic pool keeps what demand needed and decays back when it falls; these settings choose its idle
            floor, its stretch headroom, its pressure window and its decay pace, which were fixed until 0.2.8322.
            They are the parameters of `AbstractElasticPool` under the `managed_spell_` prefix.

        Contract:
            - limited_quantity and queue keep every idle object up to their limit and never stretch or decay: every
              setting must be None there.
            - elastic, each setting None (keep the pool's default) or:
              `managed_spell_baseline_idle` an int from 0 to the limit (default min(20, limit));
              `managed_spell_stretch_percent` an int >= 0 (default 0);
              `managed_spell_settle_time_seconds` a finite number >= 0 (default 1800);
              `managed_spell_decay_percent_per_interval` an int from 0 to 100 (default 10);
              `managed_spell_decay_interval_seconds` a finite number > 0 (default 600).
            - A bool is refused where a number is expected; seconds are stored as floats, the rest as ints.

        Args:
            mode: The resolved mode.
            limit: The resolved limit (the elastic idle cap).
            elastic_retention: The five supplied settings, in `_ELASTIC_RETENTION_NAMES` order.
            spell_name: The target's name, for messages.

        Returns:
            Tuple[Optional[int], Optional[int], Optional[float], Optional[int], Optional[float]]: The normalized
                settings, None where unset.

        Raises:
            ValueError: A setting given outside elastic, or out of its range.
            TypeError: A setting of the wrong type, or a bool.
        """
        baseline_idle, stretch_percent, settle_seconds, decay_percent, decay_interval = elastic_retention
        if mode is not ManagedSpellMode.elastic:
            supplied = [
                name for name, value in zip(Bind._ELASTIC_RETENTION_NAMES, elastic_retention) if value is not None
            ]
            if supplied:
                raise ValueError(
                    f"{', '.join(supplied)} only apply to managed_spell_mode 'elastic'; '{mode}' keeps every idle "
                    f"object up to its limit and never stretches or decays. Remove "
                    f"{'it' if len(supplied) == 1 else 'them'}, or bind '{spell_name}' with "
                    "managed_spell_mode='elastic'."
                )
            return None, None, None, None, None
        return (
            Bind._checked_retention_int(
                "managed_spell_baseline_idle", baseline_idle, 0, limit,
                f"the idle objects of '{spell_name}' the pool always keeps, at most managed_spell_limit ({limit})",
            ),
            Bind._checked_retention_int(
                "managed_spell_stretch_percent", stretch_percent, 0, None,
                "headroom, in percent of the idle count, added when the pool stretches under pressure",
            ),
            Bind._checked_retention_seconds(
                "managed_spell_settle_time_seconds", settle_seconds, True,
                "how long after the last miss the pool counts as under pressure",
            ),
            Bind._checked_retention_int(
                "managed_spell_decay_percent_per_interval", decay_percent, 0, 100,
                "the percent of the stretched target removed per decay step",
            ),
            Bind._checked_retention_seconds(
                "managed_spell_decay_interval_seconds", decay_interval, False,
                "the seconds between decay steps once the pool has settled",
            ),
        )

    @staticmethod
    def _checked_retention_int(
            name: str,
            value: Any,
            low: int,
            high: Optional[int],
            meaning: str,
    ) -> Optional[int]:
        """
        Check one integer elastic retention setting.

        Args:
            name: The option name, for messages.
            value: The supplied value, or None.
            low: The smallest value allowed.
            high: The largest value allowed, or None for no upper bound.
            meaning: What the setting is, for the range message.

        Returns:
            Optional[int]: None when unset; else the value as a plain int.

        Raises:
            TypeError: Not an int, or a bool.
            ValueError: Below `low` or above `high`.
        """
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an int, got {type(value).__name__}.")
        if value < low or (high is not None and value > high):
            bounds = f"at least {low}" if high is None else f"between {low} and {high}"
            raise ValueError(f"{name} must be {bounds}, got {value}: it is {meaning}.")
        return int(value)

    @staticmethod
    def _checked_retention_seconds(
            name: str,
            value: Any,
            allow_zero: bool,
            meaning: str,
    ) -> Optional[float]:
        """
        Check one seconds-valued elastic retention setting.

        Args:
            name: The option name, for messages.
            value: The supplied value, or None.
            allow_zero: Whether 0 is allowed (the settle window may be 0; the decay interval may not).
            meaning: What the setting is, for the range message.

        Returns:
            Optional[float]: None when unset; else the value as a float.

        Raises:
            TypeError: Not an int or float, or a bool.
            ValueError: Not finite, negative, or 0 where zero is not allowed.
        """
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number of seconds (int or float), got {type(value).__name__}.")
        seconds = float(value)
        if not math.isfinite(seconds) or seconds < 0.0 or (seconds == 0.0 and not allow_zero):
            bounds = "finite and >= 0" if allow_zero else "finite and > 0"
            raise ValueError(f"{name} must be a number of seconds {bounds}, got {value!r}: it is {meaning}.")
        return seconds

    @staticmethod
    def _normalize_managed_mode(
            managed_spell_mode: Optional[Union[ManagedSpellMode, str]],
    ) -> ManagedSpellMode:
        """
        Resolve a managed binding's mode.

        Contract:
            - None -> `ManagedSpellMode.elastic`; a member -> itself; a non-enum string -> the member of that
              name, matched lowercased (as Existence and Permissions names are).
            - Foreign enum members are not treated as plain strings, even when string-backed.

        Args:
            managed_spell_mode: A `ManagedSpellMode`, its name, or None.

        Returns:
            ManagedSpellMode: The mode.

        Raises:
            ValueError: A string that names no mode (the message lists the three).
            TypeError: Any other type, an Existence member included.
        """
        if managed_spell_mode is None:
            return ManagedSpellMode.elastic
        if isinstance(managed_spell_mode, ManagedSpellMode):
            return managed_spell_mode
        if isinstance(managed_spell_mode, str) and not isinstance(managed_spell_mode, Enum):
            mode = ManagedSpellMode.__members__.get(managed_spell_mode.lower())
            if mode is None:
                raise ValueError(
                    f"Unknown managed_spell_mode {managed_spell_mode!r}. Use 'elastic', 'limited_quantity' or "
                    "'queue' (or a ManagedSpellMode member)."
                )
            return mode
        raise TypeError(
            "managed_spell_mode must be a ManagedSpellMode member or its name ('elastic', 'limited_quantity', "
            f"'queue'), got {type(managed_spell_mode).__name__}."
        )

    @staticmethod
    def _normalize_managed_limit(
            mode: ManagedSpellMode,
            managed_spell_limit: Optional[int],
            spell_name: str,
    ) -> int:
        """
        Resolve a managed binding's limit.

        Contract:
            - elastic: the most idle objects the pool keeps; None -> 256 (`_MANAGED_ELASTIC_DEFAULT_LIMIT`).
            - limited_quantity and queue: the most objects alive at once (idle plus out); required.
            - An int >= 1 (int subclasses are stored as plain ints); a bool is refused.

        Args:
            mode: The resolved mode.
            managed_spell_limit: The supplied limit, or None.
            spell_name: The target's name, for messages.

        Returns:
            int: The limit.

        Raises:
            ValueError: Missing for limited_quantity or queue, or below 1.
            TypeError: Not an int, or a bool.
        """
        if managed_spell_limit is None:
            if mode is ManagedSpellMode.elastic:
                return Bind._MANAGED_ELASTIC_DEFAULT_LIMIT
            raise ValueError(
                f"managed_spell_mode '{mode}' needs managed_spell_limit: the most objects of '{spell_name}' alive "
                "at once (an int >= 1)."
            )
        if isinstance(managed_spell_limit, bool) or not isinstance(managed_spell_limit, int):
            raise TypeError(f"managed_spell_limit must be an int, got {type(managed_spell_limit).__name__}.")
        if managed_spell_limit < 1:
            raise ValueError(f"managed_spell_limit must be at least 1, got {managed_spell_limit}.")
        return int(managed_spell_limit)

    @staticmethod
    def _normalize_managed_timeout(
            mode: ManagedSpellMode,
            managed_spell_timeout_seconds: Optional[float],
            spell_name: str,
    ) -> Optional[float]:
        """
        Resolve a managed binding's queue timeout.

        Contract:
            - queue: required; an int or float (not a bool), finite and > 0; stored as a float.
            - elastic and limited_quantity never wait: the timeout must be None, and None is returned.

        Args:
            mode: The resolved mode.
            managed_spell_timeout_seconds: The supplied timeout in seconds, or None.
            spell_name: The target's name, for messages.

        Returns:
            Optional[float]: The timeout in seconds for a queue, else None.

        Raises:
            ValueError: Given outside the queue mode, missing for a queue, or not finite and > 0.
            TypeError: Not an int or float, or a bool.
        """
        if mode is not ManagedSpellMode.queue:
            if managed_spell_timeout_seconds is not None:
                raise ValueError(
                    f"managed_spell_timeout_seconds applies only to managed_spell_mode 'queue'; '{mode}' never "
                    f"waits for a release. Remove it, or bind '{spell_name}' with managed_spell_mode='queue'."
                )
            return None
        if managed_spell_timeout_seconds is None:
            raise ValueError(
                "managed_spell_mode 'queue' needs managed_spell_timeout_seconds: how long a lease of "
                f"'{spell_name}' waits for a release before it raises (a number of seconds > 0)."
            )
        if isinstance(managed_spell_timeout_seconds, bool) or not isinstance(
                managed_spell_timeout_seconds, (int, float)
        ):
            raise TypeError(
                "managed_spell_timeout_seconds must be a number of seconds (int or float), got "
                f"{type(managed_spell_timeout_seconds).__name__}."
            )
        seconds = float(managed_spell_timeout_seconds)
        if not math.isfinite(seconds) or seconds <= 0.0:
            raise ValueError(
                "managed_spell_timeout_seconds must be a finite number of seconds > 0, got "
                f"{managed_spell_timeout_seconds!r}."
            )
        return seconds

    @staticmethod
    def _normalize_managed_reset_methods(
            spell: Any,
            managed_spell_reset_methods: Optional[Sequence[str]],
            spell_name: str,
    ) -> Tuple[str, ...]:
        """
        Resolve a managed binding's reset method names.

        Contract:
            - None -> (). Otherwise a list or tuple (a bare string is refused: it would be read per character)
              of non-empty strings, each naming a callable attribute of the class; kept in the order given,
              duplicates included, as a tuple. The pool calls them, in that order, on every release.
            - The names are caller-supplied, so the lookup is dynamic: `getattr` on the class with a default is
              the documented exception. A property or a plain attribute is not callable and is refused.

        Args:
            spell: The managed class.
            managed_spell_reset_methods: The supplied names, or None.
            spell_name: The class's name, for messages.

        Returns:
            Tuple[str, ...]: The reset names.

        Raises:
            TypeError: Not a list or tuple, or an element that is not a string.
            ValueError: An empty name, or a name that is not a callable attribute of the class.
        """
        if managed_spell_reset_methods is None:
            return ()
        if not isinstance(managed_spell_reset_methods, (list, tuple)):
            raise TypeError(
                "managed_spell_reset_methods must be a list or tuple of method names, got "
                f"{type(managed_spell_reset_methods).__name__}. Wrap a single name in a list: ['reset']."
            )
        for method_name in managed_spell_reset_methods:
            if not isinstance(method_name, str):
                raise TypeError(
                    "managed_spell_reset_methods must hold method-name strings; found an element of type "
                    f"{type(method_name).__name__}."
                )
            if not method_name:
                raise ValueError(
                    f"managed_spell_reset_methods holds an empty name; give the name of a method of '{spell_name}'."
                )
            if not callable(getattr(spell, method_name, None)):
                raise ValueError(
                    f"managed_spell_reset_methods names '{method_name}', which is not a method of '{spell_name}'. "
                    "A reset method is a zero-argument method the pool calls on every release, before the object "
                    "is leased again."
                )
        return tuple(managed_spell_reset_methods)

    @staticmethod
    def _validate_binding(
            profile: SpellBindingProfile,
            binding_name: Optional[str],
            existence: Existence,
    ) -> None:
        """
        Enforce binding-policy rules before a `Spell` is created.

        This is the policy gate that keeps obviously-invalid bindings out of
        the spellbook before spell construction is allowed to proceed.

        Args:
            profile (SpellBindingProfile): The binding profile of the spell.
            binding_name (Optional[str]): The optional binding name provided.
            existence (Existence): The lifecycle scope provided.
        Contract:
            - Rejects invalid `Existence` values up front.
            - Forces pre-created object bindings into `Existence.unique`
              because they are already materialized and cannot participate in
              the other factory-driven lifecycle modes.
            - Enforces lambda naming and callable lifecycle restrictions before
              registration.

        Raises:
            ValueError: If the binding violates any rule:
                - Lambda/method bound without a required binding name.
                - Method/lambda spells bound with an existence type other than `Existence.unique`.
                - Existing-object spells bound with an existence type other than `Existence.unique`.
                - Invalid `existence` type provided.
        """
        # Validate that existence is a valid Existence member.
        Bind._existence_check(existence)

        # ------------------------------------------------------------------
        # Existing-object spells: must be Existence.unique (global singleton)
        # ------------------------------------------------------------------
        #
        # Existing creations are pre-instantiated and cannot participate in any
        # other lifecycle – they are always treated as singletons for the entire
        # Aetheric Frame. If the caller tries to bind an existing object with
        # any other existence type, we fail fast.
        #
        if isinstance(profile, (InstanceBindingProfile, OtherBindingProfile)) and existence is not Existence.unique:
            raise ValueError(
                "Existing-object spells must use Existence.unique. "
                "Pre-created instances are always treated as singletons and "
                "cannot be bound with other lifecycle modes."
            )

        # NOTE:
        # -----
        # We now ALLOW binding names for existing instances.
        # Existing-object spells are treated as opaque, non-recreatable creations.
        # They can be named and participate in spellframes, but do not act as factories.

        # ------------------------------------------------------------------
        # Lambda / method rules
        # ------------------------------------------------------------------
        if isinstance(profile, CallableBindingProfile):
            # Enforce lambda naming rule
            if profile.lambda_function and not binding_name:
                raise ValueError(
                    "Cannot bind a lambda method without providing a `name=`. "
                    "Lambdas must be registered as LAMBDA_METHOD_WITH_BINDING_NAME spells."
                )

            # Methods / lambdas are forced to unique existence
            if existence is not Existence.unique:
                raise ValueError("Method and lambda spells must use Existence.unique.")

    @staticmethod
    def _existence_check(existence: Existence) -> bool:
        """
        Assert that the supplied lifecycle mode is a real `Existence` member.

        Args:
            existence (Existence): The object to check.
        Contract:
            - Accepts only concrete `Existence` enum members.
            - Raises immediately instead of silently coercing or defaulting.

        Returns:
            bool: True if the object is a valid `Existence` instance.

        Raises:
            ValueError: If the object is not an instance of `Existence`.
        """
        if not isinstance(existence, Existence):
            raise ValueError(
                f"Invalid existence type: {existence}. Must be an instance of Existence."
            )
        return True

    @staticmethod
    def _determine_spell_type(
            binding_profile: SpellBindingProfile,
            name: Optional[str],
            spellframe: Optional[Any],
    ) -> SpellType:
        """
        Determines the canonical `SpellType` based on the spell's binding profile
        and binding metadata.

        This helps the system categorize the spell for later resolution
        (e.g., class, method, named, spellframe-scoped, existing creation).

        Args:
            binding_profile (SpellBindingProfile): The binding profile of the spell.
            name (Optional[str]): The optional binding name provided.
            spellframe (Optional[Any]): The optional spell frame / protocol provided.

        Returns:
            SpellType: The determined type of the spell.
        """

        # -------------------------------------------------------
        # CLASS-BASED SPELLS
        # -------------------------------------------------------
        if isinstance(binding_profile, ClassBindingProfile):
            if name and spellframe:
                return SpellType.SPELL_WITH_BINDING_NAME_WITH_SPELLFRAME
            if spellframe:
                return SpellType.SPELL_WITH_SPELLFRAME
            if name:
                return SpellType.SPELL_WITH_BINDING_NAME
            return SpellType.SPELL

        # -------------------------------------------------------
        # METHOD / FUNCTION / LAMBDA SPELLS
        # -------------------------------------------------------
        if isinstance(binding_profile, CallableBindingProfile):
            # Lambdas always require a binding name and get their own type family.
            if binding_profile.lambda_function:
                if name and spellframe:
                    return SpellType.LAMBDA_METHOD_WITH_BINDING_NAME_WITH_SPELLFRAME
                if spellframe and not name:
                    return SpellType.LAMBDA_METHOD_WITH_SPELLFRAME
                return SpellType.LAMBDA_METHOD_WITH_BINDING_NAME

            # Non-lambda methods / functions
            if name and spellframe:
                return SpellType.METHOD_WITH_BINDING_NAME_WITH_SPELLFRAME
            if spellframe:
                return SpellType.METHOD_WITH_SPELLFRAME
            if name:
                return SpellType.METHOD_WITH_BINDING_NAME
            return SpellType.METHOD

        # -------------------------------------------------------
        # EXISTING OBJECT / OTHER SPELLS
        # -------------------------------------------------------
        if isinstance(binding_profile, (InstanceBindingProfile, OtherBindingProfile)):
            if name and spellframe:
                return SpellType.EXISTING_CREATION_WITH_BINDING_NAME_WITH_SPELLFRAME
            if spellframe:
                return SpellType.EXISTING_CREATION_WITH_SPELLFRAME
            return SpellType.EXISTING_CREATION

        # -------------------------------------------------------
        # FALLBACK (should almost never happen, but be safe)
        # -------------------------------------------------------
        return SpellType.EXISTING_CREATION

    # ------------------------------------------------------------------
    # Protocol helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _is_protocol_type(obj: Any) -> bool:
        """
        Returns True if `obj` is a `typing.Protocol`-style interface.

        Delegates to `SpellInputUtils.is_protocol_type`, the one detection Bind
        and Phase 3 share, so a frame classified as a contract at bind is the
        same thing a Protocol annotation asks for at resolution. Kept on Bind as
        a thin alias for its existing callers.
        """
        return SpellInputUtils.is_protocol_type(obj)

    @staticmethod
    def _classify_spellframe(
            spellframe: Optional[Any],
    ) -> Tuple[SpellframeKind, Tuple[type, ...]]:
        """
        Classify a bind's `spellframe` into its kind, refusing anything that is not one.

        Contract:
            - None -> (`SpellframeKind.none`, ()): the address label is the spell's own name.
            - A `str` -> (`SpellframeKind.category`, ()). The string is a label; it is
              never checked against the spell and never satisfies an annotation.
            - A Protocol class (`SpellInputUtils.is_protocol_type`) ->
              (`SpellframeKind.contract`, (spellframe,)). The caller still runs the
              structural member check for class and existing-object spells.
            - Anything else - a concrete class, an instance, a number - raises
              TypeError naming what was passed and the two accepted forms. Before
              2026-10-04 such objects were accepted and keyed by their name; a concrete
              class used as a label is now written as its name string, and a class
              meant as a contract is declared as a `typing.Protocol`.

        Args:
            spellframe: The value passed to `bind(..., spellframe=...)`.

        Returns:
            Tuple[SpellframeKind, Tuple[type, ...]]: The kind and the Protocol(s) the
            spell is recorded as implementing (one for a contract, none otherwise).

        Raises:
            TypeError: When `spellframe` is neither None, a string nor a Protocol class.
        """
        if spellframe is None:
            return SpellframeKind.none, ()
        if isinstance(spellframe, str):
            return SpellframeKind.category, ()
        if SpellInputUtils.is_protocol_type(spellframe):
            return SpellframeKind.contract, (spellframe,)
        if inspect.isclass(spellframe):
            offered = f"the concrete class '{spellframe.__name__}'"
            remedy = (
                f"To group spells under it as a label, pass its name "
                f"(spellframe={spellframe.__name__!r}); to make it a contract the "
                f"spell is checked against, declare it as a typing.Protocol."
            )
        else:
            offered = f"an object of type '{type(spellframe).__name__}'"
            remedy = "Pass a string label or a typing.Protocol class."
        raise TypeError(
            "spellframe must be a string category or a Protocol contract; "
            f"got {offered}. {remedy}"
        )

    @staticmethod
    def _structurally_implements_protocol(
            candidate: object, protocol_type: type[Any]
    ) -> tuple[bool, list[str]]:
        """
        Check the supported public-member contract on a class or supplied object.

        This is intentionally conservative and runtime-friendly:
        * It only verifies that all *public* attributes (non-underscore names)
          that the Protocol or one of its parents defines exist on the
          candidate. Until 0.2.8362 the parents' weren't checked (GitHub #461).
        * If an attribute is callable on the Protocol, it must be present and
          callable on the candidate as well.
        * For an existing object, inspect the actual value so instance-only
          members and instance shadowing are respected without construction.

        It does NOT try to fully emulate static type-checking (mypy/pyright).
        Annotation-only data and signature/type compatibility are outside
        this check, for the parents as well. Normal attribute access may run
        user descriptors; errors other than missing attributes propagate.
        Admission checks the surface at bind time, not continuously at meld.

        Args:
            candidate (object): The implementation class or actual supplied value.
            protocol_type (type[Any]): The Protocol subclass being used as the
                spellframe.

        Returns:
            tuple[bool, list[str]]:
                - bool: True if the candidate passes the supported member checks.
                - list[str]: Missing or non-callable required member names.
        """
        missing: list[str] = []

        # Inspect what the Protocol and its parents define; where two of them define a name, the closest one counts.
        # Python lets only Protocols be parents of one, and a few of its own abstract classes, such as `io.Reader`.
        # Protocol machinery and private members are ignored: all of these names start with an underscore.
        asked: dict[str, Any] = {}
        for klass in protocol_type.__mro__:
            for name, attr in klass.__dict__.items():
                if not name.startswith("_"):
                    asked.setdefault(name, attr)

        for name, attr in asked.items():
            if not hasattr(candidate, name):
                missing.append(name)
                continue

            # If the Protocol member is callable, require the implementation
            # to also expose a callable with the same name.
            impl_attr = getattr(candidate, name, None)
            if callable(attr) and not callable(impl_attr):
                missing.append(name)

        return (len(missing) == 0, missing)

    #endregion Spell Inspector Helpers
#endregion Bind
