import annotationlib
import inspect
import types
import typing
from typing import TYPE_CHECKING, Any, Collection, Dict, List, Optional, Set, Tuple, Union

from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from melder.aether.spellbook.spell_compiler.dag.socket_kind import SocketKind
from melder.aether.spellbook.spell_compiler.phases.compiler_phase_3 import CompilerPhase3
from melder.aether.spellbook.spell_compiler.structural_snapshot.structural_snapshot import StructuralSnapshot
from melder.aether.spellbook.spell_compiler.validation.hidden_provider_report import HiddenProviderReport
from melder.aether.spellbook.spell_types.spell_types import SpellType
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError

if TYPE_CHECKING:
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import SpellSocketDescriptor


class UnresolvedInputError(MeldExecutionError):
    """

    Purpose:
        Signal that a meld had to construct an object whose typed constructor
        parameter has no registered provider, and the meld did not supply the
        value. Names the consumer, the parameter, the expected type and how to
        supply it, instead of a bare Python missing-argument error.

    Raised When:
        Constructing an object whose Phase-3 topology carries an UNRESOLVED_INPUT
        socket (a single typed dependency no registered spell provides, or - since
        2026-11-16, GitHub #329 - a SpellMap default whose address has nothing
        bound), or, since 0.2.8367 (GitHub #532), a SpellContract default that no
        conduit has filled for the Spellbook of the melded class; and nobody
        supplied that parameter, neither the constructing call's overrides nor the
        override of the SpellMap or SpellContract that asks for the object. It
        fires only
        when that object is actually built: a stored (reused) object never demands
        its unresolved inputs, and conjure succeeds regardless. It is decided before
        construction: the many_only and generalized plans raise it before building
        anything under that object, and a solo root's call target raises it instead
        of calling the constructor (2026-09-26).

    What To Do About It:
        Supply the value in the meld's override payload: the parameter name when
        melding the consumer itself, a path key ending in `>param` (or a broadcast
        `**param`) when the consumer is built as a dependency. Or bind a provider
        for the expected type; the consumer re-resolves into a normal dependency
        on its next meld. When the expected class is registered, but only under a
        spellframe or a binding name - where a class lookup does not reach it -
        the message names each such address and the lookup that reaches it, and
        `hidden_spell_ids` lists those spells (2026-11-07). For a SpellMap
        parameter the message names the SpellMap as written and asks for a spell
        at that address; binding one there re-gates the consumer. For a
        SpellContract parameter it names the contract and the Spellbook that has to
        get the provider from a linked conduit; contracting one re-gates the
        consumer as well.

    Contract:
        - A `MeldExecutionError`: code that catches `MeldExecutionError` keeps
          catching it. `node_id` is the consumer's spell id and `param_name` the
          first missing parameter.
        - `expected_type` is the parameter annotation's display name, read from the
          constructor signature on the failure path (Optional and forward references
          unwrapped); the lowercased frame key is used only if that is unreadable.
          For a parameter whose default is a SpellMap or a SpellContract it is that
          default rendered as written (`_address_name`), whatever the annotation.
        - `unresolved_params` lists every missing unresolved parameter of the
          consumer, in signature order.
        - `inner` is None: nothing has been called when it is raised.
        - The text says "nothing registered provides it" only when nothing does.
          When the first missing parameter is a class lookup whose class is
          bound only under a spellframe or a binding name (found live in the
          consumer's Spellbook pool on this failure path, patch
          hidden_provider_2026_11_07), the text names each address and the
          `SpellMap` that reaches it, and `hidden_spell_ids` carries their ids.
          A socket whose Phase 3 recorded such candidates refuses its spell in
          Phase 4 (HIDDEN_PROVIDER), so this arises with candidates only where
          they appeared after the consumer compiled and nothing re-gated it.
          When the class asked for is not bound but another class of its name is,
          the text names both with their modules (GitHub #408).

    Owned State:
        - Inherited `spell_id`, `spell_name`, `node_id`, `param_name`, `inner`.
        - `expected_type`: display name of the first missing parameter's type.
        - `unresolved_params`: names of all missing unresolved parameters.
        - `hidden_spell_ids`: sorted ids of the spells of the expected class a
          class lookup does not reach; empty when there are none.

    Registration:
        A public exception type; import, raise, and catch freely. Like every
        Melder class it is refused as a spell registration.

    Subsystem Context:
        One of the `utilities/custom_exceptions/` types; the specific form of
        `MeldExecutionError` for the unresolved-input socket contract.

    System Context:
        Fires in the resolution layer at meld, after conjure produced the Conduit,
        before construction: from a plan (many_only, generalized) or from a solo
        root's call target. Successful melds never evaluate it.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Raised at meld when an object whose typed parameter has no
        registered provider, or whose SpellMap default's address has nothing bound,
        or whose SpellContract default no conduit has filled, is built without that
        value; supply it by override (root key, `>param` path key or `**param`), or
        bind a provider for expected_type (for a SpellMap, a spell at its address;
        for a SpellContract, contract one from a linked conduit).
    """

    __slots__ = (
        "expected_type",
        "unresolved_params",
        "hidden_spell_ids",
    )

    def __init__(
            self,
            *,
            spell_id: str,
            spell_name: str,
            message: str,
            node_id: Optional[str] = None,
            param_name: Optional[str] = None,
            inner: Optional[BaseException] = None,
            expected_type: str,
            unresolved_params: Tuple[str, ...],
            hidden_spell_ids: Tuple[str, ...] = (),
    ) -> None:
        """
        Construct an unresolved-input failure.

        Args:
            spell_id:
                Id of the spell whose construction failed (the consumer).
            spell_name:
                Human-readable name of that spell.
            message:
                Remediation-bearing message naming the parameter, expected type
                and override keys.
            node_id:
                Consumer spell id; kept for `MeldExecutionError` attribution.
            param_name:
                First missing unresolved parameter.
            inner:
                None when Melder raises it (nothing was called); kept for the
                `MeldExecutionError` shape.
            expected_type:
                Display name of the first missing parameter's expected type.
            unresolved_params:
                Every missing unresolved parameter of the consumer, in signature
                order. Never empty.
            hidden_spell_ids:
                Ids of the spells of the first missing parameter's class that a
                class lookup does not reach (bound under a spellframe or a
                binding name), sorted; empty (the default) when there are none.

        Contract:
            - Preserves every `MeldExecutionError` field unchanged.

        Returns:
            None.
        """
        super().__init__(
            spell_id=spell_id,
            spell_name=spell_name,
            message=message,
            node_id=node_id,
            param_name=param_name,
            inner=inner,
        )
        self.expected_type: str = expected_type
        self.unresolved_params: Tuple[str, ...] = unresolved_params
        self.hidden_spell_ids: Tuple[str, ...] = hidden_spell_ids

    @staticmethod
    def expected_type_name(annotation: Any) -> str:
        """
        Render a parameter annotation as the expected-type display name.

        Purpose:
            One naming rule for the Phase-4 UNRESOLVED_INPUT warning and this
            error, so both name the type identically.

        Contract:
            - Unwraps `Optional[T]` / `Union[T, None]` to `T`, and a forward
              reference to its written name, mirroring Phase-3 matching.
            - A class renders as its `__qualname__`; any other annotation object
              as its `repr`.
            - A string renders as itself, minus one layer of matching quotes: a
              quoted annotation in a module using postponed evaluation arrives as
              the source text `'Name'`.
            - Pure: no lookups, no side effects.

        Args:
            annotation:
                The parameter's annotation: Phase-1 requirements at conjure, the
                constructor signature at meld.

        Returns:
            str: Display name of the expected type.
        """
        if isinstance(annotation, typing.ForwardRef):
            return annotation.__forward_arg__
        if isinstance(annotation, str):
            text = annotation.strip()
            if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
                return text[1:-1]
            return text
        origin = typing.get_origin(annotation)
        if origin is typing.Union or origin is types.UnionType:
            members = [arg for arg in typing.get_args(annotation) if arg is not type(None)]
            if len(members) == 1:
                return UnresolvedInputError.expected_type_name(members[0])
        if isinstance(annotation, type):
            return annotation.__qualname__
        return repr(annotation)

    @staticmethod
    def _address_name(default: Union[SpellMap, SpellContract]) -> str:
        """
        Render a SpellMap or a SpellContract as written: the expected-type text of its parameter.

        Purpose:
            One naming rule for a SpellMap parameter in the Phase-4
            UNRESOLVED_INPUT warning and in this error (2026-11-16, GitHub #329: a
            SpellMap that matches nothing waits as an unresolved input), so both
            name the address the consumer asks for rather than its annotation. A
            SpellContract that nothing fills is named the same way (0.2.8367,
            GitHub #532).

        Contract:
            - `SpellMap(<spell>, spellframe=<frame>, binding_name=<name>)`, or
              `SpellContract(...)`, with the fields the descriptor carries, in that
              order; a field that is None is left out, and the override payload is
              never shown.
            - A string (a category frame) renders with quotes; a function or
              method spell by its `__qualname__`; any other object as
              `expected_type_name` renders it (a class or Protocol by its
              `__qualname__`).
            - Pure: no lookups, no side effects.

        Args:
            default:
                The parameter's default.

        Returns:
            str: For example `SpellMap(spellframe='spectrum', binding_name='ServiceBuilder')`
            or `SpellContract(ServiceBuilder)`.
        """
        def render(value: object) -> str:
            """Quote a string; name a function or method by its qualified name, any other object as an annotation."""
            if isinstance(value, str):
                return repr(value)
            if isinstance(value, (types.FunctionType, types.MethodType, types.BuiltinFunctionType)):
                return value.__qualname__
            return UnresolvedInputError.expected_type_name(value)

        parts: List[str] = []
        if default.spell is not None:
            parts.append(render(default.spell))
        if default.spellframe is not None:
            parts.append(f"spellframe={render(default.spellframe)}")
        if default.binding_name is not None:
            parts.append(f"binding_name={default.binding_name!r}")
        return f"{type(default).__name__}({', '.join(parts)})"

    @classmethod
    def for_unsupplied(
            cls,
            spell: Spell,
            param_names: Collection[str],
            melded: Optional[Spell] = None,
    ) -> UnresolvedInputError:
        """
        Build the error for unresolved inputs a plan knows are unsupplied, before any construction.

        Purpose:
            The decision before construction (design v2 S4, B6): a many_only or
            generalized plan, or a solo root's call target, raises this instead of
            calling a constructor that must fail.

        Contract:
            - Selects the consumer's UNRESOLVED_INPUT, SPELL_CONTRACT and
              definition-only (OVERRIDE_REQUIRED, #551) sockets named in
              `param_names` from its live Phase-3 topology and builds the message
              and fields in signature order; `inner` is None.

        Args:
            spell:
                The consumer about to be built.
            param_names:
                Its UNRESOLVED_INPUT, SPELL_CONTRACT and definition-only
                parameters that nobody supplies.
            melded:
                The spell whose meld builds the consumer; its Spellbook is the one
                that a SpellContract asks. None, the default, for the consumer
                itself.

        Raises:
            RuntimeError:
                When the topology has none of those sockets: the plan is stale
                (a plan is rebuilt whenever the topology re-resolves).

        Returns:
            UnresolvedInputError: The error to raise.
        """
        topology = spell._spell_system_states.get_local_topology(spell.spell_index)
        wanted = set(param_names)
        missing: List[SpellSocketDescriptor] = []
        if topology is not None:
            for socket in topology.sockets:
                if socket.param_name in wanted and socket.socket_kind in (
                        SocketKind.UNRESOLVED_INPUT, SocketKind.SPELL_CONTRACT, SocketKind.OVERRIDE_REQUIRED,
                ):
                    missing.append(socket)
        if not missing:
            raise RuntimeError(
                f"{spell.spell_name} has no unresolved input named {sorted(wanted)!r}; its plan is stale."
            )
        return cls._from_missing_sockets(spell, missing, spell if melded is None else melded)

    @classmethod
    def _from_missing_sockets(
            cls,
            spell: Spell,
            missing: List[SpellSocketDescriptor],
            melded: Spell,
    ) -> UnresolvedInputError:
        """
        Build the error from the consumer's missing sockets.

        Contract:
            - The first missing socket (lowest position) names the type; the
              others are listed as "Also not supplied".
            - When the first socket asks for a definition-only class (#551), by
              annotation or SpellMap, the text says Melder never builds it and
              asks for the value with `override=`.
            - When the first socket's parameter defaults to a SpellContract
              (`_constructor_descriptor`; 0.2.8367, GitHub #532), the text names
              that contract and the Spellbook that lacks its provider
              (`_contract_message`).
            - When it defaults to a SpellMap (2026-11-16, GitHub #329), the text
              names that SpellMap (`_address_name`) and asks for a spell at its
              address. No class-lookup search runs for it: Phase 3 records a
              SpellMap's HIDDEN_PROVIDER shape itself, and a framed bind of its
              class re-gates the consumer into that refusal.
            - Otherwise, when the first socket's class lookup finds its class bound
              only under a spellframe or a binding name (`_hidden_candidates`, a
              live read of the consumer's pool), the text is
              `HiddenProviderReport.unresolved_input_message` and
              `hidden_spell_ids` carries the candidates; otherwise the text says
              nothing registered provides it, unchanged since 2026-09-26.

        Args:
            spell: The consumer.
            missing: Its unsupplied sockets (any order; sorted here).
            melded: The spell whose meld builds the consumer.

        Returns:
            UnresolvedInputError: The error to raise.
        """
        missing = sorted(missing, key=lambda socket: socket.position)
        first = missing[0]
        consumer = spell.spell_name
        param_name = first.param_name
        default = cls._constructor_descriptor(spell, first)
        candidates: List[Dict[str, Optional[str]]] = []
        asked: Optional[type] = None
        if first.socket_kind is SocketKind.OVERRIDE_REQUIRED:
            expected_type = (
                cls._address_name(default) if default is not None else cls._constructor_expected_type(spell, first)
            )
            message = (
                f"{consumer}.{param_name} needs {expected_type}, a definition-only class (bound with "
                f"resolvable=False) that Melder never builds, and this meld did not supply it. Supply it with "
                f"override={{{param_name!r}: ...}} when melding {consumer}, or a path key ending in '>{param_name}' "
                f"(or '**{param_name}') when {consumer} is built as a dependency."
            )
        elif isinstance(default, SpellContract):
            expected_type = cls._address_name(default)
            message = cls._contract_message(consumer, param_name, default, melded.spell_name)
        elif default is not None:
            expected_type = cls._address_name(default)
            message = (
                f"{consumer}.{param_name} asks for the spell its default {expected_type} names, but nothing is bound "
                f"there and this meld did not supply it. Supply it with override={{{param_name!r}: ...}} when "
                f"melding {consumer}, a path key ending in '>{param_name}' (or '**{param_name}') when {consumer} is "
                "built as a dependency, or bind a spell at that address."
            )
        else:
            expected_type = cls._constructor_expected_type(spell, first)
            annotation = cls._constructor_annotation(spell, first)
            asked = cls._asked_class(spell, first, annotation)
            candidates = cls._hidden_candidates(spell, annotation, asked)
            message = cls._class_lookup_message(consumer, param_name, expected_type, candidates)
            if not candidates and asked is not None:
                namesakes = cls._namesakes(spell, asked)
                if namesakes:
                    message = cls._another_class_message(consumer, param_name, asked, namesakes)
        message += cls._held_back_note(melded, default, asked)
        if len(missing) > 1:
            others = ", ".join(repr(socket.param_name) for socket in missing[1:])
            message += f" Also not supplied: {others}."
        spell_id = spell.spell_index.selected_spell_id
        return cls(
            spell_id=spell_id,
            spell_name=consumer,
            message=message,
            node_id=spell_id,
            param_name=param_name,
            inner=None,
            expected_type=expected_type,
            unresolved_params=tuple(socket.param_name for socket in missing),
            hidden_spell_ids=tuple(sorted(
                candidate["spell_id"] for candidate in candidates if candidate["spell_id"] is not None
            )),
        )

    @staticmethod
    def _held_back_note(melded: "Spell", default: object, asked: Optional[type]) -> str:
        """
        Say when what is missing is on loan here but its lender blocks it now (#569).

        Contract:
            - Looks only at the copies the melded spell's Book holds back: a `SpellContract` default by its address,
              a `SpellMap` default or an annotation by the class it names.
            - Pure lookup; reads snapshots of the held-back maps.

        Args:
            melded: The spell whose meld builds the consumer; its Book is the borrower.
            default: The missing parameter's default, or None.
            asked: The class its annotation names, or None.

        Returns:
            str: A sentence to add, or "" when nothing held back answers.
        """
        key = default.canonical_key if isinstance(default, SpellContract) else None
        wanted = default.spell if isinstance(default, SpellMap) and isinstance(default.spell, type) else asked
        for held_copies in list(melded._spellbook._held_back_contracted_spells.values()):
            for held in list(held_copies.values()):
                if (key is not None and held._key == key) or (wanted is not None and held.spell is wanted):
                    return f" '{held.spell_name}' is on loan here, but its lender blocks it now."
        return ""

    @staticmethod
    def _class_lookup_message(
            consumer: str,
            param_name: str,
            expected_type: str,
            candidates: List[Dict[str, Optional[str]]],
    ) -> str:
        """
        Word the error for a typed parameter: where its class is bound, or that nothing provides it.

        Contract:
            - With candidates (the class bound only under a spellframe or a
              binding name) the text is `HiddenProviderReport.unresolved_input_message`;
              otherwise it says nothing registered provides the expected type,
              unchanged since 2026-09-26.
            - Pure; reads only the arguments.

        Args:
            consumer: The consumer's spell name.
            param_name: The first missing parameter.
            expected_type: Display name of its expected type.
            candidates: The described hidden candidates, possibly empty.

        Returns:
            str: The message, without the "Also not supplied" tail.
        """
        if candidates:
            return HiddenProviderReport.unresolved_input_message(
                consumer_name=consumer,
                param_name=param_name,
                expected_type=expected_type,
                candidates=candidates,
            )
        return (
            f"{consumer}.{param_name} expects {expected_type}, but nothing registered provides it "
            f"and this meld did not supply it. Supply it with override={{{param_name!r}: ...}} when "
            f"melding {consumer}, a path key ending in '>{param_name}' (or '**{param_name}') when "
            f"{consumer} is built as a dependency, or bind a provider for {expected_type}."
        )

    @staticmethod
    def _contract_message(consumer: str, param_name: str, contract: SpellContract, melded_name: str) -> str:
        """
        Word the error for a parameter whose SpellContract nothing fills.

        Contract:
            - Names the parameter, the contract as written and by its key, the
              Spellbook that lacks the provider, and both ways out.
            - Pure; reads only the arguments.

        Args:
            consumer: The consumer's spell name.
            param_name: The first missing parameter.
            contract: Its default.
            melded_name: The name of the spell whose meld builds the consumer.

        Returns:
            str: The message, without the "Also not supplied" tail.
        """
        frame_key, binding_key = contract.canonical_key
        return (
            f"{consumer}.{param_name} is left open by its {UnresolvedInputError._address_name(contract)}, and nothing "
            f"fills it: no active spell with that frame and binding name (frame_key={frame_key!r}, "
            f"binding_key={binding_key!r}) is contracted to the Spellbook of {melded_name}, and this meld did not "
            "supply it. Contract one there from a linked conduit (add_index_to_contract, or add_spell_to_contract for "
            f"one version) and meld again. Or supply it with override={{{param_name!r}: ...}} when melding {consumer}, "
            f"or a path key ending in '>{param_name}' (or '**{param_name}') when {consumer} is built as a dependency."
        )

    @staticmethod
    def _constructor_descriptor(
            spell: Spell,
            socket: SpellSocketDescriptor,
    ) -> Union[SpellMap, SpellContract, None]:
        """
        Read the SpellMap or SpellContract one missing parameter defaults to, from the consumer's constructor signature.

        Contract:
            - Returns the parameter's default when it is a `SpellMap` (2026-11-16,
              GitHub #329: a SpellMap that matches nothing is an UNRESOLVED_INPUT
              socket) or a `SpellContract` (0.2.8367, GitHub #532), otherwise
              None - including when the signature cannot be
              read (TypeError, ValueError) or has no such parameter.
            - Reads the default by identity; it is never called or copied.
            - Failure path only.

        Args:
            spell: The consumer whose construction failed.
            socket: One of its missing sockets.

        Returns:
            Union[SpellMap, SpellContract, None]: The default, or None.
        """
        try:
            signature = inspect.signature(
                spell.spell,
                annotation_format=annotationlib.Format.FORWARDREF,
            )
        except (TypeError, ValueError):
            return None
        parameter = signature.parameters.get(socket.param_name)
        if parameter is None:
            return None
        if isinstance(parameter.default, (SpellMap, SpellContract)):
            default: Union[SpellMap, SpellContract] = parameter.default
            return default
        return None

    @staticmethod
    def _constructor_annotation(spell: Spell, socket: SpellSocketDescriptor) -> object:
        """
        Read one unresolved parameter's annotation from the consumer's constructor signature.

        Contract:
            - Phase-1 requirements are released after resolution, so this re-reads
              the constructor signature with FORWARDREF annotations (a name that
              only exists under TYPE_CHECKING stays its written name).
            - Returns `inspect.Parameter.empty` when the signature cannot be read
              (TypeError, ValueError) or does not annotate the parameter.
            - Failure path only.

        Args:
            spell: The consumer whose construction failed.
            socket: One of its missing UNRESOLVED_INPUT sockets.

        Returns:
            object: The annotation, or `inspect.Parameter.empty`.
        """
        try:
            signature = inspect.signature(
                spell.spell,
                annotation_format=annotationlib.Format.FORWARDREF,
            )
        except (TypeError, ValueError):
            return inspect.Parameter.empty
        parameter = signature.parameters.get(socket.param_name)
        if parameter is None:
            return inspect.Parameter.empty
        annotation: object = parameter.annotation
        return annotation

    @staticmethod
    def _constructor_expected_type(spell: Spell, socket: SpellSocketDescriptor) -> str:
        """
        Name one unresolved parameter's expected type at meld time.

        Contract:
            - Renders the constructor annotation (`_constructor_annotation`)
              with `expected_type_name`.
            - When the signature cannot be read or does not annotate the
              parameter, the socket's watched frame key names the type instead.
            - Failure path only.

        Args:
            spell: The consumer whose construction failed.
            socket: Its first missing UNRESOLVED_INPUT socket.

        Returns:
            str: Display name of the expected type.
        """
        annotation = UnresolvedInputError._constructor_annotation(spell, socket)
        if annotation is not inspect.Parameter.empty:
            return UnresolvedInputError.expected_type_name(annotation)
        if socket.dependency_key is not None:
            return socket.dependency_key[0]
        return "an unregistered type"

    @staticmethod
    def _asked_class(spell: Spell, socket: SpellSocketDescriptor, annotation: object) -> Optional[type]:
        """
        Return the class a parameter's annotation is, or None when only a name is known.

        Contract:
            - The signature's own annotation when it is a class; for text, what Phase 1 read it as.

        Args:
            spell: The consumer whose construction failed.
            socket: The first missing socket.
            annotation: Its annotation in the signature (`_constructor_annotation`).

        Returns:
            Optional[type]: The class, without "Optional"; None for a name, or when Phase 1's reading is gone.
        """
        if annotation is inspect.Parameter.empty:
            return None
        written = CompilerPhase3()._normalize_annotation_for_matching(annotation)
        if isinstance(written, type):
            return written
        with spell._spellbook._aetheric_frame._running_checks.registered():
            requirements = StructuralSnapshot.bind_time_requirements(spell)
            if requirements is None:
                return None
            for parameter in requirements.parameters:
                if parameter.name == socket.param_name:
                    annotation = CompilerPhase3()._normalize_annotation_for_matching(parameter.annotation)
                    return annotation if isinstance(annotation, type) else None
        return None

    @staticmethod
    def _namesakes(spell: Spell, asked: type) -> Tuple[str, ...]:
        """
        Find, live, the classes bound under the asked class's name that are not that class (GitHub #408).

        Contract:
            - Looks in the consumer's Spellbook pool, under the class name or, for a Protocol, under the Protocols the
              spells are bound under; a spell whose index has served `asked` doesn't count.
            - Failure path only; walks a copy of the pool as a running check of the frame, like `_hidden_candidates`.

        Args:
            spell: The consumer whose construction failed.
            asked: The class its parameter names.

        Returns:
            Tuple[str, ...]: "module.qualname" of each, in order; empty when nothing shares the name.
        """
        key = CompilerPhase3._annotation_key(asked)
        contract = CompilerPhase3._annotation_kind(asked) == CompilerPhase3._KIND_CONTRACT
        found: Set[str] = set()
        with spell._spellbook._aetheric_frame._running_checks.registered():
            for pooled in spell._spellbook._spell_id_pool.copy().values():
                keys = (CompilerPhase3._spell_contract_keys(pooled) if contract
                        else (CompilerPhase3._spell_type_key(pooled),))
                if key in keys and not pooled.spell_index._has_served_unless_cleaned(asked):
                    found.update(pooled.spell_index._namesakes_unless_cleaned(asked.__name__))
        return tuple(sorted(found))

    @staticmethod
    def _another_class_message(consumer: str, param_name: str, asked: type, namesakes: Tuple[str, ...]) -> str:
        """
        Word the error for a parameter whose class is not bound while another class of its name is.

        Args:
            consumer: The consumer's spell name.
            param_name: The first missing parameter.
            asked: The class its annotation names.
            namesakes: The other classes of that name, as "module.qualname".

        Returns:
            str: The message, without the "Also not supplied" tail.
        """
        return (
            f"{consumer}.{param_name} expects {asked.__module__}.{asked.__qualname__}, but what is bound under that "
            f"name is another class ({', '.join(namesakes)}). A class annotation takes the class it names, or a "
            f"version of it. Supply it with override={{{param_name!r}: ...}} when melding {consumer}, a path key "
            f"ending in '>{param_name}' (or '**{param_name}') when {consumer} is built as a dependency, or bind "
            f"{asked.__qualname__} from {asked.__module__} (under a binding name, asked for with SpellMap, while the "
            "other one keeps the plain name)."
        )

    @staticmethod
    def _hidden_candidates(
            spell: Spell,
            annotation: object,
            asked: Optional[type],
    ) -> List[Dict[str, Optional[str]]]:
        """
        Find, live, the spells of a class lookup's class that the lookup cannot reach.

        Purpose:
            A socket whose Phase 3 recorded hidden candidates refuses its spell
            in Phase 4 (HIDDEN_PROVIDER), so this error never sees them recorded.
            It still arises when such a spell was bound after the consumer
            compiled and nothing re-gated the consumer - then "nothing
            registered provides it" would mislead - so the failure path looks
            them up itself (patch hidden_provider_2026_11_07).

        Contract:
            - Empty for an unreadable annotation and for a Protocol annotation
              (a contract lookup, not a class lookup).
            - Otherwise the spells of the consumer's Spellbook pool whose
              `CompilerPhase3._hidden_type_key` equals the annotation's key (the
              single-socket rule: method and lambda spells excluded), one per
              SpellIndex under its selected id, described by
              `HiddenProviderReport.describe` in id order. When the class is
              known, only spells whose index has served it (GitHub #408).
            - Iterates a copy of the pool: a concurrent bind may change the live
              dict, which this failure path does not lock. The walk is registered
              as a running check of the frame, so no spell in the copy is taken
              apart before it ends; until 0.2.8350 a cleanup on another thread put
              an AttributeError in this error's place (GitHub #391).
            - Failure path only; raises nothing of its own.

        Args:
            spell: The consumer whose construction failed.
            annotation: The first missing parameter's annotation (`_constructor_annotation`).
            asked: The class that annotation is (`_asked_class`), or None.

        Returns:
            List[Dict[str, Optional[str]]]: The described candidates, possibly empty.
        """
        if annotation is inspect.Parameter.empty:
            return []
        normalized = CompilerPhase3()._normalize_annotation_for_matching(annotation)
        if CompilerPhase3._annotation_kind(normalized) == CompilerPhase3._KIND_CONTRACT:
            return []
        key = CompilerPhase3._annotation_key(normalized)
        found: Dict[str, Spell] = {}
        with spell._spellbook._aetheric_frame._running_checks.registered():
            for pooled in spell._spellbook._spell_id_pool.copy().values():
                if pooled.spell_type in (
                        SpellType.METHOD,
                        SpellType.METHOD_WITH_BINDING_NAME,
                        SpellType.LAMBDA_METHOD_WITH_BINDING_NAME,
                ):
                    continue
                if CompilerPhase3._hidden_type_key(pooled) != key:
                    continue
                if asked is None or pooled.spell_index._has_served_unless_cleaned(asked):
                    found[pooled.spell_index.selected_spell_id] = pooled
            return [HiddenProviderReport.describe(spell_id, found[spell_id]) for spell_id in sorted(found)]
