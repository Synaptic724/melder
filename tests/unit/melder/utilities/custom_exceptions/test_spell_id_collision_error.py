"""
Unit: `SpellIdCollisionError`, the duplicate spell-ID guard's typed refusal (0.2.8324, GitHub #356).

The guard of `Spellbook.bind` and `Spellbook.bind_inactive` raised a plain `RuntimeError`, so a caller that must tell a
collision apart from any other failure could only match its message. The typed error is a `RuntimeError` subclass,
so every `except RuntimeError` keeps catching it, carries the colliding `spell_id`, and keeps the message byte for
byte: `already_registered` owns the text the guard raised through 0.2.8323.
"""
import pytest

import melder
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError

SPELL_ID = "5f" * 32


def _message_through_0_2_8323(spell_id: str) -> str:
    """
    The guard's message as `Spellbook.bind` raised it through 0.2.8323, copied from that source.

    Args:
        spell_id: The colliding spell_id.

    Returns:
        str: The exact text, embedded newlines included.
    """
    return (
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
    )


def test_it_is_a_runtime_error_so_existing_handlers_keep_catching_it() -> None:
    """A subclass of RuntimeError: `except RuntimeError` still catches the guard's refusal."""
    assert issubclass(SpellIdCollisionError, RuntimeError)
    with pytest.raises(RuntimeError):
        raise SpellIdCollisionError.already_registered(spell_id=SPELL_ID)


def test_already_registered_keeps_the_guard_message_byte_for_byte() -> None:
    """The builder writes exactly the text the guard raised through 0.2.8323, so text matchers keep working."""
    error = SpellIdCollisionError.already_registered(spell_id=SPELL_ID)
    assert str(error) == _message_through_0_2_8323(SPELL_ID)
    assert error.args == (_message_through_0_2_8323(SPELL_ID),)


def test_the_error_names_the_colliding_spell_id() -> None:
    """`spell_id` is the id the object is already registered under."""
    assert SpellIdCollisionError.already_registered(spell_id=SPELL_ID).spell_id == SPELL_ID


def test_direct_construction_is_keyword_only() -> None:
    """The constructor takes `spell_id` and `message` by keyword, so the two strings cannot be swapped."""
    error = SpellIdCollisionError(spell_id=SPELL_ID, message="custom text")
    assert (error.spell_id, str(error)) == (SPELL_ID, "custom text")
    with pytest.raises(TypeError):
        SpellIdCollisionError(SPELL_ID, "custom text")  # positional arguments are refused


def test_the_package_root_exports_it() -> None:
    """`from melder import SpellIdCollisionError` gives the type the guard raises, and `__all__` lists it."""
    assert melder.SpellIdCollisionError is SpellIdCollisionError
    assert "SpellIdCollisionError" in melder.__all__
