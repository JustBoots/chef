import collections
import collections.abc
import datetime
import decimal
import enum
import fractions
import pathlib
import re
import types
import uuid
from dataclasses import dataclass
from typing import Any, Callable

from runtime.errors import RuntimeTypeError
from runtime.values import Option, Result
from runtime.structs import StructBase
from runtime.generators import ChefGenerator


@dataclass(frozen=True)
class TypeDescriptor:
    name: str
    python_type: object
    category: str
    description: str = ""
    aliases: tuple = ()

    def accepts(self, value):
        if self.python_type is Any:
            return True
        if isinstance(self.python_type, tuple):
            return isinstance(value, self.python_type)
        try:
            return isinstance(value, self.python_type)
        except TypeError:
            return False


class TypeRegistry:
    def __init__(self):
        self._types = {}
        self._python_types = {}
        self._register_defaults()

    def register(self, name, python_type, category="other", description="", aliases=()):
        if not isinstance(name, str) or not name.isidentifier():
            raise RuntimeTypeError(f"Invalid type name: {name!r}.")
        if name in self._types:
            raise RuntimeTypeError(f"Type '{name}' is already registered.")

        descriptor = TypeDescriptor(
            name=name,
            python_type=python_type,
            category=category,
            description=description,
            aliases=tuple(aliases),
        )
        self._types[name] = descriptor

        for alias in aliases:
            if alias in self._types:
                raise RuntimeTypeError(f"Type alias '{alias}' is already registered.")
            self._types[alias] = descriptor

        if isinstance(python_type, type):
            self._python_types.setdefault(python_type, descriptor)

        return descriptor

    def replace(self, name, python_type, category="other", description="", aliases=()):
        old = self._types.get(name)
        if old is not None:
            for key, value in tuple(self._types.items()):
                if value is old:
                    del self._types[key]
        return self.register(name, python_type, category, description, aliases)

    def get(self, name):
        try:
            return self._types[name]
        except KeyError:
            raise RuntimeTypeError(f"Unknown type '{name}'.") from None

    def find(self, name):
        return self._types.get(name)

    def has(self, name):
        return name in self._types

    def type_of(self, value):
        if isinstance(value, ChefGenerator):
            return self._types["Generator"]
        if value is None:
            return self._types["null"]
        if isinstance(value, enum.IntFlag):
            return self._types["IntFlag"]
        if isinstance(value, enum.IntEnum):
            return self._types["IntEnum"]
        if isinstance(value, enum.Flag):
            return self._types["Flag"]
        if isinstance(value, enum.Enum):
            return self._types["Enum"]
        if isinstance(value, bool):
            return self._types["bool"]
        if isinstance(value, int):
            return self._types["int"]
        if isinstance(value, float):
            return self._types["float"]
        if isinstance(value, str):
            return self._types["str"]
        if isinstance(value, complex):
            return self._types["complex"]
        if isinstance(value, decimal.Decimal):
            return self._types["Decimal"]
        if isinstance(value, fractions.Fraction):
            return self._types["Fraction"]
        if isinstance(value, bytes):
            return self._types["bytes"]
        if isinstance(value, bytearray):
            return self._types["bytearray"]
        if isinstance(value, memoryview):
            return self._types["memoryview"]
        if isinstance(value, list):
            return self._types["list"]
        if isinstance(value, StructBase):
            return self._types["Struct"]
        if isinstance(value, tuple) and hasattr(type(value), "_fields"):
            return self._types["NamedTuple"]
        if isinstance(value, tuple):
            return self._types["tuple"]
        if isinstance(value, collections.OrderedDict):
            return self._types["OrderedDict"]
        if isinstance(value, collections.Counter):
            return self._types["Counter"]
        if isinstance(value, collections.defaultdict):
            return self._types["defaultdict"]
        if isinstance(value, dict):
            return self._types["dict"]
        if isinstance(value, set):
            return self._types["set"]
        if isinstance(value, frozenset):
            return self._types["frozenset"]
        if isinstance(value, collections.deque):
            return self._types["deque"]
        if isinstance(value, range):
            return self._types["range"]
        if isinstance(value, slice):
            return self._types["slice"]
        if isinstance(value, pathlib.Path):
            return self._types["Path"]
        if isinstance(value, datetime.datetime):
            return self._types["datetime"]
        if isinstance(value, datetime.date):
            return self._types["date"]
        if isinstance(value, datetime.time):
            return self._types["time"]
        if isinstance(value, datetime.timedelta):
            return self._types["timedelta"]
        if isinstance(value, datetime.timezone):
            return self._types["timezone"]
        if isinstance(value, uuid.UUID):
            return self._types["UUID"]
        if isinstance(value, re.Pattern):
            return self._types["Regex"]
        if isinstance(value, Option):
            return self._types["Option"]
        if isinstance(value, Result):
            return self._types["Result"]
        if isinstance(value, type):
            return self._types["type"]
        for python_type, descriptor in self._python_types.items():
            try:
                if isinstance(value, python_type):
                    return descriptor
            except TypeError:
                continue
        return self._types["object"]

    def is_instance(self, value, type_name):
        return self.get(type_name).accepts(value)

    def names(self, include_aliases=False):
        if include_aliases:
            return tuple(self._types)
        return tuple(dict.fromkeys(
            descriptor.name for descriptor in self._types.values()
        ))

    def by_category(self, category):
        return tuple(
            descriptor for descriptor in dict.fromkeys(self._types.values())
            if descriptor.category == category
        )

    def _register_defaults(self):
        entries = [
            ("int", int, "numeric", "Arbitrary-precision integer.", ("integer", "BigInt")),
            ("float", float, "numeric", "IEEE 754 floating-point number.", ("double",)),
            ("complex", complex, "numeric", "Complex number.", ()),
            ("Enum", enum.Enum, "identifier", "Enumeration member.", ()),
            ("IntEnum", enum.IntEnum, "identifier", "Integer enumeration member.", ()),
            ("Flag", enum.Flag, "identifier", "Bitwise flag enumeration member.", ()),
            ("IntFlag", enum.IntFlag, "identifier", "Integer bitwise flag enumeration member.", ()),
            ("Decimal", decimal.Decimal, "numeric", "Decimal floating-point number.", ("decimal",)),
            ("Fraction", fractions.Fraction, "numeric", "Exact rational number.", ("fraction", "rational")),
            ("str", str, "text", "Unicode text.", ("string",)),
            ("bool", bool, "primitive", "Boolean value.", ("boolean",)),
            ("null", type(None), "primitive", "Absence of a value.", ("NoneType",)),
            ("bytes", bytes, "binary", "Immutable byte sequence.", ()),
            ("bytearray", bytearray, "binary", "Mutable byte sequence.", ()),
            ("memoryview", memoryview, "binary", "Memory view over binary data.", ()),
            ("list", list, "collection", "Mutable ordered collection.", ("array",)),
            ("tuple", tuple, "collection", "Immutable ordered collection.", ()),
            ("NamedTuple", tuple, "structural", "Immutable tuple with named fields.", ()),
            ("Struct", StructBase, "structural", "Mutable or frozen record with named fields.", ()),
            ("dict", dict, "collection", "Key-value mapping.", ("dictionary", "map")),
            ("set", set, "collection", "Mutable unique-value collection.", ()),
            ("frozenset", frozenset, "collection", "Immutable unique-value collection.", ()),
            ("deque", collections.deque, "collection", "Double-ended queue.", ()),
            ("Counter", collections.Counter, "collection", "Element counting mapping.", ()),
            ("defaultdict", collections.defaultdict, "collection", "Mapping with default values.", ()),
            ("OrderedDict", collections.OrderedDict, "collection", "Ordered mapping.", ()),
            ("date", datetime.date, "temporal", "Calendar date.", ()),
            ("time", datetime.time, "temporal", "Time of day.", ()),
            ("datetime", datetime.datetime, "temporal", "Date and time.", ()),
            ("timedelta", datetime.timedelta, "temporal", "Duration between dates or times.", ()),
            ("timezone", datetime.timezone, "temporal", "Fixed UTC offset.", ()),
            ("UUID", uuid.UUID, "identifier", "Universally unique identifier.", ("uuid",)),
            ("range", range, "sequence", "Arithmetic integer sequence.", ()),
            ("slice", slice, "sequence", "Sequence slice descriptor.", ()),
            ("Path", pathlib.Path, "filesystem", "Filesystem path.", ("path",)),
            ("Regex", re.Pattern, "text", "Compiled regular expression.", ("Pattern",)),
            ("Option", Option, "result", "Optional value wrapper.", ()),
            ("Result", Result, "result", "Success or error wrapper.", ()),
            ("type", type, "reflection", "Runtime type object.", ("Type",)),
            ("object", object, "other", "Base object type.", ("AnyObject",)),
            ("Callable", collections.abc.Callable, "functional", "Callable object.", ("Function",)),
            ("Iterator", collections.abc.Iterator, "functional", "Iterator object.", ()),
            ("Iterable", collections.abc.Iterable, "functional", "Iterable object.", ()),
            ("Generator", collections.abc.Generator, "functional", "Generator object.", ()),
            ("Ellipsis", type(Ellipsis), "special", "Ellipsis sentinel.", ()),
        ]
        for entry in entries:
            self.register(*entry)


TYPE_REGISTRY = TypeRegistry()
