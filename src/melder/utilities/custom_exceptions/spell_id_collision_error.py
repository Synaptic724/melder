class SpellIdCollisionError(RuntimeError):
    """
    Purpose:
        Signal that `Spellbook.bind` or `Spellbook.bind_inactive` refused an object because it is already
        registered: its spell_id - the SHA256 of its code - is taken. A typed refusal, so a caller can tell this
        collision apart from any other failure without matching the message (0.2.8324, GitHub #356).

    Raised When:
        The duplicate spell-ID guard of `bind` or `bind_inactive` finds the new spell_id among the Book's own
        versions, active or parked, or in the frame's registry, which spans the process's frames by default and only
        the Book's frame under per-frame spell ids. Nothing is registered when it is raised.

    What To Do About It:
        Use the spell already registered (another conduit shares it through a link or a contract), or `cleanup_spell`
        it and bind it again to change how it is bound; a changed object is a new spell_id, staged with
        `bind_inactive` and reached with a notch. `Spellbook.registered_spell_id(target)` asks the same question
        before binding, without registering anything.

    Contract:
        - A `RuntimeError`: code that catches `RuntimeError`, or matches the message, keeps working.
        - `spell_id` is the colliding spell_id.
        - The guard builds it through `already_registered(...)`, which owns the message: the text the guard raised as
          a plain `RuntimeError` through 0.2.8323, byte for byte.

    Owned State:
        - `spell_id`: the spell_id the object is already registered under.

    Registration:
        A public exception type; import, raise and catch freely. Like every Melder class it is refused as a spell
        registration.

    Subsystem Context:
        One of the `utilities/custom_exceptions/` types. It imports nothing from the runtime, so the Spellbook depends
        on it and not the other way round.

    System Context:
        Fires in the binding layer, at the guard of `bind` and `bind_inactive`, after the new spell's spell_id is
        computed and before anything is registered.

    AGENT_ACCESS: public

    AGENT_PURPOSE:
        access: public. Raised by bind/bind_inactive when the object is already registered (its spell_id is taken);
        error.spell_id names it. Use the registered spell, or cleanup_spell it and bind again; ask first with
        Spellbook.registered_spell_id(obj).
    """

    __slots__ = ("spell_id",)

    def __init__(self, *, spell_id: str, message: str) -> None:
        """
        Construct a spell-ID collision refusal.

        Args:
            spell_id:
                The spell_id the object is already registered under.
            message:
                The remediation-bearing message; `already_registered(...)` writes the guard's.

        Contract:
            - Keyword-only, so the two strings cannot be swapped; the message is the exception's only argument.

        Threading:
            Plain construction; no shared state.

        Lifecycle / Cleanup:
            None - it is an exception value.

        Returns:
            None.
        """
        super().__init__(message)
        self.spell_id: str = spell_id

    @classmethod
    def already_registered(cls, *, spell_id: str) -> SpellIdCollisionError:
        """
        Build the refusal the duplicate spell-ID guard of `bind` and `bind_inactive` raises.

        Contract:
            - The message is the guard's text through 0.2.8323, unchanged: what a spell_id is, that one object is
              one spell, and the remedies - use the registered spell, or `cleanup_spell` it and bind again, or stage a
              changed object with `bind_inactive` and notch to it.
            - Pure: builds the error, raises nothing.

        Args:
            spell_id: The colliding spell_id.

        Returns:
            SpellIdCollisionError: The error, naming `spell_id`.
        """
        return cls(
            spell_id=spell_id,
            message=(
                "Spell ID collision detected: this object is already registered as spell_id "
                f"{spell_id}. A spell_id is the SHA256 of the object's code (its methods, \n"
                "constructor, class-level values and base classes, or an existing object's class and \n"
                "data), and one object is one spell: registering it again - under another binding \n"
                "name, existence or spellframe, or in another Spellbook where spell_ids are unique \n"
                "(the process by default, the frame under per-frame spell ids) - is refused. Use the \n"
                "spell already registered (another conduit shares it through a link or a contract), \n"
                "or cleanup_spell it and bind it again to change how it is bound. A changed method, \n"
                "constructor, class-level value or base class is a new spell_id: stage it with \n"
                "bind_inactive and notch to it."
            ),
        )
