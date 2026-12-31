import annotationlib
import datetime
import decimal
import dis
import enum
import fractions
import functools
import hashlib
import inspect
import ipaddress
import os
import pathlib
import re
import site
import struct
import sys
import sysconfig
import types
import typing
import uuid
import weakref
from operator import itemgetter
from typing import Any, ClassVar, Dict, FrozenSet, List, Optional, Tuple

# Melder Imports
from melder.aether.spellbook.bind.code_walk import CodeWalk, Part, Reading
from melder.aether.spellbook.bind.installed_packages import InstalledPackages
from melder.aether.spellbook.spell_compiler.spell_examiner.inspectors.inspector_utility import InspectorUtility
from melder.utilities.general_base.cleanable import Cleanable


#region SpellCodeDigest


class SpellCodeDigest(Cleanable):
    """
    Compute a registration target's spell_id: the SHA256 of its code and, for an existing object, its data.

    Purpose:
        A spell_id names WHAT was registered, never HOW it was bound (the owner, 2026-10-18: "the object's binding
        handle shouldn't be part of its SHA256 hash ... we only want to read the object registered its methods, its
        actual code not its docstrings or comments"). This class is the one place that rule lives: `Bind` asks it for
        the id of every class, function and object it registers, and `Bind.spell_id_inspector` asks it to re-derive
        the id of an object that may already be registered.

    Contract:
        - `spell_id(target)` is the SHA256 hex digest of `TAG` ("v5-code"), the interpreter's cache tag
          (`sys.implementation.cache_tag`) and the target's encoding (`target_encoding`), newline-joined. Nothing from
          the bind call - spellframe, binding name, existence, disposal names, resolvable, managed settings - enters
          it; those are the spell's `BindingManifest`, hashed separately.
        - What moves it: any real code change - a method or constructor body, a parameter, a default, an annotation,
          a class-level value, a nested class, a decorator's code, a closure's captured value, a renamed local
          variable, a base class's code outside the standard library - and an existing object's data.
        - What never moves it: docstrings, comments, blank lines, line numbers, the order a class body defines its
          members in, runtime specialization, `sys.monitoring` and `sys.settrace`, executing the same source twice,
          reading a class's annotations, `isinstance` checks and `ABC.register`. That goes for a `singledispatch`
          function too: the abc cache token its closures keep once an abstract class is registered is read as None
          (GitHub #566).
        - A function is a value that has a code object. What only claims to be one, such as the mock that a
          `create_autospec` function keeps, is read as the object it is (GitHub #563).
        - Installed third-party code (decision B, the owner 2026-10-18): a class, metaclass or function whose module
          file lies under an installed site-packages directory is NAMED by its qualified name and distribution
          version, never digested; an object of such a class is its type, that version and its address-free repr.
          The distribution is the one whose files hold that module (`InstalledPackages`, 0.2.8363, GitHub #463).
          Application code - the project's modules, `__main__`, editable installs, a module that cannot be located -
          is digested. Melder's own objects encode by type only (`ref:`); a Melder class in an MRO is code like any
          other (digested from source, named by version when installed).
        - Deterministic: the same code, data and interpreter give the same id in every process, hash seed and GIL
          mode. Compiled instructions differ between Python minor versions and under -O, so ids are per interpreter.
        - A function cached with `functools.cache` or `lru_cache` is the function it wraps and the cache's `maxsize`
          and `typed`; what was cached never counts. A `partialmethod`, `singledispatchmethod`,
          `DynamicClassAttribute` or `enum.property` is what it keeps (GitHub #561).
        - Each thing behind a target is read once, however many ways lead to it, and data is read to any depth
          (`CodeWalk`, GitHub #409 and #411).
        - What holds itself is written by what each thing holds and how they hang together, not by where the reading
          started or the order of a set (GitHub #554).
        - Never raises for a target: an unknown value encodes as `opaque:<type>`, a failing repr as a placeholder,
          and reading that runs into Python's recursion limit falls back to the target's type and address-free repr.
        - Runs no target code, except `repr()` of a target with no Python-visible state, of a value type's object and
          of an installed third-party object (the calls the retired fingerprint made). Reads go through type and
          instance dictionaries, `type.__getattribute__`, `object.__getattribute__` and `inspect.getattr_static`, and
          containers are walked through their builtin base type, so a target's `__getattr__`, `__iter__` or
          `__eq__` never runs.
        - Not part of an id: code a target only names (a module-level helper its methods call, a class referenced as
          a class-level value unless nested in it). Those are other objects; when they are spells, their own ids move.

    Threading / Concurrency:
        Holds no lock. Its memos are not thread-safe, so one instance serves one caller at a time (the
        `InstalledPackages` that many digests share has a lock of its own): `Bind` calls it
        under its own lock, and `Bind.spell_id_inspector` builds a fresh instance per call. Containers, instance
        dictionaries and class namespaces read from a target are copied in one call before they are walked, a set
        by `set.copy` (GitHub #562), so a concurrent writer never makes a walk raise (the walk sees the data as it
        was at that copy).
        `forget_code_memory` runs under the same lock.

    Lifecycle / Cleanup:
        Owns two memos: code-object digests (weakly keyed, so an entry leaves with its code object) and module
        locations. Borrows the Aether's `InstalledPackages`, which knows the package of each installed module, and
        lets go of it at the end. A digest that wasn't given one makes its own, and ends it. Classes, functions
        and objects are encoded afresh at every call because they are mutable: an object is hashed as it is at bind,
        and a class-level value mutated at runtime moves the id; what one call reads is let go of when it returns.
        The memos live until `forget_code_memory` or the end: `Bind` forgets them at the end of the conjure and of
        each later bind window (GitHub #409). `cleanup()` clears and deletes the memos; it is idempotent, and every
        public method raises through `check_cleaned()` afterwards.

    Registration:
        MELDER KERNEL - guarded. Owned by `Bind` (one per Bind, cleaned with it); `Bind.spell_id_inspector` builds its
        own per call. Never bound as a spell.

    Subsystem Context:
        EPIC-2026-10-18-spell_identity_is_the_code, S1. It replaces `Bind.sha256_profile`, which hashed a shallow
        outline of the target (names and signatures, no method body) together with the bind call, so an edited method
        kept its id and one class bound under two names was two spells. Under this rule an edit is a new version an
        agent can stage and notch, and one object is one spell: the existing duplicate-id refusals refuse a second
        registration. The exact encoding is the epic's code-description patch (spell_code_digest).

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. The spell_id rule: the SHA256 of what a registered class, function or object IS - its code,
        inherited code, class-level values and an object's data - never how it was bound. Read it to know why two
        bindings of one class are one spell and why an edited method is a new version.
    """

    __slots__ = Cleanable.__slots__ + [
        "_code_memo",
        "_site_roots",
        "_third_party_memo",
        "_installed_packages",
        "_owns_installed_packages",
    ]

    # The hash domain. Change it whenever the encoding below changes meaning, so an old id is never minted again for
    # different content. #409 kept it: the texts that changed start with `circle:` or stand for a long part with
    # `long:`, and no earlier text could read like either.
    TAG: ClassVar[str] = "v5-code"
    # A str or bytes longer than this is read once through the walk, however many things hold it.
    LONG_SCALAR: ClassVar[int] = 900
    # A tuple shorter than this, of short plain scalars only, is written where it stands, without the walk.
    PLAIN_TUPLE: ClassVar[int] = 9
    PLAIN_TYPES: ClassVar[FrozenSet[type]] = frozenset({int, str, float, bool, bytes, type(None)})
    # Values that hold other values: each is read through the walk, so that no nest of them goes deep in the stack.
    NESTING_TYPES: ClassVar[Tuple[type, ...]] = (
        staticmethod, classmethod, property, functools.cached_property, types.MethodType, functools.partial,
        functools._lru_cache_wrapper, typing.TypeVar, typing.ParamSpec, typing.TypeVarTuple, typing.TypeAliasType,
    )
    # Other wrappers of Python's library that keep the program's functions, read by what they keep (GitHub #561).
    # Exactly these types: a subclass the program makes is read as an object, with its data.
    WRAPPER_TYPES: ClassVar[Tuple[type, ...]] = (
        functools.partialmethod, functools.singledispatchmethod, types.DynamicClassAttribute, enum.property,
    )
    # Class-namespace keys that are not code: the header (module, qualname), the docstring, the descriptors the
    # interpreter makes, a line number, attribute names derived from the methods' code, the annotations cache
    # that reading annotations fills, and the slot names Python writes into a class when one of its objects is
    # copied or pickled (GitHub #555).
    EXCLUDED_CLASS_KEYS: ClassVar[FrozenSet[str]] = frozenset({
        "__module__", "__qualname__", "__doc__", "__dict__", "__weakref__", "__firstlineno__",
        "__static_attributes__", "__annotations_cache__", "__slotnames__",
    })
    # Python 3.14 writes `__annotate_func__ = None` (with the cache) into a class WITHOUT annotations the first time
    # anything reads them, and Melder reads them at bind; it is skipped while None, so an id never depends on whether
    # annotations were read. A class WITH annotations holds its annotate function from creation, and it is encoded.
    ANNOTATE_FUNC_KEY: ClassVar[str] = "__annotate_func__"
    # ABCMeta's registry, mutated by `register` and isinstance checks: its type counts, its contents never do.
    OPAQUE_CLASS_KEYS: ClassVar[FrozenSet[str]] = frozenset({"_abc_impl"})
    SCALAR_TYPES: ClassVar[Tuple[type, ...]] = (bool, int, float, complex, str, bytes, bytearray)
    CONTAINER_TYPES: ClassVar[Tuple[type, ...]] = (tuple, list, set, frozenset, dict, types.MappingProxyType)
    # Value types whose repr is their value (addresses removed, for a user subclass's default repr).
    REPR_VALUE_TYPES: ClassVar[Tuple[type, ...]] = (
        datetime.date, datetime.time, datetime.timedelta, datetime.tzinfo, decimal.Decimal, fractions.Fraction,
        uuid.UUID, pathlib.PurePath, re.Pattern, range, slice, ipaddress.IPv4Address, ipaddress.IPv6Address,
        ipaddress.IPv4Network, ipaddress.IPv6Network,
    )
    BUILTIN_CALLABLE_TYPES: ClassVar[Tuple[type, ...]] = (
        types.BuiltinFunctionType, types.MethodDescriptorType, types.WrapperDescriptorType,
        types.MethodWrapperType, types.ClassMethodDescriptorType, types.GetSetDescriptorType,
        types.MemberDescriptorType,
    )
    WEAKREF_TYPES: ClassVar[Tuple[type, ...]] = (weakref.ref, weakref.ProxyType, weakref.CallableProxyType)
    TYPEVAR_TYPES: ClassVar[Tuple[type, ...]] = (typing.TypeVar, typing.ParamSpec, typing.TypeVarTuple)
    TYPING_MODULES: ClassVar[FrozenSet[str]] = frozenset({"typing", "types", "annotationlib"})
    # Rule 2c of the contract: targets encoded as a value.
    VALUE_TARGET_TYPES: ClassVar[Tuple[type, ...]] = (
        (types.MethodType, functools.partial, functools._lru_cache_wrapper, enum.Enum) + SCALAR_TYPES
        + (tuple, list, set, frozenset, dict) + BUILTIN_CALLABLE_TYPES
    )
    STDLIB_MODULES: ClassVar[FrozenSet[str]] = frozenset(sys.stdlib_module_names) | frozenset({"builtins"})
    CONST_OPCODES: ClassVar[FrozenSet[int]] = frozenset(dis.hasconst)
    EXTENDED_ARG: ClassVar[int] = dis.opmap["EXTENDED_ARG"]
    DOCSTRING_FLAG: ClassVar[int] = inspect.CO_HAS_DOCSTRING

    def __init__(self, installed_packages: Optional[InstalledPackages] = None) -> None:
        """
        Create a digest service with empty memos.

        Contract:
            - Starts with empty memos. The site-packages roots are discovered on first need (a module outside the
              standard library), so a digest that never meets one does no filesystem work.
            - Borrows `installed_packages` when it's given, and never ends it. Without it, the digest makes one of its
              own, which reads nothing before the first installed module, and ends it in `cleanup()`.

        Args:
            installed_packages: The Aether's, for a digest that works for a Book or a load. None for one that stands
                alone.

        Returns:
            None.
        """
        super().__init__()
        self._code_memo: weakref.WeakKeyDictionary[types.CodeType, str] = weakref.WeakKeyDictionary()
        self._site_roots: Optional[Tuple[str, ...]] = None
        self._third_party_memo: Dict[str, bool] = {}
        self._owns_installed_packages: bool = installed_packages is None
        self._installed_packages: InstalledPackages = (
            InstalledPackages() if installed_packages is None else installed_packages
        )

    def cleanup(self) -> None:
        """
        Drop the memos; the digest cannot be used afterwards.

        Contract:
            - Idempotent: a second call returns at once.
            - Clears, then deletes, the memos and the site roots. Ends its `InstalledPackages` only when it made it
              itself, and lets go of it either way. Holds no other resource and no logger.
            - Every public method raises RuntimeError through `check_cleaned()` afterwards.

        Threading:
            No lock: the owner serializes calls and cleans the digest only when no call is running (`Bind` cleans it
            under its own lock).

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._cleaned = True
        self._code_memo.clear()
        self._third_party_memo.clear()
        if self._owns_installed_packages:
            self._installed_packages.cleanup()
        del self._code_memo
        del self._site_roots
        del self._third_party_memo
        del self._installed_packages
        del self._owns_installed_packages

    def forget_code_memory(self) -> None:
        """
        Let go of what the digest remembers about code: the code digests and which modules are third party.

        Contract:
            - The next id reads the code again; it is the same id as before.
            - A cleaned digest has nothing to forget, and the call returns at once.

        Threading:
            No lock: the owner serializes it with `spell_id` (`Bind` calls it under its own lock).

        Returns:
            None.
        """
        if self._cleaned:
            return
        self._code_memo.clear()
        self._third_party_memo.clear()

    def spell_id(self, target: Any) -> str:
        """
        Return the spell_id of a registration target.

        Contract:
            - The SHA256 hex digest (64 characters) of `TAG`, the interpreter's cache tag and the target's encoding,
              newline-joined and UTF-8 encoded (lone surrogates passed through, so no text makes it raise).
            - Data is read to any depth (`CodeWalk`). Only when reading runs into Python's recursion limit, as in a
              call made right at that limit, the target is encoded by its type and address-free repr
              (`repr <qualified type> <repr>`), as before #409.
            - Called twice, it gives the same id unless the target, a class of its MRO or its data changed in between.

        Args:
            target: The class, function or object being registered (or inspected).

        Raises:
            RuntimeError: If this digest has been cleaned.

        Returns:
            str: The 64-character spell_id.
        """
        self.check_cleaned()
        try:
            encoding = self._target_encoding(target)
        except RecursionError:
            encoding = self._repr_encoding(target)
        return self._sha(self.TAG + "\n" + str(sys.implementation.cache_tag) + "\n" + encoding)

    def target_encoding(self, target: Any) -> str:
        """
        Return the text a target's spell_id hashes, for diagnostics and tests.

        Contract:
            The first rule that matches (the code-description patch, rule 2):
            - a class: `class <class digest>`, or `class <qualified> <dist>==<version>` when installed third-party;
            - a plain function, one with a code object: `function <module> <qualname> <function digest>`, or
              `function <qualified> <dist>==<version>` when installed third-party;
            - a bound method, partial, cached function, enum member, scalar, tuple, list, set, frozenset, dict or
              builtin: `value <encoding>`;
            - an object with Python-visible state whose class is application code:
              `object objclass:<class digest>{<data>}`;
            - an object of an installed third-party class other than Melder's: `object ext:<qualified>
              <dist>==<version> <address-free repr>`;
            - anything else: `repr <qualified type> <address-free repr>`.
            A digest or a text that would hold itself is written as `circle:<sha>` (see `CodeWalk`).

        Args:
            target: The class, function or object.

        Raises:
            RuntimeError: If this digest has been cleaned.
            RecursionError: When reading runs into Python's recursion limit (`spell_id` falls back instead).

        Returns:
            str: The encoding.
        """
        self.check_cleaned()
        return self._target_encoding(target)

    #region Targets

    def _target_encoding(self, target: Any) -> str:
        """
        Apply rule 2 of the contract to a target (see `target_encoding`), with a walk of its own.

        Contract:
            - Everything the walk read is let go of when it returns, also when it raises.

        Args:
            target: The class, function or object.

        Returns:
            str: The encoding.
        """
        walk = CodeWalk()
        try:
            return self._encoding_with(walk, target)
        finally:
            walk.cleanup()

    def _encoding_with(self, walk: CodeWalk, target: Any) -> str:
        """
        Encode a target, reading what it holds through a walk.

        Args:
            walk: The walk that reads each thing once.
            target: The class, function or object.

        Returns:
            str: The encoding.
        """
        if isinstance(target, type):
            if self._is_third_party_module(self._class_module(target)):
                return "class " + self._named(target)
            return "class " + walk.text_of([walk.ask(target, None, self._read_class)])
        if isinstance(target, types.FunctionType) and type(getattr(target, "__code__", None)) is types.CodeType:
            module = self._function_module(target)
            if self._is_third_party_module(module):
                return "function " + self._named(target)
            body = walk.text_of([walk.ask(target, None, self._read_function)])
            return "function " + module + " " + target.__qualname__ + " " + body
        if isinstance(target, self.VALUE_TARGET_TYPES):
            parts: List[Part] = []
            self._encode(target, walk, None, parts)
            return "value " + walk.text_of(parts)
        module = self._class_module(type(target))
        melder = self._is_melder_module(module)
        if self._is_application_module(module) and self._has_visible_state(target):
            return "object " + walk.text_of([walk.ask(target, None, self._read_target)])
        if not melder and self._is_third_party_module(module):
            return "object " + self._external(target)
        return self._repr_encoding(target)

    @classmethod
    def _repr_encoding(cls, target: Any) -> str:
        """
        Encode a target by its type and address-free repr (rule 2e, and the fallback at the recursion limit).

        Args:
            target: The target.

        Returns:
            str: `repr <qualified type> <repr without " at 0x..." addresses>`.
        """
        return "repr " + cls._qualified(type(target)) + " " + InspectorUtility.stable_repr(target)

    def _external(self, value: Any) -> str:
        """
        Encode an object of an installed third-party class: its type, the distribution version, its repr.

        Args:
            value: The object.

        Returns:
            str: `ext:<qualified> <dist>==<version> <address-free repr>`.
        """
        return "ext:" + self._named(type(value)) + " " + InspectorUtility.stable_repr(value)

    #region Classes

    def _read_class(self, cls: type, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read a class: its header, metaclass, direct bases and, per MRO entry, its code or its name.

        Contract:
            - Lines: `module`, `qualname`, `meta`, `bases`, then one per class of the MRO in order - `own <namespace
              digest>` for the class itself, `mro <qualified>` for a standard-library or builtin class,
              `mro <qualified> <dist>==<version>` for an installed third-party class, `mro <qualified> <namespace
              digest>` for any other. The class digest is the SHA256 of the lines.
            - A class that holds itself through what it holds is written by the walk as a circle.

        Args:
            cls: The class.
            owner: The class whose namespace holds it, or None; a class reads the same for any.
            walk: The walk.

        Returns:
            Reading: A digest of the lines.
        """
        parts: List[Part] = ["module " + self._class_text(cls, "__module__")
                             + "\nqualname " + self._class_text(cls, "__qualname__") + "\nmeta "]
        self._meta_text(type(cls), walk, parts)
        parts.append("\nbases " + ",".join(self._qualified(base)
                                           for base in type.__getattribute__(cls, "__bases__")))
        for klass in type.__getattribute__(cls, "__mro__"):
            module = self._class_module(klass)
            if klass is cls:
                parts.append("\nown ")
                parts.append(walk.ask(klass, klass, self._read_namespace))
            elif self._is_library_module(module):
                parts.append("\nmro " + self._qualified(klass))
            elif self._is_third_party_module(module):
                parts.append("\nmro " + self._named(klass))
            else:
                parts.append("\nmro " + self._qualified(klass) + " ")
                parts.append(walk.ask(klass, klass, self._read_namespace))
        return "digest", parts

    def _meta_text(self, meta: type, walk: CodeWalk, parts: List[Part]) -> None:
        """
        Add a class's metaclass: named when standard library or installed, digested otherwise.

        Args:
            meta: The metaclass (`type(cls)`).
            walk: The walk.
            parts: Where to add `<qualified>`, `<qualified> <dist>==<version>` or `<qualified> <class digest>`.

        Returns:
            None.
        """
        module = self._class_module(meta)
        if self._is_library_module(module):
            parts.append(self._qualified(meta))
        elif self._is_third_party_module(module):
            parts.append(self._named(meta))
        else:
            parts.append(self._qualified(meta) + " ")
            parts.append(walk.ask(meta, None, self._read_class))

    def _read_namespace(self, klass: type, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read one class's own namespace (`klass.__dict__`), every entry but interpreter bookkeeping.

        Contract:
            - One line per entry: an excluded key is skipped, `__annotate_func__` is skipped while None, an opaque
              key gives `<name>=opaque:<qualified type>`, any other gives `<name>=<encoding>` with the class as the
              owner (so a class nested in it is digested). The lines are sorted by their text (definition order never
              counts), joined and hashed.
            - The namespace is copied in one call before the walk; a concurrent class mutation never makes it raise.

        Args:
            klass: The class whose namespace is read.
            owner: The class itself.
            walk: The walk.

        Returns:
            Reading: A digest of the lines.
        """
        entries: List[Tuple[str, List[Part]]] = []
        by_line = False
        # One-call copy: a class may be mutated by another thread while it is digested.
        for name, value in list(type.__getattribute__(klass, "__dict__").items()):
            if name in self.EXCLUDED_CLASS_KEYS:
                continue
            if name == self.ANNOTATE_FUNC_KEY and value is None:
                continue
            line: List[Part] = []
            if isinstance(name, str):
                line.append(name)
            else:
                self._encode(name, walk, klass, line)
            line.append("=")
            if name in self.OPAQUE_CLASS_KEYS:
                line.append("opaque:" + self._qualified(type(value)))
            else:
                self._encode(value, walk, klass, line)
            # A name is there once, so "<name>=" orders the lines as the whole line would, unless the name holds "="
            # or isn't a string: then the whole lines order them, as before #409.
            order = name + "=" if isinstance(name, str) else ""
            by_line = by_line or not order or "=" in name
            entries.append((order, line))
        entries.sort(key=self._line_text if by_line else itemgetter(0))
        parts: List[Part] = []
        for position, (_, line) in enumerate(entries):
            if position:
                parts.append("\n")
            parts.extend(line)
        return "digest", parts

    @staticmethod
    def _line_text(entry: Tuple[str, List[Part]]) -> str:
        """
        Return what is known of a namespace entry's line, to order it by.

        Contract:
            A line holds its whole value when the value is short and finished; a long or circular value is skipped,
            which only matters for two names of which one is the other followed by "=".

        Args:
            entry: The order by name and the line's parts.

        Returns:
            str: The line's text parts, joined.
        """
        return "".join(part for part in entry[1] if isinstance(part, str))

    def _is_nested_in(self, cls: type, owner: type) -> bool:
        """
        Return whether a class is defined inside another (same module, qualname under the owner's).

        Args:
            cls: The class met as a value.
            owner: The class whose namespace (or method) holds it.

        Returns:
            bool: True when `cls` is nested in `owner`.
        """
        return (
            self._class_module(cls) == self._class_module(owner)
            and self._class_text(cls, "__qualname__").startswith(self._class_text(owner, "__qualname__") + ".")
        )

    #region Functions and code

    def _read_function(self, function: types.FunctionType, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read a plain Python function: its code, defaults, annotations' code, closure, type parameters and dict.

        Contract:
            - Lines: `fn <module>:<name>`, `code <code digest>`, `defaults`, `kwdefaults`; `annotate <function
              digest>` when `__annotate__` is a function; one `cell` line per closure cell in `co_freevars` order;
              `type_params` when not empty; `dict` (the function's `__dict__` without `__wrapped__`, which the
              wrapper's closure already holds) when not empty. The function digest is the SHA256 of the lines.
            - A decorated function is the wrapper itself: the decorator's code and, through the closure, the
              wrapped function's both count.
            - A function that holds itself, such as a nested recursive one, is written by the walk as a circle.

        Args:
            function: The function.
            owner: The class whose namespace holds it, or None.
            walk: The walk.

        Returns:
            Reading: A digest of the lines.
        """
        parts: List[Part] = ["fn " + self._function_module(function) + ":" + function.__name__
                             + "\ncode " + self._code_digest(function.__code__) + "\ndefaults "]
        self._encode(function.__defaults__, walk, owner, parts)
        parts.append("\nkwdefaults ")
        self._encode(function.__kwdefaults__, walk, owner, parts)
        annotate = function.__annotate__
        if isinstance(annotate, types.FunctionType):
            parts.append("\nannotate ")
            parts.append(walk.ask(annotate, owner, self._read_function))
        closure = function.__closure__
        if closure:
            freevars = function.__code__.co_freevars
            # singledispatch's own functions keep abc's cache token beside their dispatch cache (GitHub #566).
            dispatches = "dispatch_cache" in freevars and self._function_module(function) == "functools"
            self._closure_lines(freevars, closure, dispatches, walk, owner, parts)
        type_params = function.__type_params__
        if type_params:
            parts.append("\ntype_params ")
            self._encode(type_params, walk, owner, parts)
        extra = {key: value for key, value in list(dict.items(function.__dict__)) if key != "__wrapped__"}
        if extra:
            parts.append("\ndict ")
            self._encode(extra, walk, owner, parts)
        return "digest", parts

    def _closure_lines(
            self,
            freevars: Tuple[str, ...],
            closure: Tuple[types.CellType, ...],
            dispatches: bool,
            walk: CodeWalk,
            owner: Optional[type],
            parts: List[Part],
    ) -> None:
        """
        Add a function's closure cells, in `co_freevars` order.

        Contract:
            - `__classdict__` (an annotate function's view of the class body namespace, docstring included) is a
              marker: the class namespace is encoded by its own rules. An empty cell is `<empty>`; any other cell is
              its contents' encoding, so a factory's captured values count.
            - In the closure of one of `singledispatch`'s own functions, `cache_token` is read as None, which it
              holds until an abstract class is registered. After that it holds abc's cache token, which counts every
              `ABC.register` of the process, so the id would differ from one process to the next (GitHub #566).

        Args:
            freevars: The function's free variable names.
            closure: Its cells.
            dispatches: True for the closure of one of `singledispatch`'s functions that keeps its dispatch cache.
            walk: The walk.
            owner: The class whose namespace holds the function, or None.
            parts: Where to add one `cell <name>=<text>` line per cell.

        Returns:
            None.
        """
        for name, cell in zip(freevars, closure):
            if name == "__classdict__":
                parts.append("\ncell __classdict__=<class namespace>")
                continue
            try:
                contents = cell.cell_contents
            except ValueError:
                parts.append("\ncell " + name + "=<empty>")
                continue
            if dispatches and name == "cache_token":
                contents = None
            parts.append("\ncell " + name + "=")
            self._encode(contents, walk, owner, parts)

    def _code_digest(self, code: types.CodeType) -> str:
        """
        Digest a code object: its instruction stream and name tables - no line numbers, docstring or file path.

        Contract:
            - Walks `co_code` (the deoptimized stream, so specialization, sys.monitoring and tracing never show) two
              bytes at a time, folding EXTENDED_ARG into the next argument. The argument of every opcode in
              `dis.hasconst` is replaced by the order in which the stream first loads that constant, and that
              constant's text is recorded at its first use; so a constant no instruction loads (3.14 keeps the
              docstring in `co_consts[0]`, flagged CO_HAS_DOCSTRING) never counts, nor does the table's layout.
            - Lines: `co_name`; the three argument counts; `co_flags` without CO_HAS_DOCSTRING; the opcodes (hex);
              the arguments as little-endian unsigned 32-bit integers (hex); `co_exceptiontable` (hex); `co_names`,
              `co_varnames` (so a renamed local counts), `co_cellvars` and `co_freevars`; the used constants' texts.
            - Memoized per code object (code objects are immutable; the memo is weakly keyed).

        Args:
            code: The code object.

        Returns:
            str: The code digest (64 hex characters).
        """
        cached = self._code_memo.get(code)
        if cached is not None:
            return cached
        constants = code.co_consts
        raw = code.co_code
        const_opcodes = self.CONST_OPCODES
        extended_arg = self.EXTENDED_ARG
        opcodes = bytearray()
        arguments: List[int] = []
        first_use: Dict[int, int] = {}
        used: List[str] = []
        extended = 0
        for index in range(0, len(raw), 2):
            opcode = raw[index]
            argument = extended | raw[index + 1]
            if opcode == extended_arg:
                extended = argument << 8
                continue
            extended = 0
            if opcode in const_opcodes:
                ordinal = first_use.get(argument)
                if ordinal is None:
                    ordinal = len(used)
                    first_use[argument] = ordinal
                    used.append(self._constant_text(constants[argument]))
                argument = ordinal
            opcodes.append(opcode)
            arguments.append(argument)
        lines: List[str] = [
            code.co_name,
            str(code.co_argcount) + "," + str(code.co_posonlyargcount) + "," + str(code.co_kwonlyargcount),
            str(code.co_flags & ~self.DOCSTRING_FLAG),
            bytes(opcodes).hex(),
            struct.pack("<" + str(len(arguments)) + "I", *arguments).hex(),
            code.co_exceptiontable.hex(),
            ",".join(code.co_names),
            ",".join(code.co_varnames),
            ",".join(code.co_cellvars),
            ",".join(code.co_freevars),
            "|".join(used),
        ]
        digest = self._sha("\n".join(lines))
        self._code_memo[code] = digest
        return digest

    def _constant_text(self, value: Any) -> str:
        """
        Return the text of one constant a code object loads.

        Contract:
            - A code object is `code:<code digest>`; a frozenset its items' texts, sorted; a tuple its items' texts,
              in order; a number, string or bytes literal, None, Ellipsis or a bool its exact repr (an integer too
              long for decimal text in hex); anything else its repr with " at 0x..." addresses removed.

        Args:
            value: An entry of `co_consts`.

        Returns:
            str: The constant's text.
        """
        if isinstance(value, types.CodeType):
            return "code:" + self._code_digest(value)
        if isinstance(value, frozenset):
            return "frozenset(" + ",".join(sorted(self._constant_text(item) for item in value)) + ")"
        if isinstance(value, tuple):
            return "(" + ",".join(self._constant_text(item) for item in value) + ")"
        if isinstance(value, int) and not isinstance(value, bool):
            return self._int_text(value)
        if value is None or value is Ellipsis or isinstance(value, (bool, float, complex, str, bytes)):
            return repr(value)
        return InspectorUtility.stable_repr(value)

    #region Values

    def _encode(self, value: Any, walk: CodeWalk, owner: Optional[type], parts: List[Part]) -> None:
        """
        Add one value reached from a class namespace, a function or an object's data (the contract's table).

        Contract:
            An enum member and a value that holds other values (`NESTING_TYPES`) are read through the walk. The first
            row that matches: None, Ellipsis and NotImplemented by repr; an enum member; a scalar (a long
            str or bytes read once, through the walk); a container (read once; a short tuple of plain scalars is
            written where it stands, which reads the same); a class (`nested:<digest>` when nested in the owner,
            else `class:<qualified>`); a plain function (`fn:<digest>`, or `fn:<qualified> <dist>==<version>` when
            installed third-party); a wrapper that keeps functions (`WRAPPER_TYPES`); a descriptor, method, partial,
            cached function, module, code object or builtin; then typing
            objects, value types, weak references, standard-library and Melder objects (`ref:`), installed
            third-party objects (`ext:`), application objects with Python-visible state (`obj:`), and
            `opaque:<type>` for anything else.

            The scalar, container and class rows go by the value's real type. `isinstance` asks `__class__`, which a
            weak proxy answers with its target's, and the builtin methods those rows read through refuse a proxy; so a
            proxy of a number, a text, a container or a class is a weak reference, its type and not its target
            (GitHub #560). The function row takes only a value with a code object: the mock that a `create_autospec`
            function keeps claims to be a function, and its `__code__` is a mock too (GitHub #563).

        Args:
            value: The value.
            walk: The walk.
            owner: The class whose namespace the value belongs to, or None.
            parts: Where to add the value's encoding.

        Returns:
            None.
        """
        value_type = type(value)
        if value is None or value is Ellipsis or value is NotImplemented:
            parts.append(repr(value))
        # The commonest value in a class; FunctionType has no subclass, but a mock can claim to be one.
        elif value.__class__ is types.FunctionType and type(getattr(value, "__code__", None)) is types.CodeType:
            if self._is_third_party_module(self._function_module(value)):
                parts.append("fn:" + self._named(value))
            else:
                parts.append("fn:")
                parts.append(walk.ask(value, owner, self._read_function))
        elif isinstance(value, enum.Enum):
            parts.append(walk.ask(value, owner, self._read_nesting))
        elif issubclass(value_type, self.SCALAR_TYPES):  # the real type: a proxy isn't its target
            if isinstance(value, (str, bytes, bytearray)) and len(value) > self.LONG_SCALAR:
                parts.append(walk.ask(value, None, self._read_scalar))
            else:
                parts.append(self._scalar_text(value))
        elif issubclass(value_type, self.CONTAINER_TYPES):
            if value_type is tuple and len(value) < self.PLAIN_TUPLE and self._is_plain(value):
                items = ",".join(repr(item) if item is None else self._scalar_text(item) for item in value)
                parts.append("builtins.tuple[" + items + "]")
            else:
                parts.append(walk.ask(value, owner, self._read_container))
        elif issubclass(value_type, type):
            if owner is not None and self._is_nested_in(value, owner):
                parts.append("nested:")
                parts.append(walk.ask(value, None, self._read_class))
            else:
                parts.append("class:" + self._qualified(value))
        elif self._is_kept_wrapper(value) or isinstance(value, self.NESTING_TYPES):
            parts.append(walk.ask(value, owner, self._read_nesting))
        elif not self._descriptor_text(value, walk, owner, parts):
            self._object_text(value, walk, owner, parts)

    def _read_nesting(self, value: Any, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read an enum member, a descriptor, method, partial, cached function or other wrapper, or a type parameter or
        alias.

        Args:
            value: The value.
            owner: The class whose namespace holds it, or None.
            walk: The walk.

        Returns:
            Reading: Its text.
        """
        parts: List[Part] = []
        if isinstance(value, enum.Enum):
            self._enum_text(value, walk, owner, parts)
        elif self._is_kept_wrapper(value):  # before typing: `DynamicClassAttribute` lives in `types`
            self._wrapper_text(value, walk, owner, parts)
        elif not self._typing_text(value, walk, owner, parts):
            self._descriptor_text(value, walk, owner, parts)
        return "text", parts

    def _is_plain(self, items: Tuple[Any, ...]) -> bool:
        """
        Return whether a tuple holds only short plain scalars and None, whose text needs no walk.

        Args:
            items: The tuple.

        Returns:
            bool: True when each item is exactly an int, str, float, bool, bytes or None, and no str or bytes is long.
        """
        return all(type(item) in self.PLAIN_TYPES
                   and (type(item) not in (str, bytes) or len(item) <= self.LONG_SCALAR) for item in items)

    def _enum_text(self, member: enum.Enum, walk: CodeWalk, owner: Optional[type], parts: List[Part]) -> None:
        """
        Add an enum member by its class, name and value (read from the member's own dictionary).

        Args:
            member: The enum member.
            walk: The walk.
            owner: The class whose namespace holds it, or None.
            parts: Where to add `enum:<qualified class>.<name>=<value encoding>`, or `enum:<qualified class>.<unset>`.

        Returns:
            None.
        """
        head = "enum:" + self._qualified(type(member)) + "."
        try:
            name = object.__getattribute__(member, "_name_")
            member_value = object.__getattribute__(member, "_value_")
        except AttributeError:
            parts.append(head + "<unset>")
            return
        parts.append(head)
        if isinstance(name, str):
            parts.append(name)
        else:
            self._encode(name, walk, owner, parts)
        parts.append("=")
        self._encode(member_value, walk, owner, parts)

    @classmethod
    def _scalar_text(cls, value: Any) -> str:
        """
        Encode a scalar (bool, int, float, complex, str, bytes, bytearray or a subclass) through its builtin base.

        Contract:
            - `<qualified type>:<repr through the builtin base type>`, so a subclass's own `__repr__` never runs; an
              integer too long for decimal text (the interpreter's conversion limit) is written in hex.

        Args:
            value: The scalar.

        Returns:
            str: The encoding.
        """
        for kind in cls.SCALAR_TYPES:
            if isinstance(value, kind):
                if kind is int:
                    return cls._qualified(type(value)) + ":" + cls._int_text(value)
                return cls._qualified(type(value)) + ":" + kind.__repr__(value)
        return "opaque:" + cls._qualified(type(value))

    @staticmethod
    def _int_text(value: int) -> str:
        """
        Return an integer's decimal text, or its hex text when it exceeds the decimal conversion limit.

        Args:
            value: An int (or int subclass) value.

        Returns:
            str: `int.__repr__(value)`, or `hex:<digits>` for an integer too long for decimal text.
        """
        try:
            return int.__repr__(value)
        except ValueError:
            return "hex:" + int.__format__(value, "x")

    def _read_scalar(self, value: Any, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read a long str or bytes, so that its text is made once however many things hold it.

        Args:
            value: The scalar.
            owner: Not used.
            walk: Not used.

        Returns:
            Reading: Its scalar text.
        """
        return "text", [self._scalar_text(value)]

    def _read_container(self, value: Any, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read a tuple, list, set, frozenset, dict or mappingproxy by its items.

        Contract:
            - `<qualified type>[<items>]` for a tuple or list, `<qualified type>{<items, sorted by their text>}` for a
              set or frozenset, `<qualified type>{<key>:<value>, in insertion order}` for a dict or mappingproxy.
            - Items are read through the builtin base type in one call (a subclass's `__iter__` never runs, and a
              concurrent writer never makes the walk raise). A set is copied with `set.copy` first, one atomic step,
              because listing a live set raises when a thread changes it (GitHub #562); a subclass's `copy` never
              runs either. A container that holds itself is written by the walk as a circle.

        Args:
            value: The container.
            owner: The class whose namespace holds it, or None.
            walk: The walk.

        Returns:
            Reading: A "set" of members for a set or frozenset, else a text.
        """
        head = self._qualified(type(value))
        if isinstance(value, (set, frozenset)):
            members: List[Part] = [head + "{"]
            items = list(set.copy(value)) if isinstance(value, set) else list(frozenset.__iter__(value))
            for item in items:
                member: List[Part] = []
                self._encode(item, walk, owner, member)
                members.append(member[0] if len(member) == 1 else walk.wrap(member))
            return "set", members
        if isinstance(value, (tuple, list)):
            listed = list(tuple.__iter__(value) if isinstance(value, tuple) else list.__iter__(value))
            parts: List[Part] = [head + "["]
            for position, item in enumerate(listed):
                if position:
                    parts.append(",")
                self._encode(item, walk, owner, parts)
            parts.append("]")
            return "text", parts
        entries = list(dict.items(value)) if isinstance(value, dict) else list(value.items())
        parts = [head + "{"]
        for position, (key, item) in enumerate(entries):
            if position:
                parts.append(",")
            self._encode(key, walk, owner, parts)
            parts.append(":")
            self._encode(item, walk, owner, parts)
        parts.append("}")
        return "text", parts

    def _descriptor_text(self, value: Any, walk: CodeWalk, owner: Optional[type], parts: List[Part]) -> bool:
        """
        Add a static or class method, property, cached property, bound method, partial, cached function, module,
        code or builtin.

        Args:
            value: The value.
            walk: The walk.
            owner: The class whose namespace holds it, or None.
            parts: Where to add the encoding.

        Returns:
            bool: False when the value is none of these, and nothing was added.
        """
        between = ","
        inner: Tuple[Any, ...]
        if isinstance(value, staticmethod):
            head, inner = "staticmethod(", (value.__func__,)
        elif isinstance(value, classmethod):
            head, inner = "classmethod(", (value.__func__,)
        elif isinstance(value, property):
            head, inner = "property(", (value.fget, value.fset, value.fdel)
        elif isinstance(value, functools.cached_property):
            head, inner = "cached_property(", (object.__getattribute__(value, "func"),)
        elif isinstance(value, types.MethodType):
            head, inner, between = "method(", (value.__func__, value.__self__), " of "
        elif isinstance(value, functools.partial):
            head, inner = "partial(", (value.func, value.args, value.keywords)
        elif isinstance(value, functools._lru_cache_wrapper):
            self._cached_text(value, walk, owner, parts)
            return True
        elif isinstance(value, types.ModuleType):
            name = value.__dict__.get("__name__")
            parts.append("module:" + (name if isinstance(name, str) else "?"))
            return True
        elif isinstance(value, types.CodeType):
            parts.append("code:" + self._code_digest(value))
            return True
        elif isinstance(value, self.BUILTIN_CALLABLE_TYPES):
            parts.append("builtin:" + self._builtin_text(value))
            return True
        else:
            return False
        parts.append(head)
        for position, piece in enumerate(inner):
            if position:
                parts.append(between)
            self._encode(piece, walk, owner, parts)
        parts.append(")")
        return True

    def _cached_text(self, value: Any, walk: CodeWalk, owner: Optional[type], parts: List[Part]) -> None:
        """
        Add a function cached with `functools.cache` or `lru_cache`: what it wraps and the cache's settings.

        Contract:
            - `cached(<wrapped>,<maxsize>,<typed>)` (GitHub #561). The wrapped function is encoded as any function; a
              cached class of the program is read by its code, as the class itself would be.
            - The settings are read from the closure of the wrapper's `cache_parameters`, so nothing is called and
              what has been cached never counts. A wrapper without its function or its settings encodes what is left.

        Args:
            value: The cache wrapper.
            walk: The walk.
            owner: The class whose namespace holds it, or None.
            parts: Where to add the encoding.

        Returns:
            None.
        """
        wrapped = self._static_attribute(value, "__wrapped__")
        parts.append("cached(")
        if isinstance(wrapped, type) and self._is_application_module(self._class_module(wrapped)):
            parts.append(walk.ask(wrapped, None, self._read_class))
        else:
            self._encode(wrapped, walk, owner, parts)
        settings = self._static_attribute(value, "cache_parameters")
        if isinstance(settings, types.FunctionType):
            for cell in settings.__closure__ or ():
                parts.append(",")
                self._encode(cell.cell_contents, walk, owner, parts)
        parts.append(")")

    def _is_kept_wrapper(self, value: Any) -> bool:
        """
        Return whether a value is a wrapper that is read by what it keeps.

        Contract:
            - One of `WRAPPER_TYPES`, exactly. The `enum.property` that `enum` makes itself for a member whose name is
              taken, such as `name` or `value`, is not one: the member counts with the class's members, as before.

        Args:
            value: The value.

        Returns:
            bool: True when `_wrapper_text` reads it.
        """
        if type(value) not in self.WRAPPER_TYPES:
            return False
        return type(value) is not enum.property or "member" not in value.__dict__

    def _wrapper_text(self, value: Any, walk: CodeWalk, owner: Optional[type], parts: List[Part]) -> None:
        """
        Add a `partialmethod`, `singledispatchmethod`, `DynamicClassAttribute` or `enum.property` by what it keeps.

        Contract:
            - `partialmethod(<func>,<args>,<keywords>)`; `singledispatchmethod(<func>,<registrations>)`;
              `dynamicclassattribute(<getter>,<setter>,<deleter>)` for the last two (GitHub #561).
            - Read from the object's own attributes; nothing of the program is called. A missing one reads as None.

        Args:
            value: The wrapper, one that `_is_kept_wrapper` accepts.
            walk: The walk.
            owner: The class whose namespace holds it, or None.
            parts: Where to add the encoding.

        Returns:
            None.
        """
        head = "dynamicclassattribute("
        if type(value) is functools.partialmethod:
            head = "partialmethod("
            inner = [self._static_attribute(value, name) for name in ("func", "args", "keywords")]
        elif type(value) is functools.singledispatchmethod:
            head = "singledispatchmethod("
            inner = [self._static_attribute(value, "func"), self._registrations(value)]
        else:
            inner = [self._static_attribute(value, name) for name in ("fget", "fset", "fdel")]
        parts.append(head)
        for position, piece in enumerate(inner):
            if position:
                parts.append(",")
            self._encode(piece, walk, owner, parts)
        parts.append(")")

    def _registrations(self, method: object) -> Tuple[Tuple[type, object], ...]:
        """
        Return what a `singledispatchmethod` has registered, as pairs of class and function sorted by class name.

        Contract:
            - Read from the dispatcher's `registry`, never from its caches, so registrations on abstract classes
              elsewhere don't move the id. Sorted, so the order of imports doesn't count.

        Args:
            method: The `singledispatchmethod`; only its dispatcher is read. Hinted `object` because the class takes
                no type argument at run time, and mypy asks for one.

        Returns:
            Tuple[Tuple[type, object], ...]: The pairs; empty when there is no registry to read.
        """
        registry = self._static_attribute(self._static_attribute(method, "dispatcher"), "registry")
        if not isinstance(registry, types.MappingProxyType):
            return ()
        return tuple(sorted(registry.items(), key=lambda pair: self._qualified(pair[0])))

    @classmethod
    def _builtin_text(cls, value: Any) -> str:
        """
        Name a builtin function, method or slot/member descriptor by its owner and name.

        Contract:
            - A descriptor with `__objclass__` is `<owner qualified>.<__name__>`; a builtin function is
              `<__module__>.<__qualname__>` (`__qualname__` alone when it has no module, as for a bound builtin
              method). Read with `object.__getattribute__`; no address enters it.

        Args:
            value: The builtin callable.

        Returns:
            str: The name text.
        """
        owner_class = cls._static_attribute(value, "__objclass__")
        if isinstance(owner_class, type):
            return cls._qualified(owner_class) + "." + cls._text_attribute(value, "__name__")
        module = cls._static_attribute(value, "__module__")
        qualname = cls._text_attribute(value, "__qualname__")
        return (module + "." + qualname) if isinstance(module, str) else qualname

    def _object_text(self, value: Any, walk: CodeWalk, owner: Optional[type], parts: List[Part]) -> None:
        """
        Add a value that is no scalar, container, class, function or descriptor (the table's last rows).

        Args:
            value: The value.
            walk: The walk.
            owner: The class whose namespace holds it, or None.
            parts: Where to add a typing encoding, `<qualified>:<repr>` for a value type, `weakref:<type>`,
                `ref:<type>`, `ext:<qualified> <dist>==<version> <repr>`, `obj:<type>{<data>}` or `opaque:<type>`.

        Returns:
            None.
        """
        if self._typing_text(value, walk, owner, parts):
            return
        value_type = type(value)
        if isinstance(value, self.REPR_VALUE_TYPES):
            parts.append(self._qualified(value_type) + ":" + InspectorUtility.stable_repr(value))
            return
        if isinstance(value, self.WEAKREF_TYPES):
            parts.append("weakref:" + self._qualified(value_type))
            return
        module = self._class_module(value_type)
        if self._is_library_module(module) or self._is_melder_module(module):
            parts.append("ref:" + self._qualified(value_type))
        elif self._is_third_party_module(module):
            parts.append(walk.ask(value, owner, self._read_external))
        elif self._has_visible_state(value):
            parts.append(walk.ask(value, owner, self._read_object))
        else:
            parts.append("opaque:" + self._qualified(value_type))

    def _read_external(self, value: Any, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read an installed third-party object, so that its `repr` runs once however many things hold it.

        Args:
            value: The object.
            owner: Not used.
            walk: Not used.

        Returns:
            Reading: Its external encoding.
        """
        return "text", [self._external(value)]

    def _typing_text(self, value: Any, walk: CodeWalk, owner: Optional[type], parts: List[Part]) -> bool:
        """
        Add a typing object: a ForwardRef by its text, a type parameter or alias by its parts, any other by repr.

        Contract:
            - TypeVar, ParamSpec, TypeVarTuple: `typevar:<kind>|<name>|<variance flags>|<bound>|<constraints>|
              <default>`, each lazily evaluated part by its evaluate function's code (never called) or, for one given
              eagerly, by its stored value; `-` when absent.
            - TypeAliasType: `alias:<name>|<value>`, the same way. Any other object of `typing`, `types` or
              `annotationlib`: `typing:<repr, addresses removed>`.

        Args:
            value: The value.
            walk: The walk.
            owner: The class whose namespace holds it, or None.
            parts: Where to add the encoding.

        Returns:
            bool: False when the value is not a typing object, and nothing was added.
        """
        if isinstance(value, annotationlib.ForwardRef):
            parts.append("fwd:" + self._text_attribute(value, "__forward_arg__"))
        elif isinstance(value, self.TYPEVAR_TYPES):
            head = [self._class_text(type(value), "__name__"), self._text_attribute(value, "__name__")]
            for flag in ("__covariant__", "__contravariant__", "__infer_variance__"):
                flag_value = self._static_attribute(value, flag)
                head.append(repr(flag_value) if flag_value is None or isinstance(flag_value, bool) else "?")
            parts.append("typevar:" + "|".join(head))
            for hook, stored in (("evaluate_bound", "__bound__"), ("evaluate_constraints", "__constraints__"),
                                 ("evaluate_default", "__default__")):
                parts.append("|")
                self._lazy_text(value, hook, stored, walk, owner, parts)
        elif isinstance(value, typing.TypeAliasType):
            parts.append("alias:" + self._text_attribute(value, "__name__") + "|")
            self._lazy_text(value, "evaluate_value", "__value__", walk, owner, parts)
        elif self._class_module(type(value)) in self.TYPING_MODULES:
            parts.append("typing:" + InspectorUtility.stable_repr(value))
        else:
            return False
        return True

    def _lazy_text(
            self, value: Any, hook: str, stored: str, walk: CodeWalk, owner: Optional[type], parts: List[Part]
    ) -> None:
        """
        Add one lazily evaluable part of a type parameter or alias without evaluating it.

        Contract:
            - No evaluator: `-`. A function evaluator (PEP 695/696 syntax): its function encoding, never called. Any
              other evaluator (a constant one, for a part given eagerly): `const:` and the stored value's encoding.

        Args:
            value: The TypeVar, ParamSpec, TypeVarTuple or TypeAliasType.
            hook: The evaluator attribute (`evaluate_bound`, ...).
            stored: The attribute holding the eagerly given value (`__bound__`, ...).
            walk: The walk.
            owner: The class whose namespace holds it, or None.
            parts: Where to add the part's text.

        Returns:
            None.
        """
        evaluator = self._static_attribute(value, hook)
        if evaluator is None:
            parts.append("-")
        elif isinstance(evaluator, types.FunctionType):
            self._encode(evaluator, walk, owner, parts)
        else:
            parts.append("const:")
            self._encode(self._static_attribute(value, stored), walk, owner, parts)

    #region Objects

    def _read_target(self, obj: Any, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read the registration target when it is an application object: `objclass:<class digest>{<data>}`.

        Args:
            obj: The target.
            owner: Not used.
            walk: The walk.

        Returns:
            Reading: A text of its class digest and its data.
        """
        head: List[Part] = ["objclass:", walk.ask(type(obj), None, self._read_class)]
        return "text", self._object_parts(head, obj, walk, None)

    def _read_object(self, obj: Any, owner: Optional[type], walk: CodeWalk) -> Reading:
        """
        Read an application object met in data: `obj:<qualified type>{<data>}`.

        Args:
            obj: The object.
            owner: The class whose namespace holds it, or None.
            walk: The walk.

        Returns:
            Reading: A text of its type and its data.
        """
        return "text", self._object_parts(["obj:" + self._qualified(type(obj))], obj, walk, owner)

    def _object_parts(
            self, head: List[Part], obj: Any, walk: CodeWalk, owner: Optional[type]
    ) -> List[Part]:
        """
        Write an object's data behind its head: its slots, then its instance dictionary, `;`-joined in braces.

        Args:
            head: What names the object.
            obj: The object.
            walk: The walk.
            owner: The class whose namespace holds it, or None.

        Returns:
            List[Part]: The parts.
        """
        obj_type = type(obj)
        fields = self._slot_fields(obj, obj_type, walk, owner)
        fields.extend(self._dict_fields(obj, obj_type, walk, owner))
        parts: List[Part] = [*head, "{"]
        for position, field in enumerate(fields):
            if position:
                parts.append(";")
            parts.extend(field)
        parts.append("}")
        return parts

    def _slot_fields(self, obj: Any, obj_type: type, walk: CodeWalk, owner: Optional[type]) -> List[List[Part]]:
        """
        Encode an object's `__slots__` values, class by class along its MRO.

        Contract:
            - Each name a class's `__slots__` declares (a string or a list, tuple, dict or set of strings;
              `__dict__` and `__weakref__` skipped; a private name mangled with that class's name), read with
              `object.__getattribute__`: `slot <name>=<encoding>`, or `slot <name>=<unset>`.

        Args:
            obj: The object.
            obj_type: Its type.
            walk: The walk.
            owner: The class whose namespace holds it, or None.

        Returns:
            List[List[Part]]: One field per slot.
        """
        fields: List[List[Part]] = []
        for klass in type.__getattribute__(obj_type, "__mro__"):
            declared = type.__getattribute__(klass, "__dict__").get("__slots__", ())
            if isinstance(declared, str):
                names: List[Any] = [declared]
            elif isinstance(declared, (list, tuple, dict, set, frozenset)):
                names = list(declared)
            else:
                names = []
            for name in names:
                if not isinstance(name, str) or name in ("__dict__", "__weakref__"):
                    continue
                try:
                    slot_value = object.__getattribute__(obj, self._mangled(klass, name))
                except AttributeError:
                    fields.append(["slot " + name + "=<unset>"])
                    continue
                field: List[Part] = ["slot " + name + "="]
                self._encode(slot_value, walk, owner, field)
                fields.append(field)
        return fields

    def _dict_fields(self, obj: Any, obj_type: type, walk: CodeWalk, owner: Optional[type]) -> List[List[Part]]:
        """
        Encode an object's instance dictionary, in insertion order.

        Contract:
            - `attr <key>=<encoding>` per entry, read with `object.__getattribute__` and copied in one call; a key whose
              class attribute (`inspect.getattr_static`) is a `functools.cached_property` is skipped (its value is a
              cache, filled by reading it).

        Args:
            obj: The object.
            obj_type: Its type.
            walk: The walk.
            owner: The class whose namespace holds it, or None.

        Returns:
            List[List[Part]]: One field per entry (none when the object has no instance dictionary).
        """
        try:
            data = object.__getattribute__(obj, "__dict__")
        except AttributeError:
            return []
        if not isinstance(data, dict):
            return []
        fields: List[List[Part]] = []
        for key, item in list(dict.items(data)):
            field: List[Part] = ["attr "]
            if isinstance(key, str):
                if isinstance(inspect.getattr_static(obj_type, key, None), functools.cached_property):
                    continue
                field.append(key)
            else:
                self._encode(key, walk, owner, field)
            field.append("=")
            self._encode(item, walk, owner, field)
            fields.append(field)
        return fields

    @classmethod
    def _has_visible_state(cls, obj: Any) -> bool:
        """
        Return whether an object has Python-visible state: an instance dictionary or a `__slots__` entry in its MRO.

        Args:
            obj: The object.

        Returns:
            bool: True when its data can be read without running its code.
        """
        try:
            object.__getattribute__(obj, "__dict__")
            return True
        except AttributeError:
            pass
        for klass in type.__getattribute__(type(obj), "__mro__"):
            if klass is not object and "__slots__" in type.__getattribute__(klass, "__dict__"):
                return True
        return False

    @classmethod
    def _mangled(cls, klass: type, name: str) -> str:
        """
        Apply Python's private-name mangling to a slot name declared by a class.

        Args:
            klass: The declaring class.
            name: The declared slot name.

        Returns:
            str: `_<Class><name>` for a `__private` name of a class whose name is not all underscores, else the name.
        """
        if not name.startswith("__") or name.endswith("__"):
            return name
        stripped = cls._class_text(klass, "__name__").lstrip("_")
        return ("_" + stripped + name) if stripped else name

    #region Names and installed packages

    @staticmethod
    def _static_attribute(obj: Any, name: str) -> Any:
        """
        Read an attribute through `object.__getattribute__`, without running a `__getattr__`.

        Args:
            obj: The object.
            name: The attribute name.

        Returns:
            Any: The attribute's value, or None when it is absent.
        """
        try:
            return object.__getattribute__(obj, name)
        except AttributeError:
            return None

    @classmethod
    def _text_attribute(cls, obj: Any, name: str) -> str:
        """
        Read a string attribute through `object.__getattribute__`.

        Args:
            obj: The object.
            name: The attribute name.

        Returns:
            str: The value, or "?" when it is absent or not a string.
        """
        value = cls._static_attribute(obj, name)
        return value if isinstance(value, str) else "?"

    @staticmethod
    def _class_text(cls: type, name: str) -> str:
        """
        Read a string attribute of a class through `type.__getattribute__` (a metaclass's `__getattr__` never runs).

        Args:
            cls: The class.
            name: `__module__`, `__qualname__` or `__name__`.

        Returns:
            str: The value, or "?" when it is absent or not a string.
        """
        try:
            value = type.__getattribute__(cls, name)
        except AttributeError:
            return "?"
        return value if isinstance(value, str) else "?"

    @classmethod
    def _qualified(cls, klass: type) -> str:
        """
        Return a class's `<module>.<qualname>`.

        Args:
            klass: The class.

        Returns:
            str: The qualified name ("?" for a part that is absent).
        """
        return cls._class_text(klass, "__module__") + "." + cls._class_text(klass, "__qualname__")

    @staticmethod
    def _class_module(klass: type) -> Optional[str]:
        """
        Return a class's module name.

        Args:
            klass: The class.

        Returns:
            Optional[str]: The module name, or None when the class has none (treated as standard library).
        """
        try:
            module = type.__getattribute__(klass, "__module__")
        except AttributeError:
            return None
        return module if isinstance(module, str) else None

    @staticmethod
    def _function_module(function: types.FunctionType) -> str:
        """
        Return a function's module text: its `__module__`, "None" for a function exec'd without one.

        Args:
            function: The function.

        Returns:
            str: The module text ("?" for a non-string module).
        """
        module = function.__module__
        if module is None:
            return "None"
        return module if isinstance(module, str) else "?"

    def _is_library_module(self, module: Optional[str]) -> bool:
        """
        Return whether a module is standard library: its top-level name is a standard module or `builtins`, or none.

        Args:
            module: The module name, or None.

        Returns:
            bool: True for the standard library.
        """
        return module is None or module.partition(".")[0] in self.STDLIB_MODULES

    @staticmethod
    def _is_melder_module(module: Optional[str]) -> bool:
        """
        Return whether a module is Melder's (`melder` or `melder.*`).

        Args:
            module: The module name, or None.

        Returns:
            bool: True for Melder's modules.
        """
        return module is not None and (module == "melder" or module.startswith("melder."))

    def _is_application_module(self, module: Optional[str]) -> bool:
        """
        Return whether a module is application code: not standard library, not Melder, not installed third-party.

        Args:
            module: The module name, or None.

        Returns:
            bool: True for application code.
        """
        return (
            not self._is_library_module(module)
            and not self._is_melder_module(module)
            and not self._is_third_party_module(module)
        )

    def _is_third_party_module(self, module: Optional[str]) -> bool:
        """
        Return whether a module is installed third-party: not standard library, its file under a site-packages root.

        Contract:
            - A module that is not loaded, not a module object or has no file cannot be located and is application
              code. Memoized per module name.

        Args:
            module: The module name, or None.

        Returns:
            bool: True for an installed third-party module (Melder included, when it is installed).
        """
        if self._is_library_module(module):
            return False
        known = self._third_party_memo.get(module)
        if known is not None:
            return known
        loaded = sys.modules.get(module)
        located = loaded.__dict__.get("__file__") if isinstance(loaded, types.ModuleType) else None
        result = isinstance(located, str) and self._under_site_root(located)
        self._third_party_memo[module] = result
        return result

    def _under_site_root(self, file: str) -> bool:
        """
        Return whether a module file lies under one of the interpreter's site-packages directories.

        Args:
            file: The module's `__file__`.

        Returns:
            bool: True when the resolved path starts with a site-packages root.
        """
        roots = self._site_roots
        if roots is None:
            roots = self._discover_site_roots()
            self._site_roots = roots
        try:
            resolved = str(pathlib.Path(file).resolve())
        except (OSError, RuntimeError, ValueError):
            resolved = file
        return any(resolved.startswith(root) for root in roots)

    @staticmethod
    def _discover_site_roots() -> Tuple[str, ...]:
        """
        Collect the interpreter's site-packages directories, resolved, each ending with a path separator.

        Contract:
            - `sysconfig` purelib and platlib, `site.getsitepackages()` and `site.getusersitepackages()`; a `site`
              function the interpreter lacks contributes nothing.

        Returns:
            Tuple[str, ...]: The roots, sorted.
        """
        candidates: List[str] = []
        paths = sysconfig.get_paths()
        for key in ("purelib", "platlib"):
            path = paths.get(key)
            if path:
                candidates.append(path)
        try:
            candidates.extend(site.getsitepackages())
        except AttributeError:
            pass
        try:
            user_site = site.getusersitepackages()
        except AttributeError:
            user_site = ""
        if user_site:
            candidates.append(user_site)
        roots = set()
        for path in candidates:
            try:
                resolved = str(pathlib.Path(path).resolve())
            except (OSError, RuntimeError, ValueError):
                resolved = path
            roots.add(resolved.rstrip(os.sep) + os.sep)
        return tuple(sorted(roots))

    def _named(self, value: Any) -> str:
        """
        Name an installed class or function by its qualified name and distribution version.

        Args:
            value: A class or a plain function.

        Returns:
            str: `<qualified> <dist>==<version>` (`?==?` when no distribution is found).
        """
        if isinstance(value, type):
            module = self._class_module(value)
            qualified = self._qualified(value)
        else:
            module = self._function_module(value)
            qualified = module + "." + value.__qualname__
        return qualified + " " + self._installed_packages.package_of(module if module is not None else "?")

    @staticmethod
    def _sha(text: str) -> str:
        """
        Return the SHA256 hex digest of a text (UTF-8, lone surrogates passed through).

        Args:
            text: The text.

        Returns:
            str: 64 hex characters.
        """
        return CodeWalk.sha_of(text)

