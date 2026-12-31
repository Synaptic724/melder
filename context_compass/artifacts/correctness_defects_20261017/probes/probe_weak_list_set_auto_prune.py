"""Probe: WeakConcurrentList and WeakConcurrentSet removal paths with auto_prune on (GitHub #209; evidence, not a test)."""
import gc
import threading
from typing import Any, List

from melder.utilities.custom_exceptions.dead_reference_error import DeadReferenceError
from melder.utilities.data_structures.weak_data_structures.weak_concurrent_list import WeakConcurrentList
from melder.utilities.data_structures.weak_data_structures.weak_concurrent_set import WeakConcurrentSet


class Item:
    def __init__(self, label: str) -> None:
        self.label = label

    def __repr__(self) -> str:
        return self.label


def run(name: str, fn: Any) -> None:
    try:
        print(f"{name}: {fn()}")
    except BaseException as error:
        print(f"{name}: RAISED {type(error).__name__}: {error}")


# 1. list.cleanup() while another thread holds the lock / while this thread holds it via `with`.
def other_thread_holds() -> str:
    lst: WeakConcurrentList[Item] = WeakConcurrentList([Item("a")])
    held = threading.Event()
    release = threading.Event()

    def holder() -> None:
        with lst:
            held.set()
            release.wait(2)

    t = threading.Thread(target=holder)
    t.start()
    held.wait(2)
    done: List[str] = []
    c = threading.Thread(target=lambda: (lst.cleanup(), done.append("cleaned")))
    c.start()
    c.join(0.3)
    blocked = c.is_alive()
    release.set()
    t.join(2)
    c.join(2)
    return f"cleanup blocked while other thread held lock={blocked}; finished={done}"


def same_thread_holds() -> str:
    lst: WeakConcurrentList[Item] = WeakConcurrentList([Item("a")])
    out = []
    try:
        with lst:
            lst.cleanup()
            out.append("cleanup returned inside with")
    except BaseException as error:
        out.append(f"then {type(error).__name__}: {error}")
    return "; ".join(out)


run("list.cleanup other-thread lock", other_thread_holds)
run("list.cleanup same-thread lock", same_thread_holds)


# 2. set.pop() of a dead entry: is the node cleaned?
def set_pop_dead() -> str:
    ref = Item("a")
    s: WeakConcurrentSet[Item] = WeakConcurrentSet([ref])
    node = next(iter(s._set))
    del ref
    gc.collect()
    try:
        s.pop()
        return "no raise"
    except DeadReferenceError:
        return f"DeadReferenceError; len={len(s)}; node.cleaned={node.cleaned}"


run("set.pop dead entry", set_pop_dead)


# 3. auto_prune=True with explicit firing paths.
def list_auto_prune_clear() -> str:
    keep = [Item(c) for c in "abcd"]
    lst: WeakConcurrentList[Item] = WeakConcurrentList(keep, auto_prune=True)
    nodes = list(lst._list)
    fired: List[str] = []
    for n in nodes:
        n.add_callback(lambda fired_node, fired=fired: fired.append(repr(fired_node.try_get())))
    lst.clear()
    return f"hooks fired for {fired}; nodes cleaned={[n.cleaned for n in nodes]}; len={len(lst)}"


def list_auto_prune_del() -> str:
    keep = [Item(c) for c in "abc"]
    lst: WeakConcurrentList[Item] = WeakConcurrentList(keep, auto_prune=True)
    del lst[0]
    return f"after del lst[0]: {lst.to_list()}"


def list_auto_prune_remove() -> str:
    keep = [Item(c) for c in "abc"]
    lst: WeakConcurrentList[Item] = WeakConcurrentList(keep, auto_prune=True)
    lst.remove(keep[0])
    return f"after remove(a): {lst.to_list()}"


def list_auto_prune_del_slice() -> str:
    keep = [Item(c) for c in "abcdef"]
    lst: WeakConcurrentList[Item] = WeakConcurrentList(keep, auto_prune=True)
    del lst[0:2]
    return f"after del lst[0:2]: {lst.to_list()}"


def set_auto_prune_clear() -> str:
    keep = [Item(c) for c in "ab"]
    s: WeakConcurrentSet[Item] = WeakConcurrentSet(keep, auto_prune=True)
    s.clear()
    return f"len={len(s)}"


def set_auto_prune_batch_update() -> str:
    keep = [Item(c) for c in "ab"]
    s: WeakConcurrentSet[Item] = WeakConcurrentSet(keep, auto_prune=True)
    s.batch_update(lambda values: None)
    return f"len={len(s)}"


run("list auto_prune clear", list_auto_prune_clear)
run("list auto_prune del[0]", list_auto_prune_del)
run("list auto_prune remove(a)", list_auto_prune_remove)
run("list auto_prune del[0:2]", list_auto_prune_del_slice)
run("set auto_prune clear", set_auto_prune_clear)
run("set auto_prune batch_update", set_auto_prune_batch_update)
