import inspect
from annotationlib import Format
from typing import Any, Callable, Optional, Tuple, Union

from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from melder.aether.spellbook.spell_compiler.dag.socket_kind import SocketKind
from melder.aether.spellbook.spell_compiler.executor_code_cache import (
    get_or_compile_executor_code,
)
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError

def compile_solo_no_overrides_codegen_creation_executor(
        *,
        spell: Any,
        solo_emit_key: str,
        fast_transient_no_overrides_enabled: bool,
        return_compiled_code_object: bool = False,
) -> Union[Callable[..., Any], Tuple[Callable[..., Any], Any]]:
    """
    Compile the solo no-overrides executor for one root spell.

    Purpose:
        Emit deterministic per-lane source for the solo family so the code
        object can be retained instead of returning handwritten Python closures.

    Contract:
        - Preserves the current callable contract exactly.
        - Emits the same route/existence logic that previously lived in the
          handwritten closure branches in this file.
        - Uses the process-wide emitted-source code-object cache.
        - Binds the established Spell disposal list directly into each fresh
          executor namespace, including when its code object is reused.
        - Binds `call_target` through `_call_target_for`: the raw spell callable,
          or, when the spell has inputs that Melder can't fill, a decided call
          target that raises `UnresolvedInputError` for an unsupplied one.
        - When `return_compiled_code_object` is true, also returns the
          compiled `CodeType`.
    """
    has_disposal_methods = spell.has_disposal_methods
    source_name = (
        "<solo_no_overrides_codegen_creation:"
        f"{solo_emit_key}:"
        f"{int(fast_transient_no_overrides_enabled)}:"
        f"{int(has_disposal_methods)}>"
    )
    source = _build_source(
        solo_emit_key=solo_emit_key,
        fast_transient_no_overrides_enabled=fast_transient_no_overrides_enabled,
        has_disposal_methods=has_disposal_methods,
    )
    local_namespace: dict[str, Any] = {}
    namespace = {
        "call_target": _call_target_for(spell),
        "spell": spell,
        "spell_id": spell.spell_id,
        # The slot every registration files under (STORY-2026-10-25-creations_store_slots_by_binding).
        "store_key": spell.store_key,
    }
    if has_disposal_methods:
        namespace["disposal_methods"] = _normalize_disposal_methods(
            spell.disposal_method_names
        )
    try:
        code_object = get_or_compile_executor_code(
            source=source,
            source_name=source_name,
        )
        exec(code_object, namespace, local_namespace)
    except Exception as exc:
        raise RuntimeError(
            "Solo no-overrides codegen executor generation failed."
        ) from exc
    executor = local_namespace.get("_solo_no_overrides_codegen_creation_executor")
    if callable(executor):
        compiled_executor: Callable[..., Any] = executor
        if return_compiled_code_object:
            return compiled_executor, code_object
        return compiled_executor
    raise RuntimeError(
        "Solo no-overrides codegen source did not define callable "
        "_solo_no_overrides_codegen_creation_executor."
    )


def _build_source(
        *,
        solo_emit_key: str,
        fast_transient_no_overrides_enabled: bool,
        has_disposal_methods: bool,
) -> str:
    """
    Return the literal emitted source for one solo no-overrides lane.

    Each lane takes the resolving `meld` and reads its own creation store off
    it, mirroring the per-existence store selection the meld front doors
    perform: `unique_per_conduit` -> `meld._conduit_creations`,
    `unique_per_spell_space` -> `meld._spellspace_creations`,
    `unique_per_conduit_lineage` -> `meld._root_creations`,
    `unique_per_conduit_cluster` -> `meld._cluster_creations.resolved_store()`.
    `unique` adds to the spell-owned `spell._owner_creations` store, and
    `many` with disposal is tracked in the innermost active scope.
    """
    if solo_emit_key == "many":
        if fast_transient_no_overrides_enabled:
            return """def _solo_no_overrides_codegen_creation_executor(meld):
    return call_target()
"""
        if has_disposal_methods:
            # `many` with disposal is tracked for cleanup in the innermost active
            # scope of the resolving meld: the spellspace scope store when melded
            # through a SpellSpaceMeld, otherwise the owning conduit store.
            # `_spellspace_creations` is None on a ConduitMeld and the live scope
            # store on a SpellSpaceMeld, so one None check routes it.
            return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    many_creations = meld._spellspace_creations
    if many_creations is None:
        many_creations = meld._conduit_creations
    many_creations.register_many(store_key, instance, disposal_methods)
    return instance
"""
        return """def _solo_no_overrides_codegen_creation_executor(meld):
    return call_target()
"""

    if solo_emit_key == "unique_per_conduit":
        if has_disposal_methods:
            return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    meld._conduit_creations.add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    meld._conduit_creations.add_creation(
        store_key,
        instance,
    )
    return instance
"""

    if solo_emit_key == "unique_per_spell_space":
        if has_disposal_methods:
            return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    meld._spellspace_creations.add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    meld._spellspace_creations.add_creation(
        store_key,
        instance,
    )
    return instance
"""

    if solo_emit_key == "existing_creation":
        return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = spell.user_created_object
    if instance is None:
        raise RuntimeError(
            "[MELD] EXISTING_CREATION spell has no `user_created_object` "
            f"(spell_id={spell_id})."
        )
    return instance
"""

    if solo_emit_key == "unique":
        if has_disposal_methods:
            return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    spell._owner_creations.add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    spell._owner_creations.add_creation(
        store_key,
        instance,
    )
    return instance
"""

    if solo_emit_key == "unique_per_conduit_cluster":
        if has_disposal_methods:
            return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    meld._cluster_creations.resolved_store().add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    meld._cluster_creations.resolved_store().add_creation(
        store_key,
        instance,
    )
    return instance
"""

    if solo_emit_key == "unique_per_conduit_lineage":
        if has_disposal_methods:
            return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    meld._root_creations.add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_no_overrides_codegen_creation_executor(meld):
    instance = call_target()
    meld._root_creations.add_creation(
        store_key,
        instance,
    )
    return instance
"""

    raise RuntimeError(
        f"Unsupported solo no-overrides emit key: {solo_emit_key}"
    )


def _call_target_for(spell: Any) -> Callable[..., Any]:
    """
    Return the callable a solo executor invokes for one spell.

    Purpose:
        A solo root with an unresolved input (a typed parameter no registered
        spell provides) must name what the caller left out instead of letting its
        constructor fail. The decision is made before the call, as the many_only
        and generalized plans make it (design v2 S4, B6). A SpellContract is one,
        too: a solo root has no dependency, so nothing fills its contracts
        (0.2.8367, GitHub #532). So is an input that asks for a definition-only
        class (#551), decided before the call when it asks through a SpellMap,
        whose constructor wouldn't fail, and after the constructor failed when it
        asks by annotation, so that a supplied value costs nothing more.

    Contract:
        - When the spell's Phase-3 topology has no UNRESOLVED_INPUT, SPELL_CONTRACT
          or definition-only (OVERRIDE_REQUIRED) socket, returns `spell.spell`
          itself: those executors keep the direct call.
        - A socket is supplied when its name is among the keyword names, or it can
          be positional and its position is below the positional count; a name
          passed with None counts as supplied.
        - Unresolved inputs, contracts and definitions asked through a SpellMap are
          checked before the call: any left out raises
          `UnresolvedInputError.for_unsupplied` without calling the constructor.
          The error names every input that's left out, the definitions asked by
          annotation included (#578).
        - Definitions asked by annotation are checked when the call raises
          TypeError: one left out turns it into that error, chained from it; any
          other exception, and a TypeError with all of them supplied, propagates
          unchanged. The override lane makes this check in its own invoker
          (`_invoker_for`), so a supplied value costs no extra call there.
        - The sockets are read once, when the executor is compiled or hydrated;
          a topology change re-resolves the spell and rebuilds its executor. The
          emitted source is identical either way, so the code-object cache is
          unaffected.

    Args:
        spell: The root spell the solo executor constructs.

    Returns:
        Callable[..., Any]: The callable bound as `call_target`.
    """
    call_target, after = _missing_input_checks(spell)
    if after:
        call_target = _checked_after_a_failure(spell, call_target, after)
    return call_target


def _missing_input_checks(spell: Any) -> Tuple[Callable[..., Any], Tuple[Tuple[str, Optional[int]], ...]]:
    """
    Read what a solo root checks of its constructor's missing inputs.

    Purpose:
        The part of `_call_target_for` that both solo lanes share. The check before
        the call wraps the class. The definitions asked by annotation are returned
        for a check after a failure, which each lane places where it costs nothing.
        The check before the call gets them too, only to name them with the rest
        when it refuses (#578).

    Args:
        spell: The root spell the solo executor constructs.

    Returns:
        Tuple[Callable[..., Any], Tuple[Tuple[str, Optional[int]], ...]]: The class,
        or what checks the inputs that must be refused before the call; and each
        definition asked by annotation as its name and its position or None, empty
        when there is none.
    """
    call_target = spell.spell
    topology = spell._spell_system_states.get_local_topology(spell.spell_index)
    if topology is None:
        return call_target, ()

    def slot(socket: Any) -> Tuple[str, Optional[int]]:
        """A socket's name, and its position when it can be given by position."""
        positional = socket.parameter_kind in ("POSITIONAL_ONLY", "POSITIONAL_OR_KEYWORD")
        return socket.param_name, socket.position if positional else None

    before = [
        slot(socket) for socket in topology.sockets
        if socket.socket_kind is SocketKind.UNRESOLVED_INPUT or socket.socket_kind is SocketKind.SPELL_CONTRACT
    ]
    after = []
    definitions = [socket for socket in topology.sockets if socket.socket_kind is SocketKind.OVERRIDE_REQUIRED]
    if definitions:
        parameters = inspect.signature(call_target, annotation_format=Format.FORWARDREF).parameters
        for socket in definitions:
            parameter = parameters.get(socket.param_name)
            if parameter is not None and isinstance(parameter.default, SpellMap):
                before.append(slot(socket))
            else:
                after.append(slot(socket))
    if before:
        call_target = _checked_before_the_call(spell, call_target, tuple(before), tuple(before + after))
    return call_target, tuple(after)


def _left_out(sockets: Tuple[Tuple[str, Optional[int]], ...], positional_count: int, keywords: dict) -> list:
    """
    Name the sockets that a call supplies neither by name nor by position.

    Args:
        sockets: Each socket's name, and its position or None.
        positional_count: How many positional values the call has.
        keywords: The call's keyword values.

    Returns:
        list: The names left out, in the sockets' order.
    """
    return [
        name for name, position in sockets
        if name not in keywords and (position is None or position >= positional_count)
    ]


def _checked_before_the_call(
        spell: Any,
        call_target: Callable[..., Any],
        sockets: Tuple[Tuple[str, Optional[int]], ...],
        named: Tuple[Tuple[str, Optional[int]], ...],
) -> Callable[..., Any]:
    """
    A call target that refuses a missing input without calling the constructor.

    Contract:
        - Only `sockets` decide whether the call goes ahead. When it doesn't, the error names every input of
          `named` that's left out, so a caller learns of all of them at once (#578).
        - A call that goes ahead looks at `sockets` alone.

    Args:
        spell: The consumer, for the error.
        call_target: What to call when every socket is supplied.
        sockets: The sockets to check, each as its name and its position or None.
        named: Every input that Melder can't fill, as `sockets` are given; `sockets` are among them.

    Returns:
        Callable[..., Any]: The checked target.
    """

    def decided_call_target(*args: Any, **kwargs: Any) -> Any:
        """
        Call the spell only when every checked input is supplied.

        Raises:
            UnresolvedInputError: A checked input is neither among `kwargs` nor
                covered by a positional argument; nothing was constructed.
        """
        if _left_out(sockets, len(args), kwargs):
            raise UnresolvedInputError.for_unsupplied(spell, _left_out(named, len(args), kwargs))
        return call_target(*args, **kwargs)

    return decided_call_target


def _checked_after_a_failure(
        spell: Any,
        call_target: Callable[..., Any],
        sockets: Tuple[Tuple[str, Optional[int]], ...],
) -> Callable[..., Any]:
    """
    A call target that names a missing definition-only input after the constructor failed (#551).

    The lane without a payload binds it. The override lane makes the same check in
    its invoker instead (`_invoker_for`), so a supplied value costs no extra call.

    Args:
        spell: The consumer, for the error.
        call_target: What to call.
        sockets: The definition-only sockets asked by annotation.

    Returns:
        Callable[..., Any]: The checked target.
    """

    def named_after_failure(*args: Any, **kwargs: Any) -> Any:
        """
        Call the spell, and name a definition-only input that was left out when the call fails for it.

        Raises:
            UnresolvedInputError: The call raised TypeError and a definition-only input was left out; chained from it.
            TypeError: The constructor's own, when nothing was left out.
        """
        try:
            return call_target(*args, **kwargs)
        except TypeError as error:
            missing = _left_out(sockets, len(args), kwargs)
            if missing:
                raise UnresolvedInputError.for_unsupplied(spell, missing) from error
            raise

    return named_after_failure


def _normalize_disposal_methods(
        disposal_method_names: list[str],
) -> Optional[list[str]]:
    """
    Retain the established Spell list for registration; an empty list remains None.

    No names are copied, reordered, or revalidated. Binding owns that policy,
    and this namespace must not own a separate disposal collection.
    """
    if not disposal_method_names:
        return None
    return disposal_method_names
