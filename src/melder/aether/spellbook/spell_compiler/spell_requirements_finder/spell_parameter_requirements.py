import inspect
import threading
import types
import typing
from typing import TYPE_CHECKING, Any, Dict, List, Optional, ClassVar, Tuple, Union



# Melder imports
from melder.aether.spellbook.spell_compiler.shared_assets.codegen_signature import CodegenSignature
from melder.aether.spellbook.spell_compiler.spell_requirements_finder.parameter_di_shape import (
    ParameterDIShape,
)
from melder.utilities.general_base.cleanable import Cleanable
from melder.utilities.helpers.general_helpers import SpellInputUtils
if TYPE_CHECKING:
    from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
    from melder.aether.conduit.meld.contracts.spell_map import SpellMap

class SpellParameterRequirement(Cleanable):
    """
    Phase 1 description of a **single constructor parameter** for a spell.

    This is intentionally **read-only-ish** and lightweight. It captures just
    enough to drive later phases (symbolic graphs, DAG construction, actual
    resolution) without doing any heavy lookups here.

    It does **not** perform any resolution:

        * No spellbook lookups.
        * No existence policy decisions.
        * No DAG or graph construction.

    It only describes:

        * The raw parameter signature shape (name, position, kind, default).
        * How DI *might* satisfy it (via type-hint, SpellMap, collection).
        * Optionality and element type info for collections.
        * What it asks for, as one text (`meaning`, 0.2.8361). Saved plans are checked by it.

    Registration:
        MELDER KERNEL - guarded. A per-parameter compiler artifact constructed by
        `SpellRequirementsFinder`; it is never bound as a spell.

    Subsystem Context:
        The element type of the `spell_requirements_finder` trio:
        `SpellRequirements` holds an ordered sequence of these, and each one
        carries a `ParameterDIShape` describing how DI should satisfy it.

    System Context:
        A Phase-1 (requirements extraction) artifact of the conjure pipeline. It
        feeds Phase 2 (symbolic graph) and Phase 3 (DAG) but performs no spellbook
        lookups, no existence decisions, and no graph construction itself.
        At each conjure, `StructuralSnapshot.world_stamp` reads what the parameters
        mean, to see whether the plans of an earlier run still fit.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Phase-1 descriptor for ONE constructor parameter: name, position,
        kind, annotation, default, plus its ParameterDIShape and any collection-element or
        SpellMap detail. Read-only capture - it resolves nothing.
    """
    __slots__ = Cleanable.__slots__ + [
        "_lock",
        "_name",
        "_position",
        "_kind",
        "_annotation",
        "_default_value",
        "_has_default",
        "_is_var_positional",
        "_is_var_keyword",
        "_is_keyword_only",
        "_is_optional",
        "_di_shape",
        "_collection_element_annotation",
        "_spellmap_default",
    ]

    def __init__(
            self,
            *,
            name: str,
            position: int,
            kind: inspect._ParameterKind,
            annotation: Any,
            default_value: Any,
            has_default: bool,
            is_var_positional: bool,
            is_var_keyword: bool,
            is_keyword_only: bool,
            is_optional: bool,
            di_shape: ParameterDIShape,
            collection_element_annotation: Any = None,
            spellmap_default: Optional[SpellMap] = None,
    ) -> None:
        """
        Initialize one phase-1 parameter requirement descriptor.

        Args:
            name:
                Parameter name from the inspected signature.
            position:
                Positional index within the inspected callable signature.
            kind:
                Raw `inspect.Parameter.kind` value.
            annotation:
                Effective annotation object for the parameter.
            default_value:
                Raw default value from the signature.
            has_default:
                Whether the signature exposes a default value.
            is_var_positional:
                Whether the parameter is `*args`.
            is_var_keyword:
                Whether the parameter is `**kwargs`.
            is_keyword_only:
                Whether the parameter is keyword-only.
            is_optional:
                Whether the parameter is logically optional from the DI point
                of view.
            di_shape:
                Phase-1 DI classification for the parameter.
            collection_element_annotation:
                Optional collection element annotation when the parameter
                expects a collection.
            spellmap_default:
                Optional default `SpellMap` when the parameter uses the
                explicit spell-map shape.

        Returns:
            None.
        """
        Cleanable.__init__(self)

        if not name:
            raise ValueError("Parameter name must be a non-empty string.")

        self._lock: threading.RLock = threading.RLock()

        self._name: str = name
        self._position: int = position
        self._kind: inspect._ParameterKind = kind
        self._annotation: Any = annotation
        self._default_value: Any = default_value
        self._has_default: bool = has_default
        self._is_var_positional: bool = is_var_positional
        self._is_var_keyword: bool = is_var_keyword
        self._is_keyword_only: bool = is_keyword_only
        self._is_optional: bool = is_optional
        self._di_shape: ParameterDIShape = di_shape
        self._collection_element_annotation: Any = collection_element_annotation
        self._spellmap_default: Optional[SpellMap] = spellmap_default

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def cleanup(self) -> None:
        """
        Deterministically tear down this requirement descriptor.

        We do **not** mutate any external state or the original callable; we
        only drop references held by this object so it can be GC'ed cleanly.
        """
        if self._cleaned:
            return
        with self._lock:
            if self._cleaned:
                return
            self._cleaned = True
            self._position = -1
            self._has_default = False
            self._is_var_positional = False
            self._is_var_keyword = False
            self._is_keyword_only = False
            self._is_optional = False

            del self._name
            del self._kind
            del self._annotation
            del self._default_value
            del self._di_shape
            del self._collection_element_annotation
            del self._spellmap_default
        del self._lock

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        """
        Return the parameter name from the inspected signature.
        """
        self.check_cleaned()
        return self._name

    @property
    def position(self) -> int:
        """
        Return the parameter's positional index within the inspected signature.
        """
        self.check_cleaned()
        return self._position

    @property
    def kind(self) -> inspect._ParameterKind:
        """
        Return the raw `inspect.Parameter.kind` classification.
        """
        self.check_cleaned()
        return self._kind

    @property
    def annotation(self) -> Any:
        """
        The **effective** annotation object as seen on the callable.

        This may be a ``typing`` object, a bare class, or a string if
        forward references could not be resolved. Phase 1 attempts to
        resolve forward references so DI can match real types.
        """
        self.check_cleaned()
        return self._annotation

    @property
    def default_value(self) -> Any:
        """
        Raw default value from the signature, if present.

        For DI classification, the important special case is when this is a
        :class:`SpellMap`, in which case :attr:`di_shape` will be
        :data:`ParameterDIShape.SPELLMAP_DEFAULT`.
        """
        self.check_cleaned()
        return self._default_value

    @property
    def has_default(self) -> bool:
        """
        Return whether the parameter exposes a default value in the signature.
        """
        self.check_cleaned()
        return self._has_default

    @property
    def is_var_positional(self) -> bool:
        """
        Return whether the parameter represents `*args`.
        """
        self.check_cleaned()
        return self._is_var_positional

    @property
    def is_var_keyword(self) -> bool:
        """
        Return whether the parameter represents `**kwargs`.
        """
        self.check_cleaned()
        return self._is_var_keyword

    @property
    def is_keyword_only(self) -> bool:
        """
        Return whether the parameter is keyword-only.
        """
        self.check_cleaned()
        return self._is_keyword_only

    @property
    def is_optional(self) -> bool:
        """
        True if the parameter is **logically optional** from a DI perspective.

        This is inferred from annotation forms like ``Optional[T]`` or
        ``Union[T, None]`` or ``T | None``.

        Note:
            This says nothing about how overrides behave; it's just what the
            callable's signature implies.
        """
        self.check_cleaned()
        return self._is_optional

    @property
    def di_shape(self) -> ParameterDIShape:
        """
        How DI is expected to satisfy this parameter (if at all).

        See :class:`ParameterDIShape` for semantics.
        """
        self.check_cleaned()
        return self._di_shape

    @property
    def collection_element_annotation(self) -> Any:
        """
        If :attr:`di_shape` is :data:`ParameterDIShape.COLLECTION_BY_ANNOTATION`,
        this holds the element annotation (e.g. ``IMyHandler`` for
        ``list[IMyHandler]``).

        Otherwise this is ``None``.
        """
        self.check_cleaned()
        return self._collection_element_annotation

    @property
    def spellmap_default(self) -> Optional[SpellMap]:
        """
        If :attr:`di_shape` is :data:`ParameterDIShape.SPELLMAP_DEFAULT`, this
        holds the default :class:`SpellMap` instance.

        Otherwise this is ``None``.
        """
        self.check_cleaned()
        return self._spellmap_default

    # ------------------------------------------------------------------
    # What the parameter means
    # ------------------------------------------------------------------

    def meaning(self) -> str:
        """
        Say in one text what this parameter asks for.

        Purpose:
            A plan of an earlier run is right only while every parameter means what it meant then. The code of a class
            holds the name `Storage`, and not which class that is. A `SpellMap` counts there only as "a SpellMap". So
            neither the spell_id nor the binding hash notices when one of them means something else.
            `StructuralSnapshot.world_stamp` takes this text in for that (0.2.8361, GitHub #464).

        Contract:
            - The parameter's name, its `di_shape`, and a "?" when it may stay empty.
            - Then, for a class or a Protocol that is looked up, its module and qualified name. For a list, those of
              its elements.
            - For a `SpellMap` or a `SpellContract`, what it names and what its `override` hands over
              (`_descriptor_meaning`).
            - Nothing more for any other parameter. Its default is code, and the spell_id covers that.
            - The same program gives the same text in every process. No address of an object is in it.
            - Looks nothing up and resolves nothing.

        Returns:
            str: The text. It can hold the plain values of an `override`, so it is only hashed, and never saved, logged
                or shown.

        Raises:
            RuntimeError: If this requirement has been cleaned.
        """
        self.check_cleaned()
        shape = self._di_shape
        parts: List[str] = [self._name, shape]
        if self._is_optional:
            parts.append("?")
        if shape is ParameterDIShape.SINGLE_BY_ANNOTATION:
            parts.append(self._reference(self._annotation))
        elif shape is ParameterDIShape.COLLECTION_BY_ANNOTATION:
            parts.append(self._reference(self._collection_element_annotation))
        elif shape is ParameterDIShape.SPELLMAP_DEFAULT or shape is ParameterDIShape.SPELL_CONTRACT:
            parts.append(self._descriptor_meaning(self._default_value))
        return ":".join(parts)

    @staticmethod
    def _reference(value: Any) -> str:
        """
        Internal

        Name what an annotation or a descriptor refers to, the same way in every process.

        Contract:
            - Anything with a qualified name, such as a class, a Protocol or a function: module and qualified name.
            - A text, None, and a name that Python couldn't resolve: the text itself, in quotes, or None. The repr of
              such a name would hold the address of the function that it stands in.
            - An `Optional` or a `Union`: its members without None, joined by "or".
            - Any other typing construct: its repr, such as `typing.List[shop.First]`.
            - Any other object: the class that it is of. Two objects of one class aren't told apart here. When they are
              bound, their spell_ids are.

        Args:
            value: The annotation, or the `spell` or `spellframe` of a descriptor.

        Returns:
            str: The name.
        """
        if value is None or isinstance(value, str):
            return repr(value)
        if isinstance(value, typing.ForwardRef):
            return repr(value.__forward_arg__)
        origin = typing.get_origin(value)
        if origin in (typing.Union, types.UnionType):
            members = [member for member in typing.get_args(value) if member is not types.NoneType]
            return " or ".join(SpellParameterRequirement._reference(member) for member in members)
        if origin is not None:
            return repr(value)
        # The object is the user's own, so nobody knows whether it has a qualified name.
        qualified_name = getattr(value, "__qualname__", None)
        if isinstance(qualified_name, str):
            return f"{value.__module__}.{qualified_name}"
        return "an object of " + SpellParameterRequirement._reference(type(value))

    @staticmethod
    def _descriptor_meaning(descriptor: Union[SpellMap, SpellContract]) -> str:
        """
        Internal

        Say what a descriptor names, and what its `override` hands over.

        Contract:
            - The `spell` and the `spellframe` with their modules, and the binding name as phase 3 compares it, in
              small letters. Not `canonical_key`: that has no module, and of an unusual frame it can hold an address.
            - Of an `override` the names of the parameters, or their positions, each with its value
              (`_value_meaning`). The order in which a dict was written doesn't count.

        Args:
            descriptor: The `SpellMap` or `SpellContract` that is the parameter's default.

        Returns:
            str: The text.
        """
        override: object = descriptor.override
        payload: Dict[object, object]
        if isinstance(override, dict):
            payload = override
        elif isinstance(override, (list, tuple)):
            payload = {"__args__": override}
        elif override is None:
            payload = {}
        else:
            # Conjure refuses anything else, and a saved plan mustn't hide that.
            payload = {"": override}
        values: List[Tuple[str, str]] = []
        for name, value in payload.items():
            if name == "__args__" and isinstance(value, (list, tuple)):
                values += [
                    (str(index), SpellParameterRequirement._value_meaning(item)) for index, item in enumerate(value)
                ]
            else:
                values.append((repr(name), SpellParameterRequirement._value_meaning(value)))
        return repr((
            SpellParameterRequirement._reference(descriptor.spell),
            SpellParameterRequirement._reference(descriptor.spellframe),
            SpellInputUtils.normalize_binding_name(descriptor.binding_name),
            sorted(values),
        ))

    @staticmethod
    def _value_meaning(value: Any) -> str:
        """
        Internal

        Say what one value of an `override` counts as.

        Contract:
            - A plain value, such as a number or a text, counts as itself. Conjure compares it: two consumers that give
              one shared object different values are refused. So a saved plan has to notice when it changes.
            - Any other value counts only as one that each start reads. That is what happens with it, and its text
              wouldn't be the same in another process.

        Args:
            value: The value.

        Returns:
            str: The text.
        """
        if CodegenSignature.is_replayable_contract_payload_value(value):
            return repr(value)
        return "read at each start"
