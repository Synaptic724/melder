# Linking conduits and borrowing spells

Read this when one conduit must use spells that another conduit owns.
Level: beginner to expert.

Surface: `md.Spellbook`, `md.Conduit` (`conjure(dynamic=True)`, `link`, `add_spell_to_contract`, `sever_link`,
`get_links`, `meld`), `md.UnresolvedInputError`, `md.SpellbookValidationError`

Sharing takes two steps between root conduits of a dynamic world: `link` opens the relationship, then the borrower
pulls each spell across it. The conduit you name must own the spell; an owner never pushes.

## Beginner: Link, borrow one spell, sever

```python
import melder as md


class Directory:
    """One directory, used by two conduits."""

    def lookup(self, name: str) -> str:
        """Return the entry for a name."""
        return f"{name}: found"


def main() -> None:
    """Borrow one spell across a link, then sever the link."""
    owner_book = md.Spellbook()
    spell_id = owner_book.bind(spell=Directory, existence="unique")  # bind returns the spell_id
    owner = owner_book.conjure(dynamic=True, name="owner")
    borrower = md.Spellbook().conjure(name="borrower")

    owner.link(borrower)  # the relationship; it shares nothing yet
    borrower.add_spell_to_contract(spell_id=spell_id, conduit=owner)  # the borrower pulls from the owner
    shared = borrower.meld(Directory)
    assert shared is owner.meld(Directory)  # unique: the same object on both sides
    print(shared.lookup("ada"))  # prints: ada: found

    owner.sever_link(borrower)  # every loan over the link ends
    try:
        borrower.meld(Directory)
    except KeyError:
        print("borrower lost Directory")  # prints: borrower lost Directory
    assert owner.meld(Directory) is shared  # the owner keeps its object
    borrower.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Intermediate: Dependencies and lifetimes across a link

Borrowing a class also borrows the parts it is built with. The spell's `existence` says which object each side gets.

```python
import melder as md


class Repository:
    """Comes along when the service is borrowed."""


class Service:
    """Uses the repository."""

    def __init__(self, repository: Repository) -> None:
        """Keep the repository."""
        self.repository = repository


class Session:
    """One per conduit."""


def main() -> None:
    """Borrow a class with a dependency, and a per-conduit class."""
    owner_book = md.Spellbook()
    owner_book.bind(spell=Repository, existence="unique")
    service_id = owner_book.bind(spell=Service, existence="unique")
    session_id = owner_book.bind(spell=Session, existence="unique_per_conduit")
    owner = owner_book.conjure(dynamic=True, name="owner")
    borrower = md.Spellbook().conjure(name="borrower")
    owner.link(borrower)

    borrower.add_spell_to_contract(spell_id=service_id, conduit=owner)  # Repository comes too
    borrower.add_spell_to_contract(spell_id=session_id, conduit=owner)
    assert borrower.meld(Service).repository is owner.meld(Repository)
    print(borrower.meld(Session) is owner.meld(Session))  # prints: False
    print([conduit.name for conduit in owner.get_links()])  # prints: ['borrower']
    borrower.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Advanced: Borrow a class and supply its part yourself

`link_dependencies=False` borrows the class alone. Pass the parts at meld, or borrow them later.

```python
import melder as md


class Repository:
    """The owner's storage."""

    def __init__(self, name: str = "shared") -> None:
        """Remember which storage this is."""
        self.name = name


class Job:
    """Works on a repository."""

    def __init__(self, repository: Repository) -> None:
        """Keep the repository."""
        self.repository = repository


def main() -> None:
    """Borrow Job without its Repository, then supply one."""
    owner_book = md.Spellbook()
    owner_book.bind(spell=Repository, existence="unique")
    job_id = owner_book.bind(spell=Job, existence="many")
    owner = owner_book.conjure(dynamic=True, name="owner")
    borrower = md.Spellbook().conjure(name="borrower")
    owner.link(borrower)
    borrower.add_spell_to_contract(spell_id=job_id, conduit=owner, link_dependencies=False)

    try:
        borrower.meld(Job)
    except md.SpellbookValidationError:
        print("Repository is not visible here")  # prints: Repository is not visible here
    mine = borrower.meld(Job, override={"repository": Repository("mine")})
    print(mine.repository.name)  # prints: mine
    print(owner.meld(Job).repository.name)  # prints: shared
    borrower.cleanup()
    owner.cleanup()


if __name__ == "__main__":
    main()
```

## Expert: What a borrower keeps when a loan ends

Objects already built keep what they were built with. Nothing new is built from a spell you no longer borrow.

```python
import melder as md


class Engine:
    """Owned by the parts conduit."""


class Car:
    """Owned by the assembly conduit; built with a borrowed Engine."""

    def __init__(self, engine: Engine) -> None:
        """Keep the engine."""
        self.engine = engine


def main() -> None:
    """Build from a borrowed part, end the loan and build again."""
    parts_book = md.Spellbook()
    engine_id = parts_book.bind(spell=Engine, existence="unique")
    parts = parts_book.conjure(dynamic=True, name="parts")
    assembly_book = md.Spellbook()
    assembly_book.bind(spell=Car, existence="many")
    assembly = assembly_book.conjure(name="assembly")

    parts.link(assembly)
    assembly.add_spell_to_contract(spell_id=engine_id, conduit=parts)
    first = assembly.meld(Car)
    parts.sever_link(assembly)
    assert first.engine is parts.meld(Engine)  # the built car keeps its engine
    try:
        assembly.meld(Car)
    except md.UnresolvedInputError:
        print("no Engine for a new Car")  # prints: no Engine for a new Car
    assembly.cleanup()
    parts.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- Link first: borrowing without a link raises `RuntimeError` (`No contract found for conduit ID '...'. Please link to
  this conduit prior to spell contract initiation.`).
- Name the owner: pushing your own spell to the borrower raises `RuntimeError` (`Spell 'Directory' is not owned by
  this conduit, cannot contract it.`).
- A link alone shares nothing: the meld raises `KeyError` (`[MELD] No spell found for frame=...`).
- `link` refuses: itself (`Cannot link a conduit to itself.`), a lesser conduit as target, a lesser conduit as caller
  (`Only normal conduits can manage link services.`) and a conduit of another frame.
- Borrowing the same spell again returns True and changes nothing.
- Severing again raises `RuntimeError` (`No contract found to sever with the target conduit.`).
- A borrowed `unique` is the owner's object; `unique_per_conduit` gives the borrower its own; `many` is new each time.
- A borrowed class is built with what your conduit can see. A part you cannot see raises
  `md.SpellbookValidationError` at meld.
- A borrowed spell fills a plain annotation like one you bound: your own `Car(engine: Engine)` receives a borrowed
  `Engine`.

## Next

- [borrowing-by-index](borrowing-by-index.md) to follow new versions, borrow everything and give loans back.
- [permissions](permissions.md) for what a borrow may ask.
- [late-binding](late-binding.md) for a dependency the borrower names but does not own.
