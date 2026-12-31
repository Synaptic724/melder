"""
Component: the roots of a frame are listed while another thread conjures some and ends them (GitHub #545).
"""
from typing import Iterator

import pytest

from melder.aether.aether import Aether
from tests._threads_beside_changes_support import Threads, new_book, reset_aether


@pytest.fixture(autouse=True)
def fresh_world() -> Iterator[None]:
    """Give each test an Aether of its own."""
    reset_aether()
    yield
    reset_aether()


def test_listing_the_roots_raised_while_another_thread_conjured_and_ended_some() -> None:
    """
    It raised "dictionary changed size during iteration", dozens of times within these 300 roots.

    Now each answer is a whole one: the root that stays is always in it.
    """
    stays = new_book("roots").conjure(dynamic=True, name="stays")

    def come_and_go() -> None:
        """Conjure 300 roots, and end each one at once."""
        for number in range(300):
            new_book("roots").conjure(dynamic=True, name=f"guest {number}").cleanup()

    with Threads() as threads:
        guests = threads.start(come_and_go)
        while guests.is_alive():
            assert stays.id in Aether().list_root_conduit_ids("roots")
            assert "stays" in Aether().list_root_conduit_names("roots")

    assert Aether().list_root_conduit_ids("roots") == (stays.id,)
