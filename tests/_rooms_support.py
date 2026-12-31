"""
Shared helpers for tests about rooms, and about the access rules of the frames that they are on (wave 5 of #497).

`Rooms` makes dynamic frames with two spells each, switches Nexus on, and opens rooms. What a room sees and may do is
asked through the room's own viewer and commands, as an agent would.
"""
from typing import Any, Callable, Dict, Optional

import melder as md
from melder.aether.conduit.conduit import Conduit
from melder.nexus.acl.builder.frame_acl_builder import FrameACLBuilder
from melder.nexus.nexus import Nexus
from melder.nexus.rift.rift import Rift
from tests._threads_beside_changes_support import make_class


class Rooms:
    """
    Dynamic frames with a `Store` and a `Vault` each, an activated Nexus, and rooms on those frames.

    Contract:
        - Each frame's rules start with imports allowed, so that a test can see each of the three families change: the
          spells that a room sees, whether it gets the root, and whether its code may import.
        - A frame's root has the frame's name with `-root` behind it.
    """

    def __init__(
            self,
            *frames: str,
            most_frames: Optional[int] = None,
            timeout: float = 5.0,
            gated: bool = True,
            disposal: Optional[Callable[[object], None]] = None,
    ) -> None:
        """
        Make the frames, and switch Nexus on for them.

        Args:
            *frames: Their names, which are also a value of every class, so that no two tests bind the same code.
            most_frames: How many frames may have rooms at once. None keeps the setting as it comes, which is one.
            timeout: How long a refresh or the end of a room waits for the threads inside, in seconds.
            gated: Whether a refresh waits for the threads inside at all.
            disposal: What the `close` of each frame's spells does. None binds them without one.
        """
        self.roots: Dict[str, Conduit] = {frame: self._make_root(frame, disposal) for frame in frames}
        self.nexus: Nexus = Nexus()
        configuration = self.nexus.create_configuration()
        configuration.with_rift_creation_enabled(True)
        configuration.with_direct_rift_access(True)
        configuration.with_allowed_target_frame_names(list(frames))
        configuration.with_projection_refresh_gate(gated)
        configuration.with_projection_refresh_gate_timeout_seconds(timeout)
        configuration.with_projection_refresh_gate_poll_interval_seconds(0.01)
        if most_frames is not None:
            configuration.with_multiple_target_frames(True)
            configuration.with_max_target_frame_count(most_frames)
        self.nexus.activate(configuration)
        for frame in frames:
            self.rules(frame).begin_codegen_change().use_profile("permissive").commit_change()

    @staticmethod
    def _make_root(frame: str, disposal: Optional[Callable[[object], None]]) -> Conduit:
        """
        Conjure the dynamic root of one frame that rooms may be on.

        Args:
            frame: The frame's name.
            disposal: What the `close` of its spells does, if they have one.

        Returns:
            Conduit: The root.
        """
        configuration = md.SpellbookConfiguration(frame)
        if disposal is not None:
            configuration = configuration.with_disposal_method_names(["close"])
        book = md.Spellbook(aetheric_frame=frame, configuration=configuration.with_defaults().finalize())
        book.configure_aether_frame(
            system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=True, ai_native=True,
        )
        values: Dict[str, Any] = {"frame": frame} if disposal is None else {"frame": frame, "close": disposal}
        for name in ("Store", "Vault"):
            book.bind(spell=make_class(name, **values), existence="unique", permissions="create")
        return book.conjure(name=f"{frame}-root")

    def rules(self, frame: str) -> FrameACLBuilder:
        """
        Return what changes the access rules of a frame.

        Args:
            frame: The frame's name.

        Returns:
            FrameACLBuilder: The frame's one builder.
        """
        return self.nexus.get_frame_acl_builder(frame)

    def show_spells(self, frame: str, visible: bool, **contract: str) -> None:
        """
        Show or hide every spell of a frame, in one change of its view rules.

        Args:
            frame: The frame's name.
            visible: Whether rooms may see them.
            **contract: `contract_name`, when a test changes another set than the rooms read.
        """
        self.rules(frame).begin_view_change(**contract).set_spell_operation("visible", allow=visible).commit_change()

    def open(self, name: str, *frames: str, kind: str = "codegen") -> Rift:
        """
        Open a room, and put it on some frames.

        Args:
            name: The room's name.
            *frames: The frames that it's on.
            kind: Which kind of room.

        Returns:
            Rift: The room's Rift.
        """
        rift = self.nexus.create_rift(
            configuration=self.nexus.create_rift_configuration().with_space_type(kind), rift_name=name,
        )
        rift.mark_active()
        for frame in frames:
            rift.create_frame_link(frame)
        return rift

    @staticmethod
    def seen(rift: Rift, frame: str) -> int:
        """
        Count the spells of a frame that a room sees.

        Args:
            rift: The room's Rift.
            frame: The frame's name.

        Returns:
            int: 2 when nothing is hidden.
        """
        return len(rift.space.frame_viewer.list_visible_target_ids(frame_name=frame, source_kind="spell"))

    @staticmethod
    def gets_the_root(rift: Rift, frame: str) -> bool:
        """
        Tell whether a room's command hands out the root of a frame.

        Args:
            rift: The room's Rift.
            frame: The frame's name.

        Returns:
            bool: False when the command refuses it.
        """
        try:
            return bool(rift.space.command_system.get_conduit_by_name(f"{frame}-root", frame_name=frame))
        except ValueError as refused:
            assert "disabled" in str(refused)
            return False

    @staticmethod
    def may_import(rift: Rift, frame: str) -> bool:
        """
        Tell whether a room's code may import.

        Args:
            rift: The room's Rift.
            frame: The frame's name.

        Returns:
            bool: Whether `import json` was accepted.
        """
        answer = rift.space.command_system.execute_codegen("import json\nresult = 1\n", frame_name=frame)
        return bool(answer["accepted"])

    @staticmethod
    def call_inside(rift: Rift, work: Callable[[], object]) -> object:
        """
        Run something from inside a room, as the target of its workstation.

        Args:
            rift: The room's Rift.
            work: What to run.

        Returns:
            object: What it returned.
        """
        rift.space.workstation.bind_method("work", work, weak_ref=False)
        rift.space.workstation.set_target("work", store="methods")
        return rift.space.workstation.call_target()
