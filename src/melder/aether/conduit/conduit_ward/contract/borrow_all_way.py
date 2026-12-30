from enum import StrEnum


class BorrowAllWay(StrEnum):
    """
    The two ways a conduit borrows all from another it is linked to (#565): by SpellIndex or by spell id.

    Contract:
        - `indexes` borrows every SpellIndex of the lender, so the borrower follows its notches and index moves.
        - `spell_ids` borrows every version the lender owns, each by its own id, so what is held stays held.
        - `mark` is the reason that the loans made under a way carry, beside any reason of their own. It holds no
          ids, so it reads the same after a load.
        - A cluster that shares everything borrows all by index as a switch of its own (#584): its loans carry
          `cluster_mark`, which begins with the cluster's share mark, so that its leave finds them.
    """

    indexes = "indexes"
    spell_ids = "spell_ids"

    @property
    def mark(self) -> str:
        """
        The reason that this way's loans carry.

        Returns:
            str: "borrow_all:<way>".
        """
        return f"borrow_all:{self.value}"

    @staticmethod
    def cluster_mark(cluster_name: str, lender_id: str) -> str:
        """
        The reason that the loans of a sharing cluster carry, from one lender (#584).

        Args:
            cluster_name: The cluster.
            lender_id: The lending conduit's id.

        Returns:
            str: "cluster:<name>:<lender_id>:all".
        """
        return f"cluster:{cluster_name}:{lender_id}:all"

    @staticmethod
    def is_mark(reason: str) -> bool:
        """
        Tell whether a loan's reason is one that borrow all gave it, by hand or as a sharing cluster's.

        Contract:
            - Such a loan comes back when borrow all is switched on again, so it is not asked for one by one.
            - A root share of a default cluster ends in a spell_id, so it never reads as a sharing cluster's mark.

        Args:
            reason: A reason of a contract detail.

        Returns:
            bool: True for a mark of either way, or of a sharing cluster.
        """
        return reason.startswith("borrow_all:") or (reason.startswith("cluster:") and reason.endswith(":all"))
