from typing import TYPE_CHECKING, Any, Callable, Dict, Optional, Tuple, Union

from melder.aether.spellbook.spell_compiler.artifact_processor.data.spell_injection_analysis import (
    SpellInjectionAnalysis,
    SpellInjectionInstanceSpec,
)
from melder.aether.spellbook.spell_compiler.artifact_processor.strategies.spell_site_graph_processor_strategy import (
    SpellSiteGraphProcessorStrategy,
)
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.override_key_resolver import (
    OverrideKeyResolver,
)
from melder.aether.spellbook.spell_compiler.codegen_creation_system.shared_assets.site_plan_override_runtime import (
    SitePlanOverrideRuntime,
)
from melder.aether.spellbook.spell_compiler.codegen_creation_system.strategies.solo.compilers.solo_no_overrides_codegen_creation_compiler import (
    _left_out,
    _missing_input_checks,
)
from melder.aether.spellbook.spell_compiler.executor_code_cache import (
    get_or_compile_executor_code,
)
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError

if TYPE_CHECKING:
    from melder.aether.spellbook.spell import Spell
    from melder.aether.spellbook.spell_compiler.artifact_processor.data.spell_site_graph_analysis import (
        SpellSiteGraphAnalysis,
    )
    from melder.aether.spellbook.spell_compiler.topology.spell_local_topology import SpellLocalTopology


def compile_solo_overrides_codegen_creation_executor(
        *,
        spell: Spell,
        solo_emit_key: str,
        return_compiled_code_object: bool = False,
) -> Union[Callable[..., Any], Tuple[Callable[..., Any], Any]]:
    """
    Compile the solo overrides executor for one root spell.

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
        - Binds `call_target` through `_missing_input_checks`: the raw spell callable,
          or, when the spell has inputs that are refused before the call, a
          decided call target that raises `UnresolvedInputError` for an unsupplied
          one before calling.
        - Binds `_invoke_with_overrides` through `_invoker_for`, which reads the
          keys with a star (0.2.8370, GitHub #542).
        - When `return_compiled_code_object` is true, also returns the
          compiled `CodeType`.

    Args:
        spell: The root spell that the executor builds.
        solo_emit_key: Which of the emitted lanes it gets, by its lifetime.
        return_compiled_code_object: Whether the compiled code comes along.

    Raises:
        RuntimeError: When `solo_emit_key` is unknown, or the emitted source isn't
            valid Python. Both are faults in Melder.

    Returns:
        Union[Callable[..., Any], Tuple[Callable[..., Any], Any]]: The executor, or
        the executor and its code.
    """
    has_disposal_methods = spell.has_disposal_methods
    source_name = (
        "<solo_overrides_codegen_creation:"
        f"{solo_emit_key}:"
        f"{int(has_disposal_methods)}>"
    )
    source = _build_source(
        solo_emit_key=solo_emit_key,
        has_disposal_methods=has_disposal_methods,
    )
    local_namespace: dict[str, Any] = {}
    call_target, definitions = _missing_input_checks(spell)
    namespace = {
        "call_target": call_target,
        "spell": spell,
        "spell_id": spell.spell_id,
        # The slot every registration files under (STORY-2026-10-25-creations_store_slots_by_binding).
        "store_key": spell.store_key,
        "_invoke_with_overrides": _invoker_for(spell, definitions),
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
    except (SyntaxError, ValueError) as exc:
        raise RuntimeError(
            "Solo overrides codegen executor generation failed."
        ) from exc
    executor = local_namespace.get("_solo_overrides_codegen_creation_executor")
    if callable(executor):
        compiled_executor: Callable[..., Any] = executor
        if return_compiled_code_object:
            return compiled_executor, code_object
        return compiled_executor
    raise RuntimeError(
        "Solo overrides codegen source did not define callable "
        "_solo_overrides_codegen_creation_executor."
    )


def _build_source(
        *,
        solo_emit_key: str,
        has_disposal_methods: bool,
) -> str:
    """
    Return the literal emitted source for one solo overrides lane.

    Each lane takes the resolving `meld` plus the override payload and reads
    its own creation store off the meld, mirroring the per-existence store
    selection the meld front doors perform: `unique_per_conduit` ->
    `meld._conduit_creations`, `unique_per_spell_space` ->
    `meld._spellspace_creations`, `unique_per_conduit_lineage` ->
    `meld._root_creations`, `unique_per_conduit_cluster` ->
    `meld._cluster_creations.resolved_store()`. `unique` adds to the
    spell-owned `spell._owner_creations` store, and `many` with disposal is
    tracked in the innermost active scope.
    """
    if solo_emit_key == "many":
        if has_disposal_methods:
            # `many` with disposal is tracked for cleanup in the innermost active
            # scope of the resolving meld: the spellspace scope store when melded
            # through a SpellSpaceMeld, otherwise the owning conduit store.
            # `_spellspace_creations` is None on a ConduitMeld and the live scope
            # store on a SpellSpaceMeld, so one None check routes it.
            return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    many_creations = meld._spellspace_creations
    if many_creations is None:
        many_creations = meld._conduit_creations
    many_creations.register_many(store_key, instance, disposal_methods)
    return instance
"""
        return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    return _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
"""

    if solo_emit_key == "unique_per_conduit":
        if has_disposal_methods:
            return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    meld._conduit_creations.add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    meld._conduit_creations.add_creation(
        store_key,
        instance,
    )
    return instance
"""

    if solo_emit_key == "unique_per_spell_space":
        if has_disposal_methods:
            return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    meld._spellspace_creations.add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    meld._spellspace_creations.add_creation(
        store_key,
        instance,
    )
    return instance
"""

    if solo_emit_key == "existing_creation":
        return """def _solo_overrides_codegen_creation_executor(meld, overrides):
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
            return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    spell._owner_creations.add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    spell._owner_creations.add_creation(
        store_key,
        instance,
    )
    return instance
"""

    if solo_emit_key == "unique_per_conduit_cluster":
        # Cluster stores the (overridden) instance in the elected leader's
        # creations, resolved off the meld via the cluster facade
        # (`meld._cluster_creations.resolved_store()`), never the binding owner's
        # `_owner_creations`.
        if has_disposal_methods:
            return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    meld._cluster_creations.resolved_store().add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    meld._cluster_creations.resolved_store().add_creation(
        store_key,
        instance,
    )
    return instance
"""

    if solo_emit_key == "unique_per_conduit_lineage":
        # Lineage stores the (overridden) instance in the resolving meld's
        # lineage-root creations (`meld._root_creations`), never the binding
        # owner's `_owner_creations`.
        if has_disposal_methods:
            return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    meld._root_creations.add_creation(
        store_key,
        instance,
        has_disposal_methods=True,
        disposal_methods=disposal_methods,
    )
    return instance
"""
        return """def _solo_overrides_codegen_creation_executor(meld, overrides):
    instance = _invoke_with_overrides(
        call_target=call_target,
        overrides=overrides,
    )
    meld._root_creations.add_creation(
        store_key,
        instance,
    )
    return instance
"""

    raise RuntimeError(
        f"Unsupported solo overrides emit key: {solo_emit_key}"
    )


def _invoker_for(spell: Spell, definitions: Tuple[Tuple[str, Optional[int]], ...] = ()) -> Callable[..., Any]:
    """
    Return the callable through which a solo executor hands an `override` to its class.

    Purpose:
        A solo root needs nothing from Melder, so its constructor gets the payload
        directly. Only a key with a star has to be read first. Until 0.2.8369 it
        wasn't: the constructor got a keyword that was called `**name`, and refused
        it (GitHub #542).

    Contract:
        - The returned callable takes `call_target` and `overrides` by keyword, as
          the emitted sources call it, and returns what `call_target` returns.
        - Without a payload, it calls without arguments. `"__args__"` becomes the
          positional values, and every other key a keyword.
        - A payload without a star pays for one look at each of its keys.
        - A TypeError with a definition-only input of `definitions` left out becomes
          `UnresolvedInputError`, chained from it (#551); a call that succeeds pays
          nothing for this.
        - What a set of keys with a star means is read once (`_read_stars`), and
          remembered as long as the executor lives, like the plan that a class with
          dependencies gets for it. As many sets are remembered as such a class keeps
          plans; any further one is read at each call.
        - The parameters are read once, here, when the executor is compiled or
          hydrated, as in `_missing_input_checks`.

    Threading:
        Takes no lock. Two threads that come with a new set of keys at once both read
        it, and get the same.

    Args:
        spell: The root spell whose executor is compiled.
        definitions: Each definition-only input asked by annotation, as its name and
            its position or None, from `_missing_input_checks`.

    Returns:
        Callable[..., Any]: The callable bound as `_invoke_with_overrides`.
    """
    topology = spell._spell_system_states.get_local_topology(spell.spell_index)
    readings: Dict[Tuple[Union[int, str], ...], Tuple[Tuple[str, str], ...]] = {}

    def invoke_with_overrides(
            *,
            call_target: Callable[..., Any],
            overrides: Optional[Dict[str, Any]],
    ) -> Any:
        """
        Call the class with one payload.

        Args:
            call_target: The class, or what checks its missing inputs first.
            overrides: The caller's payload. It isn't changed.

        Raises:
            RuntimeError: When `"__args__"` is neither a list nor a tuple.
            MeldExecutionError: When a key with a star can't be read.
            UnresolvedInputError: When the call raised TypeError and a definition-only input was left out; chained
                from it.
            TypeError: The constructor's own, when nothing was left out.

        Returns:
            Any: The new object.
        """
        try:
            if not overrides:
                return call_target()

            raw_args = overrides.get("__args__")
            for key in overrides:
                if "*" in key:
                    positional_count = len(raw_args) if isinstance(raw_args, (list, tuple)) else 0
                    asked: Tuple[Union[int, str], ...] = (positional_count, *overrides)
                    reading = readings.get(asked)
                    if reading is None:
                        reading = _read_stars(spell, topology, tuple(overrides), positional_count)
                        if len(readings) < SitePlanOverrideRuntime.MAX_PLANS:
                            readings[asked] = reading
                    overrides = {param_name: overrides[source] for param_name, source in reading}
                    break

            if raw_args is None:
                return call_target(**overrides)

            if isinstance(raw_args, tuple):
                positional_overrides = raw_args
            elif isinstance(raw_args, list):
                positional_overrides = tuple(raw_args)
            else:
                raise RuntimeError("__args__ override must be a list or tuple.")

            if len(overrides) == 1:
                return call_target(*positional_overrides)

            keyword_overrides: Dict[str, Any] = {}
            for param_name, value in overrides.items():
                if param_name == "__args__":
                    continue
                keyword_overrides[param_name] = value
            return call_target(*positional_overrides, **keyword_overrides)
        except TypeError as error:
            if definitions:
                given = overrides or {}
                raw = given.get("__args__")
                positional = len(raw) if isinstance(raw, (list, tuple)) else 0
                missing = _left_out(definitions, positional, given)
                if missing:
                    raise UnresolvedInputError.for_unsupplied(spell, missing) from error
            raise

    return invoke_with_overrides


def _read_stars(
        spell: Spell,
        topology: Optional[SpellLocalTopology],
        keys: Tuple[str, ...],
        positional_count: int,
) -> Tuple[Tuple[str, str], ...]:
    """
    Say which parameter gets the value of which key, for a class without dependencies.

    Contract:
        - Which parameter a key with a star means, and which key counts more, is
          decided by `OverrideKeyResolver`, as for a class with dependencies: a
          positional value before a plain name, that before `*name`, and that before
          `**name`.
        - Only the keys with a star are read. Every other one stays as it is, also
          when it names no parameter, because a constructor may take any name.

    Args:
        spell: The class's spell.
        topology: The parameters of its constructor, or None when it has none.
        keys: The keys of the payload, in the caller's order.
        positional_count: How many positional values come with them.

    Raises:
        MeldExecutionError: "Failed to apply overrides.", chained from the cause, when
            a key with a star matches no parameter, or has nothing after its star.

    Returns:
        Tuple[Tuple[str, str], ...]: Each keyword, and the key that has its value. A
        keyword that stands there twice gets the last one.
    """
    starred = tuple(key for key in keys if key.lstrip().startswith("*"))
    site_graph = _site_graph_of(spell.spell_id, topology)
    try:
        winners = OverrideKeyResolver.resolve(site_graph, starred, positional_count).winners
    except (RuntimeError, ValueError) as error:
        raise MeldExecutionError(
            spell_id=spell.spell_id,
            spell_name=spell.spell_name,
            message="Failed to apply overrides.",
            inner=error,
        ) from error
    finally:
        site_graph.cleanup()
    by_star = [
        (param_name, key) for (_site, param_name), key in winners.items() if key != OverrideKeyResolver.ARGS_KEY
    ]
    by_name = [(key, key) for key in keys if key not in starred]
    return (*by_star, *by_name)


def _site_graph_of(spell_id: str, topology: Optional[SpellLocalTopology]) -> SpellSiteGraphAnalysis:
    """
    Make the graph that `OverrideKeyResolver` reads, for a class without dependencies.

    Contract:
        - It has one site, the class itself, with every parameter of its constructor.

    Args:
        spell_id: The class's spell_id.
        topology: The parameters of its constructor, or None when it has none.

    Returns:
        SpellSiteGraphAnalysis: The graph. The caller cleans it.
    """
    instance_key = (spell_id, None)
    alone = SpellInjectionAnalysis(
        root_spell_id=spell_id,
        root_instance_key=instance_key,
        instance_specs_by_instance_key={
            instance_key: SpellInjectionInstanceSpec(
                param_sources={},
                allow_list_aggregation=False,
                uses_positional_override=False,
            ),
        },
    )
    try:
        return SpellSiteGraphProcessorStrategy.build_site_graph(
            root_instance_key=instance_key,
            injection_shape=alone,
            topology_for=lambda _spell_id: topology,
        )
    finally:
        alone.cleanup()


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
