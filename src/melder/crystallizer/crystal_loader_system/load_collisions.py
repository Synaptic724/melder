import sys
from typing import Dict, List, Optional, Set, TYPE_CHECKING, cast

from melder.aether.spellbook.bind.spell_code_digest import SpellCodeDigest
from melder.crystallizer.crystals.spell_crystal import SpellCrystal
from melder.crystallizer.synthetic_module import SyntheticModule
from melder.utilities.helpers.general_helpers import SpellInputUtils

if TYPE_CHECKING:
    from melder.aether.aether import Aether
    from melder.aether.aetheric_frame.aetheric_frame import AethericFrame
    from melder.aether.aetheric_frame.spell_id_registry import SpellIdRegistry
    from melder.aether.spellbook.spellbook import Spellbook


class LoadCollisions:
    """
    Find what a load brings and what is there already, before it builds anything.

    Purpose:
        A load never builds over something that is there (owner decision, 2026-12-29, GitHub #499). This is the one
        place that looks for it, for a checkpoint and for a saved piece alike. Until 0.2.8358 only a saved frame and the
        names of a saved piece were looked at. A checkpoint built into a live frame of the same name and said
        "complete".

    Contract:
        - A thing is taken when:
          - frame: one of its name is alive, empty or not;
          - conduit (also a named lesser one) or cluster: its name is taken in the live frame that it would go into;
          - bound class or function: a Spellbook holds the spell_id that its bind would claim, or another spell has its
            address in the live frame that it would go into;
          - module that an agent has written: one of its name is loaded with other code. With the same code it is no
            collision, and the load uses it;
          - Nexus or MutationResearch: the record brings one, and the live one is active.
        - What stands in a live frame that the load brings itself isn't named. The frame is in the way, and the rest
          goes with it.
        - A Spellbook, a link, a contract and an index have no name of their own, so they are never taken. What a load
          can't rebuild, such as an object that existed before its bind, isn't brought, and is never taken either.
        - Only reads: it creates no frame, imports no module and changes nothing.
        - With nothing alive it costs a few lookups in empty maps, and works out no spell_id.

    Threading:
        Stateless. Between this answer and the replay, the transactions of other threads wait, and none of them can
        create a frame that the load brings, because `CrystalLoaderSystem` holds the claim and the load authority. What
        another thread takes without a transaction meanwhile, such as the name of a cluster, lets the replay fail, and
        the load then takes back what it has built.

    Lifecycle / Cleanup:
        Holds nothing after it has answered. The `SpellCodeDigest` of a check ends with that check. Everything that is
        passed in is only read.

    Registration:
        MELDER KERNEL - guarded (internal manifest). A static helper of `RestoreEngine`; never constructed or bound.
        access=internal.

    Subsystem Context:
        The admission of THE UNFOLD: the engine folds the record, runs the preflight over what was recorded, and then
        asks here what the live world already has. The preflight answers for the record, this answers for the host.

    System Context:
        Crystallizer layer (position 2). It is the only part of a load that looks at the live world before the replay.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Say what a load would build over, and how to clear it. Read it to know why a load was refused.
    """

    __slots__ = ()

    @staticmethod
    def find(
            aether: Aether,
            brought: Dict[str, Dict[str, Dict[str, object]]],
            skip_existing: bool,
    ) -> List[Dict[str, str]]:
        """
        Compare everything that a load brings with what is alive.

        Contract:
            - One row for each thing that is taken, with the severity "blocker". With `skip_existing` a taken conduit
              or cluster name is "skipped_existing" instead, because the replay then builds without it.
            - One row "frame_missing" with the severity "info" for each frame that the load is going to create.
            - The `detail` of a row is a sentence for people. For a blocker it says how to clear it, too.

        Args:
            aether:
                The live Aether (borrowed, only read).
            brought:
                What the load is going to build, folded: kind -> recorded key -> payload. "nexus" and
                "mutation_research" are only in it when the load is going to build them.
            skip_existing:
                Whether a taken conduit or cluster name is no reason to refuse.

        Returns:
            List[Dict[str, str]]: Rows of {"check", "severity", "kind", "key", "detail"}.
        """
        taken_frames = {name for name in brought["frame"] if aether.find_frame(name) is not None}
        frame_of_book = {
            book_id: str(book.get("frame_name", "default")) for book_id, book in brought["spellbook"].items()
        }
        # The live frames that the load builds into. One that it brings itself is in the way as a whole.
        cluster_frames = {str(cluster.get("frame_name", "default")) for cluster in brought["cluster"].values()}
        hosts: Dict[str, AethericFrame] = {}
        for name in {*frame_of_book.values(), *cluster_frames}.difference(brought["frame"]):
            frame = aether.find_frame(name)
            if frame is not None:
                hosts[name] = frame

        rows = [LoadCollisions._frame_row(name, name in taken_frames) for name in brought["frame"]]
        rows += LoadCollisions._find_names(brought, frame_of_book, hosts, skip_existing)
        modules = LoadCollisions._find_modules(brought["spell_crystal"])
        rows += modules.values()
        # A class in a module with other code isn't the one that was saved, so only its module is named.
        custody = {
            key: crystal for key, crystal in brought["spell_crystal"].items()
            if crystal.get("root_module_name") not in modules
        }
        rows += LoadCollisions._find_spells(aether, custody, frame_of_book, hosts, taken_frames)
        rows += LoadCollisions._find_roots(aether, brought)
        return rows

    @staticmethod
    def refusal(blockers: List[Dict[str, str]]) -> str:
        """
        Write the error for a load that is refused.

        Args:
            blockers:
                The rows of `find` with the severity "blocker", at least one.

        Returns:
            str: What failed and why, one line for each thing in the way with how to clear it, and what to do then.
        """
        lines = [
            "Load refused, because something that it brings is there already. Nothing was built, and what is alive is "
            "unchanged:"
        ]
        lines += ["  - " + row["detail"] for row in blockers]
        lines.append(
            "Then load again. Or load before anything creates these, for example right after the start of the program."
        )
        return "\n".join(lines)

    @staticmethod
    def _frame_row(name: str, is_taken: bool) -> Dict[str, str]:
        """
        Internal

        Describe one frame that the load brings.

        Args:
            name:
                The frame's name. It is the target's name when the load goes under another one.
            is_taken:
                Whether a live frame has that name.

        Returns:
            Dict[str, str]: A blocker for a taken name, and otherwise the information that the frame is created.
        """
        if not is_taken:
            return LoadCollisions._row("frame_missing", "info", "frame", name, "replay postures it into existence")
        return LoadCollisions._row(
            "frame_name_taken", "blocker", "frame", name,
            f"The frame {name!r} already exists. When nothing runs in it any more, end it with "
            f"Aether().find_frame({name!r}).cleanup().",
        )

    @staticmethod
    def _find_names(
            brought: Dict[str, Dict[str, Dict[str, object]]],
            frame_of_book: Dict[str, str],
            hosts: Dict[str, AethericFrame],
            skip_existing: bool,
    ) -> List[Dict[str, str]]:
        """
        Internal

        Find the conduit and cluster names that are taken in the live frames that the load builds into.

        Args:
            brought:
                What the load is going to build.
            frame_of_book:
                The frame of each recorded Spellbook. A conduit goes into the frame of its Spellbook.
            hosts:
                The live frames that the load builds into, by name.
            skip_existing:
                Whether these rows say "skipped_existing" instead of "blocker".

        Returns:
            List[Dict[str, str]]: A row for each name that is taken.
        """
        severity = "skipped_existing" if skip_existing else "blocker"
        rows: List[Dict[str, str]] = []
        for conduit_id, conduit in brought["conduit"].items():
            name = cast(Optional[str], conduit.get("conduit_name"))
            host = hosts.get(frame_of_book.get(str(conduit.get("spellbook_id")), ""))
            if name is None or host is None or not host.conduit_cloud.has_conduit_name(name):
                continue
            rest = (
                ", so the saved one is built without a name." if skip_existing else
                ". End it with permanent_cleanup(), or call restore_formation with skip_existing=True, which builds "
                "the saved one without a name."
            )
            rows.append(LoadCollisions._row(
                "conduit_name_taken", severity, "conduit", conduit_id,
                f"The conduit {name!r} already exists in the frame {host.name!r}{rest}",
            ))
        for cluster_id, cluster in brought["cluster"].items():
            name = cast(Optional[str], cluster.get("cluster_name"))
            host = hosts.get(str(cluster.get("frame_name", "default")))
            if name is None or host is None or not host.conduit_cloud.has_cluster_name(name):
                continue
            rest = (
                ", so the saved members join it." if skip_existing else
                f". Delete it with Aether().find_frame({host.name!r}).conduit_cloud.delete_cluster({name!r}), or call "
                "restore_formation with skip_existing=True, which lets the saved members join it."
            )
            rows.append(LoadCollisions._row(
                "cluster_name_taken", severity, "cluster", cluster_id,
                f"The cluster {name!r} already exists in the frame {host.name!r}{rest}",
            ))
        return rows

    @staticmethod
    def _find_modules(custody: Dict[str, Dict[str, object]]) -> Dict[str, Dict[str, str]]:
        """
        Internal

        Find the modules of the record that are loaded with other code.

        Contract:
            - Looks at the modules that the load would build from recorded text: those that a class from an agent's
              module needs, that module included. A module that lies in a file is never brought, its file counts.
            - Compares the text itself.

        Args:
            custody:
                The recorded spells by custody key.

        Returns:
            Dict[str, Dict[str, str]]: A row for each such module, by the module's name.
        """
        rows: Dict[str, Dict[str, str]] = {}
        for crystal in custody.values():
            if crystal.get("root_module_kind") != "synthetic_module":
                continue
            sources = cast(Dict[str, Dict[str, object]], crystal.get("synthetic_module_sources", {}))
            for name, recorded in sources.items():
                live = sys.modules.get(name)
                if live is None:
                    continue
                if not isinstance(live, SyntheticModule):
                    rest = "from somewhere else. Load where nothing imports a module of that name."
                elif live.source_text != recorded.get("source_text"):
                    rest = (
                        "with other code. When nothing uses it any more, end it with "
                        f"sys.modules[{name!r}].cleanup()."
                    )
                else:
                    continue
                rows[name] = LoadCollisions._row(
                    "module_has_other_code", "blocker", "synthetic_module", name,
                    f"The module {name!r} is already loaded {rest}",
                )
        return rows

    @staticmethod
    def _find_spells(
            aether: Aether,
            custody: Dict[str, Dict[str, object]],
            frame_of_book: Dict[str, str],
            hosts: Dict[str, AethericFrame],
            taken_frames: Set[str],
    ) -> List[Dict[str, str]]:
        """
        Internal

        Find the recorded classes and functions that are bound already, and those whose address another spell has.

        Contract:
            - Asks for the spell_id that the bind would claim (`_spell_id_to_bind`), in the registry that it would claim
              it in: the Aether's, or that of the live frame when ids count for each frame.
            - A spell that is bound in a live frame which the load brings itself isn't named: it goes with that frame.
            - The code of a class is only read when some frame is alive, so a start with nothing alive costs nothing.
              Without a frame, only a Spellbook that never conjured can still hold an id, and it is found by the
              recorded one.

        Args:
            aether:
                The live Aether.
            custody:
                The recorded spells by custody key, without those whose module has other code.
            frame_of_book:
                The frame of each recorded Spellbook.
            hosts:
                The live frames that the load builds into, by name.
            taken_frames:
                The live frames that the load brings itself.

        Returns:
            List[Dict[str, str]]: A row for each class or function in the way.
        """
        # Documented private seam: the Aether owns the registry that all frames share, and hands it to frames only.
        shared: Optional[SpellIdRegistry] = (
            aether._spell_id_registry if aether.process_wide_unique_spell_ids else None
        )
        rows: List[Dict[str, str]] = []
        digest = SpellCodeDigest(aether._installed_packages) if aether.list_frame_names() else None
        try:
            for custody_key, crystal in custody.items():
                frame_name = frame_of_book.get(str(crystal.get("spellbook_id")))
                if frame_name is None or crystal.get("rebindability") != "hydratable":
                    continue
                spell_id = LoadCollisions._spell_id_to_bind(custody_key, crystal, digest)
                if spell_id is None:
                    continue
                host = hosts.get(frame_name)
                registry = shared
                if registry is None and host is not None:
                    registry = host.spell_id_registry
                owner = None if registry is None else registry.owner_of(spell_id)
                if owner is not None:
                    if owner._aetheric_frame_name not in taken_frames:
                        rows.append(LoadCollisions._bound_row(custody_key, crystal, owner))
                elif host is not None:
                    rows += LoadCollisions._find_address(custody_key, crystal, host)
        finally:
            if digest is not None:
                digest.cleanup()
        return rows

    @staticmethod
    def _spell_id_to_bind(
            custody_key: str,
            crystal: Dict[str, object],
            digest: Optional[SpellCodeDigest],
    ) -> Optional[str]:
        """
        Internal

        Return the spell_id that the load's bind would claim for one recorded spell.

        Contract:
            - A bind takes the code as it is now. So for a class whose module is loaded, it is the id of the live class.
            - The recorded id stands in for a class whose module isn't loaded yet, and when no digest is given.

        Args:
            custody_key:
                The recorded key. It holds the spell_id for a payload without one.
            crystal:
                The recorded spell.
            digest:
                What works out an id, or None to go by the recorded one.

        Returns:
            Optional[str]: The spell_id, or None when the module is loaded and no longer has the class, because then the
                load binds nothing for it.
        """
        module = sys.modules.get(str(crystal.get("root_module_name")))
        if digest is None or module is None:
            return str(crystal.get("id", SpellCrystal.spell_id_of_custody_key(custody_key)))
        target: object = module
        for part in str(crystal.get("root_target_qualname")).split("."):
            # The name is only known from the record, and the module is the user's own.
            target = getattr(target, part, None)
        return None if target is None else digest.spell_id(target)

    @staticmethod
    def _bound_row(custody_key: str, crystal: Dict[str, object], owner: Spellbook) -> Dict[str, str]:
        """
        Internal

        Describe one class or function that a Spellbook holds already.

        Args:
            custody_key:
                The recorded key of the spell.
            crystal:
                The recorded spell.
            owner:
                The live Spellbook that holds the id. It may not have conjured yet.

        Returns:
            Dict[str, str]: The blocker, which says where the class is bound.
        """
        frame_name = owner._aetheric_frame_name
        conduit = owner.conduit
        if conduit is None:
            place = (
                f"a Spellbook of the frame {frame_name!r} that has no conduit yet. End that Spellbook with "
                "cleanup()."
            )
        else:
            place = (
                f"the conduit {conduit.name!r} of the frame {frame_name!r}. End that conduit, or in a dynamic world "
                "take it out with cleanup_spell."
            )
        return LoadCollisions._row(
            "spell_already_bound", "blocker", "spell_crystal", custody_key,
            f"{LoadCollisions._target_name(crystal)} is already bound in {place}",
        )

    @staticmethod
    def _find_address(
            custody_key: str,
            crystal: Dict[str, object],
            host: AethericFrame,
    ) -> List[Dict[str, str]]:
        """
        Internal

        Find out whether another spell has the address that one recorded spell would get in a live frame.

        Args:
            custody_key:
                The recorded key of the spell.
            crystal:
                The recorded spell. Its spellframe or, without one, its name makes the address, with its binding name.
            host:
                The live frame that the spell would be bound in.

        Returns:
            List[Dict[str, str]]: The blocker, or nothing when the address is free.
        """
        spellframe = cast(Optional[str], crystal.get("spellframe_name"))
        spell_name = str(crystal.get("spell_name"))
        binding_name = cast(Optional[str], crystal.get("binding_name"))
        address = SpellInputUtils.make_spell_key_from_parts(
            spellframe=spellframe, spell_name=spell_name, binding_name=binding_name,
        )
        if not host.has_lookup(address):
            return []
        label = repr(spell_name if spellframe is None else spellframe)
        if binding_name is not None:
            label += f" with the binding name {binding_name!r}"
        return [LoadCollisions._row(
            "address_taken", "blocker", "spell_crystal", custody_key,
            f"Another spell is already bound as {label} in the frame {host.name!r}, where "
            f"{LoadCollisions._target_name(crystal)} would be. End its conduit, or in a dynamic world take it out with "
            "cleanup_spell.",
        )]

    @staticmethod
    def _find_roots(
            aether: Aether,
            brought: Dict[str, Dict[str, Dict[str, object]]],
    ) -> List[Dict[str, str]]:
        """
        Internal

        Find out whether the load brings a MutationResearch or a Nexus while the live one is active.

        Args:
            aether:
                The live Aether, which owns both.
            brought:
                What the load is going to build.

        Returns:
            List[Dict[str, str]]: A blocker for each of the two that is active.
        """
        rows: List[Dict[str, str]] = []
        if "mutation_research" in brought and aether.mutation_research.activated:
            rows.append(LoadCollisions._row(
                "mutation_research_active", "blocker", "mutation_research", "root",
                "MutationResearch is active. Switch it off with MutationResearch().deactivate(). The load then "
                "replaces its settings and its research sets.",
            ))
        if "nexus" in brought and aether.nexus.activated:
            rows.append(LoadCollisions._row(
                "nexus_active", "blocker", "nexus", "root",
                "Nexus is active. Switch it off with Nexus().deactivate(). The load then replaces its settings.",
            ))
        return rows

    @staticmethod
    def _target_name(crystal: Dict[str, object]) -> str:
        """
        Internal

        Return the full name of a recorded class or function, such as "shop.Cart".

        Args:
            crystal:
                The recorded spell.

        Returns:
            str: Its module and its qualified name.
        """
        return f"{crystal.get('root_module_name')}.{crystal.get('root_target_qualname')}"

    @staticmethod
    def _row(check: str, severity: str, kind: str, key: str, detail: str) -> Dict[str, str]:
        """
        Internal

        Put one finding into the shape that the admission view of a report has.

        Args:
            check:
                What was found, such as "frame_name_taken".
            severity:
                "blocker", "skipped_existing" or "info".
            kind:
                The recorded kind of the thing, such as "frame".
            key:
                Its recorded key.
            detail:
                One or two sentences for people.

        Returns:
            Dict[str, str]: The row.
        """
        return {"check": check, "severity": severity, "kind": kind, "key": key, "detail": detail}
