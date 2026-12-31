import ast
import builtins
import inspect
import threading
import typing
import types
from annotationlib import Format, get_annotations
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple, Union, get_args, get_origin, ClassVar


# Melder imports
from melder.aether.spellbook.spell_compiler.spell_requirements_finder.parameter_di_shape import (
    ParameterDIShape,
)
from melder.aether.spellbook.spell_compiler.spell_requirements_finder.spell_parameter_requirements import (
    SpellParameterRequirement,
)
from melder.aether.spellbook.spell_compiler.spell_requirements_finder.spell_requirements import (
    SpellRequirements,
)
from melder.aether.spellbook.spell_types.spell_types import SpellType
from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.utilities.general_base.cleanable import Cleanable
if TYPE_CHECKING:
    from melder.aether.spellbook.spell import Spell
    from melder.utilities.synchronization.cancellation_event_signal import CancellationEvent



class SpellRequirementsFinder(Cleanable):
    """
    Build the Phase 1 requirement artifact for one bound: class: 'Spell`.

    This finder is the boundary between raw Python callable inspection and the
    later SpellCrafter phases that plan or resolve dependencies. Its job is to
    examine the spell's callable surface, decide which parameters look like DI
    sockets, and emit a: class:`SpellRequirements` artifact that downstream
    planning code can trust without re-inspecting the original callable.

    In practical terms, this object answers four questions for one spell:

    * Which callable should Phase 1 inspect?
    * Which parameters are plain Python arguments versus DI-managed sockets?
    * Which sockets are optional, collection-based, or backed by explicit
      contract objects?
    * Which stable spell identity should later phase artifacts use?

    Scope boundaries
    ----------------
    * Inspects signatures and annotations only.
    * Does not query the Spellbook, walk dependency graphs, or resolve
      providers.
    * Copies spell identity and routing metadata into the result, but does not
      interpret resolution policy beyond parameter classification.
    * Ordinary explicit Python defaults classify as PLAIN and create no inferred
      DI edge. SpellMap and SpellContract defaults remain explicit DI requests.

    Lifecycle
    ---------
    * Constructed for one spell and typically used for one Phase 1 pass.
    *: meth:`build_requirements 'caches the resulting: class:`SpellRequirements` object for repeat callers.
    * After cleanup, the finder is unusable and releases both the spell
      reference and any cached requirements artifact.

    Identity model
    --------------
    The emitted :class:`SpellRequirements` is keyed by
    "spell.spell_index.selected_spell_id". That versioned spell identifier is the
    canonical Phase 1 identity used by later planning artifacts, so this finder
    intentionally anchors its output to the current spell version rather than
    any legacy unversioned spell id.

    Registration:
        MELDER KERNEL - guarded. The Phase-1 requirements builder, constructed
        per spell by the compiler; it is never bound as a spell.

    Subsystem Context:
        The driver of the `spell_requirements_finder` trio: it emits the
        `SpellRequirements` aggregate whose elements are `SpellParameterRequirement`,
        each classified by a `ParameterDIShape`. It is the boundary between raw
        Python callable inspection and the later planning/resolution phases.

    System Context:
        Phase 1 (requirements extraction) of the conjure pipeline. Its output is
        anchored to `spell.spell_index.selected_spell_id` and consumed downstream
        by Phase 2 (symbolic graph), Phase 3 (DAG), and Phase 4 (validation). It
        inspects signatures and annotations only - it never queries the Spellbook
        or the live object world.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Phase-1 driver: inspects one Spell's callable, resolves annotations,
        classifies each parameter into a ParameterDIShape, and emits a cached SpellRequirements.
        Inspection only - no spellbook lookups, no graph/DAG, no resolution.
    """
    __slots__ = Cleanable.__slots__ + [
        "_spell",
        "_requirements",
        "_lock",
    ]

    _TYPING_ALIASES: ClassVar[Dict[str, object]] = {
        "Optional": typing.Optional,
        "Union": typing.Union,
        "List": typing.List,
        "Dict": typing.Dict,
        "Set": typing.Set,
        "Tuple": typing.Tuple,
        "FrozenSet": typing.FrozenSet,
        "Iterable": typing.Iterable,
        "Sequence": typing.Sequence,
        "Mapping": typing.Mapping,
    }

    def __init__(self, spell: Spell) -> None:
        """
        Initialize a new requirements finder for the given: class: 'Spell`.

        Args:
            spell:
                The :class: 'Spell` whose call target should be analyzed. The Spell is
                treated as read-only; this finder never mutates the Spell.
        """
        Cleanable.__init__(self)

        if spell is None:
            raise ValueError("spell must not be None.")

        self._lock: threading.RLock = threading.RLock()
        self._spell: Spell = spell
        self._requirements: Optional[SpellRequirements] = None

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def cleanup(self) -> None:
        """
        Deterministically tear down this finder.

        Behaviour:
            * Idempotent - safe to call multiple times.
            * If a: class:`SpellRequirements` instance is attached, it is cleaned up.
            * Internal references to the: class: 'Spell` and requirements are nulled.

        This is intended to help GC and clearly signals that the finder is no longer
        usable after a resolution cycle.
        """
        if self._cleaned:
            return

        with self._lock:
            if self._cleaned:
                return

            if self._requirements is not None:
                try:
                    self._requirements.cleanup()
                except Exception:
                    # Cleanup must never propagate failures upward.
                    pass
            self._cleaned = True
            del self._requirements
            del self._spell
        del self._lock

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def spell(self) -> Spell:
        """
        The underlying: class: 'Spell` being analyzed.

        Returns:
            Spell: The spell instance this finder was constructed with.

        Raises:
            RuntimeError:
                If the finder has been cleaned and is no longer usable.
        """
        self.check_cleaned()
        return self._spell

    def build_requirements(
            self,
            cancel_event: Optional[CancellationEvent] = None,
    ) -> SpellRequirements:
        """
        Run Phase 1 for the bound spell and return its requirement artifact.

        This is the public entrypoint for the finder. On the first call it
        chooses the spell's inspection target, classifies the visible
        parameters, and builds a: class:`SpellRequirements` object that later
        phases can consume without touching the original callable again. On
        later calls it returns the cached artifact.

        Contract:
            * Idempotent for a live finder instance.
            * Preserves signature order in the emitted parameter list.
            * Copies spell identity, spell type, existence mode, spellframe, and
              binding name into the result.
            * Uses "spell.spell_index.selected_spell_id" as the result's canonical
              "spell_id".

        Special case:
            Existing-creation spell variants intentionally yield an empty
            parameter list. Those spells represent already-instantiated objects,
            so Phase 1 should preserve identity metadata but must not invent
            constructor requirements that no longer participate in DI.

        Cancellation:
            If "cancel_event" is provided and becomes set during processing,
            this method delegates to "cancel_event.throw_if_set()" and aborts
            without finishing a new artifact.

        Returns:
            SpellRequirements:
                The cached or newly-built Phase 1 artifact for this spell.
        """
        self.check_cleaned()

        if self._requirements is not None:
            return self._requirements

        self._throw_if_cancelled(cancel_event)

        spell = self._spell

        # Existing creation spells have **no constructor DI** - they represent
        # already-instantiated objects, so we only need to project identity +
        # existence. Constructor parameters are irrelevant to DI.
        if spell.spell_type in (
                SpellType.EXISTING_CREATION,
                SpellType.EXISTING_CREATION_WITH_SPELLFRAME,
                SpellType.EXISTING_CREATION_WITH_BINDING_NAME_WITH_SPELLFRAME,
        ):
            parameters: List[SpellParameterRequirement] = []
        else:
            call_target = self._resolve_call_target(spell)
            parameters = self._build_parameter_requirements(
                call_target=call_target,
                cancel_event=cancel_event,
            )

        # IMPORTANT:
        # Use the **SpellIndex.selected_spell_id** as the canonical identifier for all
        # phase artifacts. This decouples phase logic from any legacy `spell_id`
        # storage and allows versioning of the spell's structure.
        spell_id = spell.spell_index.selected_spell_id
        if spell_id is None:
            raise RuntimeError(
                "SpellRequirementsFinder requires a live SpellIndex current id."
            )

        requirements = SpellRequirements(
            spell_id=spell_id,
            spell_type=spell.spell_type,
            existence=spell.existence,
            spellframe=spell.spellframe,
            binding_name=spell.binding_name,
            parameters=parameters,
        )

        self._requirements = requirements
        return requirements

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _throw_if_cancelled(
            self,
            cancel_event: Optional[CancellationEvent],
    ) -> None:
        """
        Helper that checks the cancellation token and throws if set.

        Args:
            cancel_event:
                Optional event; if None, this is a no-op.

        Raises:
            OperationCancelledError:
                If "cancel_event" is provided and set.
        """
        if cancel_event is not None and cancel_event.is_set:
            cancel_event.throw_if_set()

    def _resolve_call_target(self, spell: Spell) -> Any:
        """
        Determine the **call target** for this spell.

        Rules
        -----
        * Class spells
            -> The class object itself (``inspect.signature`` handles mapping to
              "__init__" internally).
        * Method / lambda spells
            -> The underlying callable stored on "spell.spell".
        * Everything else
            -> Still returns "spell.spell"; later phases can decide how to treat it.

        This method does **not** call or mutate the target.

        Args:
            spell:
                The owning: class: 'Spell`.

        Returns:
            Any: The object to use as the call target for signature introspection.
        """
        if spell.is_class_spell:
            return spell.spell

        if spell.is_method_spell or spell.is_lambda_spell:
            return spell.spell

        return spell.spell

    def _borrow_bind_time_signature(self, call_target: Any) -> Optional[Any]:
        """
        Return the profile-owned Signature when it targets `call_target`.

        Contract:
            - Borrow only: the binding profile owns the Signature object;
              this finder never mutates or disposes it (Signature is
              immutable anyway).
            - The identity guard (`original_object is call_target`) makes
              reuse provably exact: the profile computed
              `inspect.signature` on that very object.
            - Never raises: any lifecycle-ambiguous read (cleaned profile,
              stub spells without profiles) falls back to fresh computation.
        """
        try:
            profile = self._spell.profile
            if profile is None:
                return None
            binding_profile = profile.binding_profile
            if binding_profile is None:
                return None
            if binding_profile.original_object is not call_target:
                return None
            return binding_profile.init_signature_object
        except AttributeError:
            return None

    def _annotation_needs_resolution(self, annotation: Any) -> bool:
        """
        Decide whether a single annotation requires forward-ref resolution.

        Purpose:
            Identify annotations that need evaluation or normalization before
            Phase 1 classification can run safely.
        Contract:
            - Returns True for string and ForwardRef annotations.
            - Returns True when nested generic args include resolvable tokens.
            - Returns False when no resolution is required.
        Args:
            annotation:
                The raw annotation object from a signature or __annotations__.
        Returns:
            bool: True if resolution is required, otherwise False.
        """
        if isinstance(annotation, str):
            return True
        if isinstance(annotation, typing.ForwardRef):
            return True
        origin = get_origin(annotation)
        if origin is None:
            return False
        args = get_args(annotation)
        for arg in args:
            if self._annotation_needs_resolution(arg):
                return True
        return False

    def _should_resolve_annotations(
            self,
            *,
            call_target: Any,
            signature: inspect.Signature,
    ) -> bool:
        """
        Decide whether Phase 1 must resolve annotations for this call target.

        Purpose:
            Avoid unnecessary annotation resolution when the signature does not
            include forward refs or string expressions.
        Contract:
            - Returns True when inspect.get_annotations is custom.
            - Returns True when any parameter annotation needs resolution.
            - Returns False only when all parameter annotations are safe to use as-is.
        Args:
            call_target:
                The callable or class being analyzed.
            signature:
                Signature for the call target.
        Returns:
            bool: True if annotation resolution should run.
        """
        if call_target is None:
            return False

        try:
            get_annotations_fn = inspect.get_annotations
            get_annotations_module = get_annotations_fn.__module__
        except AttributeError:
            get_annotations_module = None

        if get_annotations_module != "inspect":
            return True

        for parameter in signature.parameters.values():
            annotation = parameter.annotation
            if annotation is inspect.Parameter.empty:
                continue
            if self._annotation_needs_resolution(annotation):
                return True

        return False

    def _resolve_parameter_annotations(
            self,
            call_target: Any,
    ) -> Dict[str, Any]:
        """
        Normalize parameter annotations into classifier-friendly runtime values.

        This helper is where Phase 1 bridges Python's flexible annotation model
        into the smaller set of shapes that Melder's requirement classifier
        understands. The goal is not perfect typing evaluation; the goal is to
        turn obvious forward references and generic expressions into stable
        objects when possible so the classifier can make truthful DI decisions.

        Resolution strategy:
            * For class targets, inspect the annotations of the constructor the signature comes from
              (`_constructor_of`), and resolve its names where it is written: its module and the body of the class that
              holds it, not those of the class that inherits it (GitHub #390).
            * A dataclass's generated "__init__" gets each field's annotation resolved where the field is declared
              (GitHub #573).
            * Acquire raw annotations with Python 3.14 FORWARDREF format so
              unavailable TYPE_CHECKING-only imports remain reference values.
            * Prefer "inspect.get_annotations(..., eval_str=True)" so string
              annotations and forward refs resolve through the target's module
              and local namespace.
            * Fall back to partially evaluated annotations when full evaluation
              fails, preserving unresolved names for existing DI normalization.
            * Run a final normalization pass so nested string or generic
              fragments can still be simplified when partial resolution
              succeeded.

        Failure posture:
            Annotation resolution is best-effort. This method intentionally does
            not raise when annotation evaluation fails; unresolved values are
            carried forward so classification can degrade conservatively instead
            of breaking Phase 1.

        Args:
            call_target:
                The class or callable whose parameter annotations should be
                normalized for Phase 1.

        Returns:
            Dict[str, Any]:
                Mapping of a parameter name to the best normalized annotation value
                Phase 1 could derive for that parameter.
        """
        if call_target is None:
            return {}

        is_class_target = inspect.isclass(call_target)
        owner: Optional[type] = None
        if is_class_target:
            annotation_target, owner = self._constructor_of(call_target)
        else:
            annotation_target = call_target

        raw_annotations: Optional[dict[str, Any]]
        try:
            # Direct __annotations__ access evaluates deferred annotations and
            # raises before the normalizer can handle a TYPE_CHECKING-only name.
            raw_annotations = get_annotations(annotation_target, format=Format.FORWARDREF)
        except AttributeError:
            raw_annotations = None

        try:
            get_annotations_fn = inspect.get_annotations
            get_annotations_module = get_annotations_fn.__module__
        except AttributeError:
            get_annotations_module = None
        use_custom_get_annotations = get_annotations_module != "inspect"

        if not raw_annotations:
            if not use_custom_get_annotations:
                return {}

        if raw_annotations:
            needs_resolution = False
            for annotation in raw_annotations.values():
                if self._annotation_needs_resolution(annotation):
                    needs_resolution = True
                    break

            if not needs_resolution and not use_custom_get_annotations:
                return raw_annotations

        if owner is not None and self._is_generated_dataclass_init(annotation_target, owner):
            return self._resolve_field_annotations(owner, raw_annotations or {})

        globalns, localns = self._namespaces(annotation_target, owner)
        annotations = self._evaluated_annotations(annotation_target, globalns, localns)

        normalized: Dict[str, Any] = {}
        for name, annotation in annotations.items():
            normalized[name] = self._normalize_annotation(
                annotation=annotation,
                globalns=globalns,
                localns=localns,
            )

        return normalized

    def _namespaces(self, written_in: Any, holder: Optional[type]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Return the global and local names an annotation is resolved in: those of the place it is written.

        Contract:
            - For a constructor or a field, the module and the body of the class that holds it; the function's own
              globals count first, and what a generated function (a NamedTuple's) lacks comes from the class's module.
            - For a plain function, its globals.
            - Builtins, "typing" and the typing aliases are added where the names lack them.

        Args:
            written_in:
                The function the annotations belong to, or None for a field.
            holder:
                The class that holds it, or None for a plain function.

        Returns:
            Tuple[Dict[str, Any], Dict[str, Any]]: Fresh global and local namespaces.
        """
        function_globals: Dict[str, Any] = getattr(written_in, "__globals__", None) or {}
        if holder is not None:
            module = inspect.getmodule(holder)
            globalns = dict(getattr(module, "__dict__", {}) if module else {})
            globalns.update((name, value) for name, value in function_globals.items() if name != "__builtins__")
            localns: Dict[str, Any] = dict(vars(holder))
        else:
            globalns = dict(function_globals)
            localns = {}

        if "__builtins__" not in globalns:
            globalns["__builtins__"] = builtins

        # Ensure the typing module is accessible for "typing.Any" style annotations.
        if "typing" not in globalns:
            globalns["typing"] = typing
        for name, value in self._TYPING_ALIASES.items():
            if name not in globalns:
                globalns[name] = value
        return globalns, localns

    def _evaluated_annotations(
            self,
            target: Any,
            globalns: Dict[str, Any],
            localns: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Return a function's or a class's own annotations, evaluated where possible.

        Contract:
            - Best-effort: text is evaluated; when that fails, unresolved names stay as references; when that fails
              too, the mapping is empty. Nothing is raised.

        Args:
            target:
                The function or class whose annotations are read.
            globalns:
                Global names to evaluate in.
            localns:
                Local names to evaluate in.

        Returns:
            Dict[str, Any]: The annotations by name.
        """
        try:
            return inspect.get_annotations(target, eval_str=True, globals=globalns, locals=localns)
        except Exception:
            try:
                return inspect.get_annotations(
                    target,
                    eval_str=False,
                    globals=globalns,
                    locals=localns,
                    format=Format.FORWARDREF,
                )
            except Exception:
                return {}

    def _is_generated_dataclass_init(self, function: Any, owner: Optional[type]) -> bool:
        """
        Return whether a constructor is the "__init__" that "dataclasses" wrote for the class that holds it.

        Contract:
            - "dataclasses" compiles it inside its own "__create_fn__", which its code object still names; a filename
              can't tell, because a module made from source has the same one.

        Args:
            function:
                The constructor, from "_constructor_of".
            owner:
                The class that holds it.

        Returns:
            bool: True for a generated dataclass "__init__"; False for one written by hand.
        """
        return (
            owner is not None
            and "__dataclass_fields__" in vars(owner)
            and isinstance(function, types.FunctionType)
            and function.__code__.co_qualname.startswith("__create_fn__.")
        )

    def _resolve_field_annotations(self, owner: type, raw_annotations: Dict[str, Any]) -> Dict[str, Any]:
        """
        Resolve a generated dataclass "__init__"'s annotations where each field is declared (GitHub #573).

        Contract:
            - A parameter's annotation is read from the first class along the MRO whose own annotations name it, in
              that class's module and body; a name no class annotates stays with the dataclass that holds the
              constructor.

        Args:
            owner:
                The dataclass that holds the generated "__init__".
            raw_annotations:
                The constructor's annotations.

        Returns:
            Dict[str, Any]: The normalized annotation by parameter name.
        """
        read: Dict[type, Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]] = {}
        resolved: Dict[str, Any] = {}
        for name, annotation in raw_annotations.items():
            declaring = next((base for base in inspect.getmro(owner)
                              if name in get_annotations(base, format=Format.FORWARDREF)), owner)
            if declaring not in read:
                globalns, localns = self._namespaces(None, declaring)
                read[declaring] = (self._evaluated_annotations(declaring, globalns, localns), globalns, localns)
            annotations, globalns, localns = read[declaring]
            resolved[name] = self._normalize_annotation(
                annotation=annotations.get(name, annotation),
                globalns=globalns,
                localns=localns,
            )
        return resolved

    def _constructor_of(self, call_target: type) -> Tuple[Any, type]:
        """
        Return the function `inspect.signature` reads a class's signature from, and the class that holds it.

        Contract:
            - A `__call__` of Python code on a metaclass; else the first class along the MRO with a `__new__` or an
              `__init__` of Python code, `__new__` first in one class, as `inspect` chooses.
            - The function is unwrapped (`functools.wraps`), as the signature is.
            - Without one, the class's `__init__` as Python gives it, held by the class itself.

        Args:
            call_target:
                The class being analyzed.

        Returns:
            Tuple[Any, type]: The constructor and the class whose namespace holds it.
        """
        holders = [(meta, "__call__") for meta in inspect.getmro(type(call_target))]
        holders += [(base, name) for base in inspect.getmro(call_target) for name in ("__new__", "__init__")]
        for holder, name in holders:
            method = vars(holder).get(name)
            written = None if method is None else inspect.unwrap(method)
            if isinstance(written, types.FunctionType):
                return written, holder
        return getattr(call_target, "__init__", call_target), call_target

    def _is_simple_annotation_name(self, text: str) -> bool:
        """
        Return True if the annotation string is a simple name or dotted path.

        Purpose:
            Fast-path name-like strings that do not require AST parsing.
        Contract:
            - Rejects expressions containing subscripts, unions, or whitespace.
            - Rejects literal constants like "None", "True", and "False".
            - Accepts dotted identifier paths (e.g. "pkg.TypeName").
        Args:
            text:
                Raw annotation string.
        Returns:
            bool: True if the string is a simple name/path.
        """
        if not text:
            return False
        if text.strip() != text:
            return False
        if text in ("None", "True", "False"):
            return False
        if any(token in text for token in ("[", "]", "|", ",", " ", "(", ")", "{", "}", "=")):
            return False
        parts = text.split(".")
        for part in parts:
            if not part or not part.isidentifier():
                return False
        return True

    def _resolve_annotation_name(
            self,
            name: str,
            globalns: Dict[str, Any],
            localns: Dict[str, Any],
    ) -> Optional[Any]:
        """
        Resolve a forward-ref name token against the provided namespaces.

        Args:
            name:
                The forward-ref token (e.g. "MyType" or "pkg.MyType").
            globalns:
                Module-level globals used for resolution.
            localns:
                Local namespace for class-level symbols.

        Returns:
            Optional[Any]:
                The resolved object if found, otherwise "None".
        """
        if name in localns:
            return localns[name]

        if name in globalns:
            return globalns[name]

        builtins_obj = globalns.get("__builtins__")
        if isinstance(builtins_obj, dict):
            if name in builtins_obj:
                return builtins_obj[name]
        elif builtins_obj is not None and hasattr(builtins_obj, name):
            return getattr(builtins_obj, name)

        if "." in name:
            root_name, *rest = name.split(".")
            root = self._resolve_annotation_name(root_name, globalns, localns)
            if root is None:
                return None
            current = root
            for attr in rest:
                if not hasattr(current, attr):
                    return None
                current = getattr(current, attr)
            return current

        return None

    def _parse_annotation_expression(
            self,
            text: str,
            globalns: Dict[str, Any],
            localns: Dict[str, Any],
    ) -> Tuple[bool, Any]:
        """
        Parse a string annotation expression into a normalized object.

        This supports a safe subset of expression forms:
            - Name and attribute references (``Foo``, ``typing.List``).
            - Subscripted generics (``list[Foo]``, ``Optional[Foo]``).
            - Union via "|" (``Foo | None``).

        Args:
            text:
                The raw annotation string.
            globalns:
                Namespace used for resolution.
            localns:
                Namespace used for resolution.

        Returns:
            Tuple[bool, Any]:
                A tuple of (success, value). If parsing fails, success is False.
        """
        try:
            parsed = ast.parse(text, mode="eval")
        except SyntaxError:
            return False, None

        sentinel = object()
        resolved = self._resolve_annotation_node(
            node=parsed.body,
            globalns=globalns,
            localns=localns,
            sentinel=sentinel,
        )
        if resolved is sentinel:
            return False, None
        return True, resolved

    def _resolve_annotation_node(
            self,
            *,
            node: ast.AST,
            globalns: Dict[str, Any],
            localns: Dict[str, Any],
            sentinel: object,
    ) -> Any:
        """
        Resolve a parsed annotation AST node into a runtime object.

        Args:
            node:
                AST node representing part of the annotation expression.
            globalns:
                Namespace used for resolution.
            localns:
                Namespace used for resolution.
            sentinel:
                Sentinel used to signal unsupported nodes.

        Returns:
            Any:
                The resolved annotation object, or the sentinel if unsupported.
        """
        if isinstance(node, ast.Name):
            resolved = self._resolve_annotation_name(node.id, globalns, localns)
            return resolved if resolved is not None else node.id

        if isinstance(node, ast.Constant):
            return node.value

        if isinstance(node, ast.Attribute):
            base = self._resolve_annotation_node(
                node=node.value,
                globalns=globalns,
                localns=localns,
                sentinel=sentinel,
            )
            if base is sentinel:
                return sentinel
            if isinstance(base, str):
                return f"{base}.{node.attr}"
            if hasattr(base, node.attr):
                return getattr(base, node.attr)
            return sentinel

        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            left = self._resolve_annotation_node(
                node=node.left,
                globalns=globalns,
                localns=localns,
                sentinel=sentinel,
            )
            right = self._resolve_annotation_node(
                node=node.right,
                globalns=globalns,
                localns=localns,
                sentinel=sentinel,
            )
            if left is sentinel or right is sentinel:
                return sentinel
            return Union[left, right]

        if isinstance(node, ast.Subscript):
            container = self._resolve_annotation_node(
                node=node.value,
                globalns=globalns,
                localns=localns,
                sentinel=sentinel,
            )
            if container is sentinel:
                return sentinel

            slice_node = node.slice
            if isinstance(slice_node, ast.Tuple):
                args_nodes = slice_node.elts
            else:
                args_nodes = [slice_node]

            args: List[Any] = []
            for arg_node in args_nodes:
                arg_value = self._resolve_annotation_node(
                    node=arg_node,
                    globalns=globalns,
                    localns=localns,
                    sentinel=sentinel,
                )
                if arg_value is sentinel:
                    return sentinel
                args.append(arg_value)

            return self._build_subscripted_annotation(
                container=container,
                args=tuple(args),
                sentinel=sentinel,
            )

        return sentinel

    def _build_subscripted_annotation(
            self,
            *,
            container: Any,
            args: Tuple[Any, ...],
            sentinel: object,
    ) -> Any:
        """
        Build a subscripted annotation from a container and args.

        Args:
            container:
                The container type or alias (e.g. list, typing.List).
            args:
                The resolved subscript arguments.
            sentinel:
                Sentinel used to indicate unsupported containers.

        Returns:
            Any:
                The constructed annotation, or the sentinel if unsupported.
        """
        if not args:
            return sentinel

        if container in (list, typing.List):
            if len(args) == 1:
                return list.__class_getitem__(args[0])
            return sentinel

        if container in (set, typing.Set):
            if len(args) == 1:
                return set.__class_getitem__(args[0])
            return sentinel

        if container in (frozenset, typing.FrozenSet):
            if len(args) == 1:
                return frozenset.__class_getitem__(args[0])
            return sentinel

        if container in (dict, typing.Dict):
            if len(args) == 2:
                return dict.__class_getitem__((args[0], args[1]))
            return sentinel

        if container in (tuple, typing.Tuple):
            if len(args) == 2 and args[1] is Ellipsis:
                return tuple.__class_getitem__((args[0], Ellipsis))
            return tuple.__class_getitem__(args)

        if container in (typing.Optional, Optional):
            if len(args) == 1:
                return Union[args[0], type(None)]
            return sentinel

        if container in (typing.Union, Union):
            return Union[args]

        if hasattr(container, "__class_getitem__"):
            try:
                if len(args) == 1:
                    return container.__class_getitem__(args[0])
                return container.__class_getitem__(args)
            except Exception:
                return sentinel

        return sentinel

    def _normalize_annotation(
            self,
            *,
            annotation: Any,
            globalns: Dict[str, Any],
            localns: Dict[str, Any],
    ) -> Any:
        """
        Normalize a single annotation by resolving forward references.

        This resolves:
            - String tokens that map to known globals/locals.
            - "typing.ForwardRef" objects to their underlying names or types.
            - Nested generic arguments where possible (e.g. list[ "Foo"]).

        Args:
            annotation:
                The raw annotation value.
            globalns:
                Namespace used for resolution.
            localns:
                Namespace used for resolution.

        Returns:
            Any:
                The normalized annotation object.
        """
        if annotation is None:
            return None

        if isinstance(annotation, str):
            if self._is_simple_annotation_name(annotation):
                resolved = self._resolve_annotation_name(annotation, globalns, localns)
                return resolved if resolved is not None else annotation
            parsed, resolved_expr = self._parse_annotation_expression(
                annotation,
                globalns,
                localns,
            )
            if parsed:
                if isinstance(resolved_expr, str):
                    resolved = self._resolve_annotation_name(
                        resolved_expr,
                        globalns,
                        localns,
                    )
                    return resolved if resolved is not None else resolved_expr
                return self._normalize_annotation(
                    annotation=resolved_expr,
                    globalns=globalns,
                    localns=localns,
                )
            resolved = self._resolve_annotation_name(annotation, globalns, localns)
            return resolved if resolved is not None else annotation

        if isinstance(annotation, typing.ForwardRef):
            name = annotation.__forward_arg__
            resolved = self._resolve_annotation_name(name, globalns, localns)
            return resolved if resolved is not None else name

        origin = get_origin(annotation)
        if origin is None:
            return annotation

        args = get_args(annotation)
        if not args:
            return annotation

        normalized_args = tuple(
            self._normalize_annotation(
                annotation=arg,
                globalns=globalns,
                localns=localns,
            )
            for arg in args
        )

        return self._rebuild_annotation(
            annotation=annotation,
            origin=origin,
            args=normalized_args,
        )

    def _rebuild_annotation(
            self,
            *,
            annotation: Any,
            origin: Any,
            args: Tuple[Any, ...],
    ) -> Any:
        """
        Attempt to rebuild a parametrized annotation with normalized args.

        If the origin does not support reconstruction, the original
        annotation is returned unchanged.

        Args:
            annotation:
                The original annotation object.
            origin:
                The origin type from: func:`typing.get_origin`.
            args:
                Normalized argument tuple.

        Returns:
            Any:
                The rebuilt annotation, or the original if unsupported.
        """
        if not args:
            return annotation

        if origin is list and len(args) == 1:
            return list.__class_getitem__(args[0])

        if origin is set and len(args) == 1:
            return set.__class_getitem__(args[0])

        if origin is frozenset and len(args) == 1:
            return frozenset.__class_getitem__(args[0])

        if origin is dict and len(args) == 2:
            return dict.__class_getitem__((args[0], args[1]))

        if origin is tuple:
            if len(args) == 2 and args[1] is Ellipsis:
                return tuple.__class_getitem__((args[0], Ellipsis))
            return tuple.__class_getitem__(args)

        if origin is Union or origin is types.UnionType:
            return Union[args]

        return annotation

    def _build_parameter_requirements(
            self,
            *,
            call_target: Any,
            cancel_event: Optional[CancellationEvent],
    ) -> List[SpellParameterRequirement]:
        """
        Convert the inspected callable signature into ordered requirement records.

        This is the core Phase 1 transformation for a normal spell. It walks the
        chosen call target once, preserves Python signature order, and emits one: class:`SpellParameterRequirement` per visible parameter so later phases
        can reason about sockets without re-inspecting the callable.

        The emitted records intentionally preserve both Python-level facts and
        Melder-specific classification:

            * Python-level facts: parameter order, kind, default presence, raw
              or normalized annotation, and keyword-only or vararg flags.
            * Melder-level facts: whether the parameter is optional for DI,
              whether it should be ignored by DI, whether it requests a single
              dependency, a collection, or an explicit contract object, and any
              carried "SpellMap" default.

        Non-DI boilerplate parameters such as "self", "cls", "*args", and
        "**kwargs" still produce requirement rows, but they are explicitly
        marked with: data:`ParameterDIShape.IGNORE` so later phases can keep the
        original callable shape without trying to satisfy those parameters from
        DI.

        Fresh signatures use Python 3.14 FORWARDREF format, matching the
        bind-time signature cache. An unavailable annotation name remains a
        dependency candidate; it never becomes an empty parameter list merely
        because its import was guarded by TYPE_CHECKING.

        Args:
            call_target:
                The callable or class surface selected for signature inspection.
            cancel_event:
                Optional cancellation token checked between parameters.

        Returns:
            list[SpellParameterRequirement]:
                Ordered requirement records mirroring the target signature.
        """
        # Borrow the bind-time Signature when it provably targets the same
        # object: `_build_class_profile` already computed
        # `inspect.signature(cls)` for the v4 `init_signature`, and for class
        # spells the finder's call target IS that class object
        # (`_resolve_call_target`). Signature objects are immutable, so
        # sharing is thread-safe; the identity guard makes the reuse exact.
        signature = self._borrow_bind_time_signature(call_target)
        if signature is None:
            try:
                signature = inspect.signature(call_target, annotation_format=Format.FORWARDREF)
            except (TypeError, ValueError):
                # Some exotic / builtin callables may not expose a usable signature.
                # In that case, we treat them as having no DI-visible parameters.
                return []

        requirements: List[SpellParameterRequirement] = []
        needs_resolution = self._should_resolve_annotations(
            call_target=call_target,
            signature=signature,
        )
        if needs_resolution:
            resolved_annotations = self._resolve_parameter_annotations(call_target)
        else:
            resolved_annotations = {}

        for index, (param_name, parameter) in enumerate(signature.parameters.items()):
            self._throw_if_cancelled(cancel_event)

            is_var_positional = parameter.kind is inspect.Parameter.VAR_POSITIONAL
            is_var_keyword = parameter.kind is inspect.Parameter.VAR_KEYWORD
            is_keyword_only = parameter.kind is inspect.Parameter.KEYWORD_ONLY

            has_default = parameter.default is not inspect.Parameter.empty
            default_value = parameter.default if has_default else None

            has_annotation = parameter.annotation is not inspect.Parameter.empty
            raw_annotation = parameter.annotation if has_annotation else None
            if needs_resolution:
                annotation = resolved_annotations.get(param_name, raw_annotation)
            else:
                annotation = raw_annotation

            # Non-DI shapes and boilerplate parameters.
            if param_name in ("self", "cls") or is_var_positional or is_var_keyword:
                di_shape = ParameterDIShape.IGNORE
                is_optional = True  # DI never satisfies these.
                collection_element_annotation = None
                spellmap_default = None
            else:
                (
                    di_shape,
                    is_optional,
                    collection_element_annotation,
                    spellmap_default,
                ) = self._classify_parameter(
                    param_name=param_name,
                    annotation=annotation,
                    has_annotation=has_annotation,
                    default_value=default_value,
                    has_default=has_default,
                )

            requirement = SpellParameterRequirement(
                name=param_name,
                position=index,
                kind=parameter.kind,
                annotation=annotation,
                default_value=default_value,
                has_default=has_default,
                is_var_positional=is_var_positional,
                is_var_keyword=is_var_keyword,
                is_keyword_only=is_keyword_only,
                is_optional=is_optional,
                di_shape=di_shape,
                collection_element_annotation=collection_element_annotation,
                spellmap_default=spellmap_default,
            )
            requirements.append(requirement)

        return requirements

    def _classify_parameter(
            self,
            *,
            param_name: str,
            annotation: Any,
            has_annotation: bool,
            default_value: Any,
            has_default: bool,
    ) -> Tuple[ParameterDIShape, bool, Any, Optional[SpellMap]]:
        """
        Classify one parameter into Melder's Phase 1 DI-shape model.

        This method defines the precedence rules that later phases are allowed
        to trust. Its output decides whether a parameter participates in DI at
        all, whether it expects a single provider or a collection, and whether
        an explicit contract or default object overrides normal
        annotation-based inference.

        Precedence order:
            1. "SpellContract" defaults win first because the
               parameter is explicitly asking for a spell contract object.
            2. "SpellMap" defaults win over annotations because an explicit
               map is a stronger statement than an inferred type-based lookup.
            3. Any other explicit Python default makes the parameter PLAIN,
               preserving the selected value even when a provider is registered.
               Presence, not truthiness, decides this: None, False and 0 count.
            4. Missing annotations fall back to: data:`ParameterDIShape.PLAIN`.
            5. Optional wrappers are removed only far enough to inspect the
               underlying dependency shape.
            6. "list[T]" becomes: data:`ParameterDIShape.COLLECTION_BY_ANNOTATION` when "T"
               looks like a DI candidate.
            7. A remaining DI-eligible annotation becomes: data:`ParameterDIShape.SINGLE_BY_ANNOTATION`.
            8. Everything else stays: data:`ParameterDIShape.PLAIN`.

        Ordinary defaults retain their annotation and value in the requirement
        record; PLAIN only prevents automatic provider selection. Parameters
        without defaults keep the existing annotation-based inference rules.

        The returned "is_optional" flag answers a Melder-specific question:
        can Phase 1 treat failure to supply this dependency as acceptable
        because the signature or explicit default already provides a fallback?

        Args:
            param_name:
                Parameter name retained for parity with future diagnostics.
            annotation:
                Raw or normalized annotation chosen for classification.
            has_annotation:
                Whether the parameter has an explicit annotation.
            default_value:
                Raw default object from the Python signature.
            has_default:
                Whether a default value is present.

        Returns:
            tuple:
                "(di_shape, is_optional, collection_element_annotation,
                spellmap_default)" where the extra values carry the additional
                metadata later phases need for collection resolution or explicit
                SpellMap fallback handling.
        """
        # Contract defaults are explicit sockets controlled by dynamic flows.
        # They take precedence over normal DI hints.
        if has_default and isinstance(default_value, SpellContract):
            return (
                ParameterDIShape.SPELL_CONTRACT,
                True,   # logically optional - the contract object itself is fallback
                None,
                None,
            )

        # SpellMap default has top priority among "normal" DI hints: explicit beats implicit.
        if has_default and isinstance(default_value, SpellMap):
            return (
                ParameterDIShape.SPELLMAP_DEFAULT,
                True,
                None,
                default_value,
            )

        # The caller already selected an ordinary Python default. Preserve it
        # instead of creating an inferred dependency that overrides it or fails
        # when no provider exists. Explicit DI descriptors were handled above.
        if has_default:
            return ParameterDIShape.PLAIN, True, None, None

        # If there is no annotation at all, we can't infer DI.
        if not has_annotation or annotation is None:
            return ParameterDIShape.PLAIN, has_default, None, None

        # Unwrap Optional[T] / Union[T, None] / T | None first.
        origin = get_origin(annotation)
        args = get_args(annotation)
        (
            base_annotation,
            is_optional,
            base_origin,
            base_args,
        ) = self._unwrap_optional(
            annotation=annotation,
            origin=origin,
            args=args,
        )

        # Detect list[T] collections.
        if base_origin is list and len(base_args) == 1:
            element_annotation = base_args[0]
            # Only treat as DI if the element looks like a DI candidate.
            if self._looks_like_di_target(element_annotation):
                return (
                    ParameterDIShape.COLLECTION_BY_ANNOTATION,
                    is_optional or has_default,
                    element_annotation,
                    None,
                )

        # Single-type DI by annotation (class/Protocol/etc.).
        if self._looks_like_di_target(base_annotation):
            return (
                ParameterDIShape.SINGLE_BY_ANNOTATION,
                is_optional or has_default,
                None,
                None,
            )

        # Everything else is plain.
        return ParameterDIShape.PLAIN, is_optional or has_default, None, None

    def _unwrap_optional(
            self,
            *,
            annotation: Any,
            origin: Any,
            args: Tuple[Any, ...],
    ) -> Tuple[Any, bool, Any, Tuple[Any, ...]]:
        """
        Strip the "None" wrapper from optional annotations for classification.

        Phase 1 cares about two separate facts:

            * whether the parameter is optional for DI purposes
            * what the underlying dependency shape looks like once "None" is
              removed from the type expression

        This helper splits those concerns. For simple optional shapes it returns
        the inner dependency annotation plus "is_optional=True". For broader
        multi-type unions it still records the parameter as optional but keeps
        the original union intact so the classifier does not pretend it can
        fully understand or simplify the remaining alternatives.

        Returns:
            Tuple[Any, bool, Any, Tuple[Any, ...]]:
                "(base_annotation, is_optional, base_origin, base_args)" for
                the classifier's next stage.
        """
        base_annotation = annotation
        is_optional = False
        if origin in (Union, types.UnionType) and args:
            has_none = False
            non_none_args: List[Any] = []
            for arg in args:
                if isinstance(arg, typing.ForwardRef):
                    arg_value = arg.__forward_arg__
                else:
                    arg_value = arg

                if arg_value is type(None):
                    has_none = True
                else:
                    non_none_args.append(arg_value)

            if has_none:
                is_optional = True
                if len(non_none_args) == 1:
                    base_annotation = non_none_args[0]
                # Multiple non-None types - still optional, but we cannot
                # simplify the union further here.
                else:
                    base_annotation = annotation

        if base_annotation is annotation:
            return base_annotation, is_optional, origin, args

        base_origin = get_origin(base_annotation)
        base_args = get_args(base_annotation)
        return base_annotation, is_optional, base_origin, base_args

    def _looks_like_di_target(self, annotation: Any) -> bool:
        """
        Apply a conservative heuristic for "does this annotation look injectable?"

        This is intentionally a Phase 1 heuristic, not a full-resolution engine.
        The method leans conservative for builtin scalar values and permissive
        for user-defined interfaces or classes because later phases can still
        reject an unsatisfied dependency, but a false negative here would erase
        a socket from the requirements artifact entirely.

        Current policy:
            * "typing.Any" and builtin scalar or object shapes are not treated
              as DI targets.
            * Forward refs and unresolved strings remain eligible because the
              annotation-normalization step may resolve them into user types.
            * Non-builtin classes, ABC-like interfaces, and Protocol-like types
              are treated as DI candidates.

        Returns:
            bool:
                True when Phase 1 should treat the annotation as a possible DI
                socket, otherwise False.
        """
        if annotation is typing.Any:
            return False

        if annotation in (int, float, str, bool, bytes, bytearray, complex, object, type(None)):
            return False

        if isinstance(annotation, typing.ForwardRef):
            return True

        # String annotations will be resolved later; treat them as potential DI.
        if isinstance(annotation, str):
            return True

        # For things that behave like classes, use module heuristics.
        if inspect.isclass(annotation):
            module_name = getattr(annotation, "__module__", "")
            if module_name == "builtins":
                return False
            # Typing / Protocol / ABCs / user code - all fair game here.
            return True

        # Anything else - e.g. typing.Any, typing.Callable, etc. - is
        # currently treated as non-DI. We can refine this later if needed.
        return False
