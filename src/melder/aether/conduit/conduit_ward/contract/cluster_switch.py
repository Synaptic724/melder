from typing import Set

from melder.aether.conduit.conduit_ward.contract.borrow_all_way import BorrowAllWay
from melder.utilities.general_base.cleanable import Cleanable


class ClusterSwitch(Cleanable):
    """
    One cluster's switch on a link: how one side gets what the other one has for that cluster (#584, #599).

    Purpose:
        A cluster that shares everything switches borrow all on between each pair of members; a cluster without
        share-everything switches it on for the lender's cluster spells alone. The switch is what carries the lender's
        later changes, on the paths that borrow all uses.

    Contract:
        - `way` is by SpellIndex or by spell id, as the cluster is set (GitHub #599).
        - `cluster_spells_only` limits it to the lender's cluster spells (`unique_per_conduit_cluster`); False borrows
          everything that the lender has.
        - `bring_parts` also borrows what each lent version builds with, for a switch on cluster spells whose cluster
          links dependencies.
        - `stopped` holds the ids of the indexes that somebody stopped sharing. They aren't lent until the switch is
          made again, by a refresh or a join.
        - The loans it makes carry its mark (`BorrowAllWay.cluster_mark`), beside whatever the borrower had asked for
          itself, so that a leave removes the mark and leaves the rest.

    Threading:
        Read and written under the lock of the contract that holds it.

    Lifecycle / Cleanup:
        Owned by its contract, which cleans it up when the switch goes or the link ends.

    Registration:
        MELDER KERNEL - guarded. Made by `ConduitWard`, never by a user.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. How a cluster lends over one link. Melder kernel machinery: read it to understand the runtime,
        do not drive it directly.
    """

    __slots__ = Cleanable.__slots__ + ["way", "cluster_spells_only", "bring_parts", "stopped"]

    def __init__(self, way: BorrowAllWay, *, cluster_spells_only: bool = False, bring_parts: bool = False) -> None:
        """
        Make a switch with nothing stopped.

        Args:
            way: By SpellIndex or by spell id.
            cluster_spells_only: Whether only the lender's cluster spells are lent.
            bring_parts: Whether each lent version's parts are borrowed too.

        Returns:
            None.
        """
        super().__init__()
        self.way: BorrowAllWay = way
        self.cluster_spells_only: bool = cluster_spells_only
        self.bring_parts: bool = bring_parts
        self.stopped: Set[str] = set()

    def cleanup(self) -> None:
        """
        Forget the switch. A second call does nothing.

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        self.stopped.clear()
        del self.stopped
        del self.way
        del self.cluster_spells_only
        del self.bring_parts
