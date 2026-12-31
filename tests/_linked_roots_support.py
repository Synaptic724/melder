"""
Shared helpers for tests about roots that lend to each other, and about who closes what (wave 3 of #497).

A `World` makes roots in one frame. Its classes write down when they are closed, how often, and whether what they had
taken from a lender was still open then.
"""
from typing import Any, Dict, List, Optional, Tuple

from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from tests._threads_beside_changes_support import new_book


class Closings:
    """
    What was closed, in its order.

    Contract:
        - Keeps the closed objects, so that no other object can get the id of one of them.
        - `after_what_it_used` has each object that was closed when the thing that it had taken was closed already.
    """

    def __init__(self) -> None:
        """Start with nothing closed."""
        self.objects: List[object] = []
        self.after_what_it_used: List[object] = []

    def times(self, thing: object) -> int:
        """
        Count how often one object was closed.

        Args:
            thing: The object.

        Returns:
            int: 0 when nobody has closed it.
        """
        return sum(1 for closed in self.objects if closed is thing)

    def names(self) -> List[str]:
        """
        Name the closed objects.

        Returns:
            List[str]: Their classes, in the order of closing.
        """
        return [type(closed).__name__ for closed in self.objects]


class WardStandIn:
    """
    Stands in for a conduit's ward in tests of a cluster alone, and writes down what the conduit was to give back.

    Contract:
        - `given_back` has the mark of each call, in its order, and `ended` each link that a leave or a cluster's end
          asked it to end, as the peer's id and the cluster's name.
    """

    def __init__(self) -> None:
        """Start with nothing given back."""
        self.given_back: List[str] = []
        self.ended: List[Tuple[str, str]] = []

    def _give_back_shares(self, mark: str) -> None:
        """
        Write one call down.

        Args:
            mark: What the root ids begin with of everything that goes back.
        """
        self.given_back.append(mark)

    def _end_cluster_link(self, peer_conduit: Any, cluster_name: str) -> None:
        """
        Write down a link that the cluster asks to end.

        Args:
            peer_conduit: The other side.
            cluster_name: The cluster.
        """
        self.ended.append((peer_conduit._id, cluster_name))


class World:
    """
    One dynamic frame, whose roots lend to each other.

    Contract:
        - `closings` knows every object of a class from `make()`.
        - Two worlds with other frame names share nothing.
    """

    def __init__(self, frame: str) -> None:
        """
        Name the frame. It comes into being with its first Book.

        Args:
            frame: The frame's name, which is also a value of every class, so that no two tests bind the same code.
        """
        self.frame: str = frame
        self.closings: Closings = Closings()

    def make(self, name: str, takes: Optional[str] = None, base: type = object, **values: Any) -> type:
        """
        Make a class whose objects write down when they are closed.

        Args:
            name: The class's name, which is also its address.
            takes: The name of what it takes through a SpellContract. It has it as `got` then.
            base: What it's built on, such as `dict`.
            **values: Its attributes. Two classes that differ in one of them are two versions.

        Returns:
            type: The new class.
        """
        closings = self.closings

        def close(self: Any) -> None:
            """Write down that this object is closed, and whether what it had taken was closed before it."""
            if takes is not None and closings.times(self.got):
                closings.after_what_it_used.append(self)
            closings.objects.append(self)

        body: Dict[str, Any] = {"__module__": __name__, "__qualname__": name, "frame": self.frame, "close": close}
        body.update(values)
        if takes is not None:
            wanted = SpellContract(spell=type(takes, (), {}))

            def __init__(self: Any, got: Any = wanted) -> None:
                """Keep what came through the contract."""
                self.got = got

            body["__init__"] = __init__
        return type(name, (base,), body)

    def root(self, name: str, *spells: Dict[str, Any]) -> Conduit:
        """
        Conjure a dynamic root.

        Args:
            name: The root's name.
            *spells: What to bind first; each is what `bind()` takes.

        Returns:
            Conduit: The root.
        """
        book = new_book(self.frame, disposal=["close"])
        for spell in spells:
            book.bind(**spell)
        return book.conjure(dynamic=True, name=name)

    def lender(self, name: str, thing: str, existence: str = "unique") -> Conduit:
        """
        Conjure a root that owns one spell, which others may borrow.

        Args:
            name: The root's name.
            thing: The name of the class that it owns.
            existence: How long its objects live.

        Returns:
            Conduit: The root.
        """
        return self.root(name, {"spell": self.make(thing), "existence": existence, "permissions": "create"})

    def frame_ends(self, conduit: Conduit) -> None:
        """
        End the whole frame.

        Args:
            conduit: Any root in it.
        """
        conduit._aetheric_frame.cleanup()


def spell_id_of(conduit: Conduit, name: str) -> str:
    """
    Return the active version of a spell by its name.

    Args:
        conduit: The root that owns it.
        name: The class's name.

    Returns:
        str: The spell_id.
    """
    return next(spell.spell_id for spell in conduit._spellbook._spells.values() if spell.spell.__name__ == name)


def pull(borrower: Conduit, lender: Conduit, name: str, **options: Any) -> None:
    """
    Link two roots, if they aren't yet, and lend one spell over the link.

    Args:
        borrower: Who gets it.
        lender: Who owns it.
        name: The class's name.
        **options: Handed on to `add_spell_to_contract`.
    """
    if borrower._conduit_ward._find_contract(lender) is None:
        borrower.link(lender)
    borrower.add_spell_to_contract(spell_id=spell_id_of(lender, name), conduit=lender, **options)


def names_of_links(conduit: Conduit) -> List[str]:
    """
    Name the roots that a root is linked to.

    Args:
        conduit: The root.

    Returns:
        List[str]: Their names, sorted.
    """
    return sorted(str(peer.name) for peer in conduit._conduit_ward._get_links())
