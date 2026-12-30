from enum import StrEnum


class BorrowAllWay(StrEnum):
    """
    The two ways a conduit borrows all from another it is linked to (#565): by SpellIndex or by spell id.

    Contract:
        - `indexes` borrows every SpellIndex of the lender, so the borrower follows its notches and index moves.
        - `spell_ids` borrows every version the lender owns, each by its own id, so what is held stays held.
        - `mark` is the reason that the loans made under a way carry, beside any reason of their own. It holds no
          ids, so it reads the same after a load.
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
    def is_mark(reason: str) -> bool:
        """
        Tell whether a loan's reason is one that borrow all gave it.

        Args:
            reason: A reason of a contract detail.

        Returns:
            bool: True for a mark of either way.
        """
        return reason.startswith("borrow_all:")
