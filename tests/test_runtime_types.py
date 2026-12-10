import collections
import datetime
import enum
import decimal
import fractions
import pathlib
import re
import unittest
import uuid

from runtime.conversions import can_convert, convert
from runtime.errors import ConversionError, RuntimeTypeError
from runtime.type_registry import TYPE_REGISTRY, TypeRegistry
from runtime.values import Option, Result
from runtime.structs import Struct


class RuntimeTypeTests(unittest.TestCase):
    def test_primitive_types(self):
        self.assertEqual(TYPE_REGISTRY.type_of(12).name, "int")
        self.assertEqual(TYPE_REGISTRY.type_of(2.5).name, "float")
        self.assertEqual(TYPE_REGISTRY.type_of("chef").name, "str")
        self.assertEqual(TYPE_REGISTRY.type_of(True).name, "bool")
        self.assertEqual(TYPE_REGISTRY.type_of(None).name, "null")

    def test_bool_is_not_classified_as_integer(self):
        self.assertEqual(TYPE_REGISTRY.type_of(True).name, "bool")

    def test_numeric_types(self):
        self.assertEqual(TYPE_REGISTRY.type_of(2 + 3j).name, "complex")
        self.assertEqual(TYPE_REGISTRY.type_of(decimal.Decimal("1.2")).name, "Decimal")
        self.assertEqual(TYPE_REGISTRY.type_of(fractions.Fraction(1, 3)).name, "Fraction")

    def test_binary_types(self):
        self.assertEqual(TYPE_REGISTRY.type_of(b"abc").name, "bytes")
        self.assertEqual(TYPE_REGISTRY.type_of(bytearray(b"abc")).name, "bytearray")
        self.assertEqual(TYPE_REGISTRY.type_of(memoryview(b"abc")).name, "memoryview")

    def test_collection_types(self):
        self.assertEqual(TYPE_REGISTRY.type_of([1]).name, "list")
        self.assertEqual(TYPE_REGISTRY.type_of((1,)).name, "tuple")
        self.assertEqual(TYPE_REGISTRY.type_of({"a": 1}).name, "dict")
        self.assertEqual(TYPE_REGISTRY.type_of({1, 2}).name, "set")
        self.assertEqual(TYPE_REGISTRY.type_of(frozenset({1})).name, "frozenset")
        self.assertEqual(TYPE_REGISTRY.type_of(collections.deque([1])).name, "deque")
        self.assertEqual(TYPE_REGISTRY.type_of(collections.Counter("aba")).name, "Counter")
        self.assertEqual(TYPE_REGISTRY.type_of(collections.defaultdict(list)).name, "defaultdict")
        self.assertEqual(TYPE_REGISTRY.type_of(collections.OrderedDict()).name, "OrderedDict")

    def test_temporal_and_special_types(self):
        self.assertEqual(TYPE_REGISTRY.type_of(datetime.date.today()).name, "date")
        self.assertEqual(TYPE_REGISTRY.type_of(datetime.datetime.now()).name, "datetime")
        self.assertEqual(TYPE_REGISTRY.type_of(datetime.time()).name, "time")
        self.assertEqual(TYPE_REGISTRY.type_of(datetime.timedelta()).name, "timedelta")
        self.assertEqual(TYPE_REGISTRY.type_of(uuid.uuid4()).name, "UUID")
        self.assertEqual(TYPE_REGISTRY.type_of(pathlib.Path(".")).name, "Path")
        self.assertEqual(TYPE_REGISTRY.type_of(re.compile("chef")).name, "Regex")
        self.assertEqual(TYPE_REGISTRY.type_of(range(3)).name, "range")
        self.assertEqual(TYPE_REGISTRY.type_of(slice(1, 3)).name, "slice")

    def test_aliases(self):
        self.assertIs(TYPE_REGISTRY.get("integer"), TYPE_REGISTRY.get("int"))
        self.assertIs(TYPE_REGISTRY.get("string"), TYPE_REGISTRY.get("str"))
        self.assertIs(TYPE_REGISTRY.get("BigInt"), TYPE_REGISTRY.get("int"))

    def test_custom_registration(self):
        registry = TypeRegistry()
        descriptor = registry.register("Point", tuple, "structural")
        self.assertIs(registry.get("Point"), descriptor)
        self.assertTrue(registry.is_instance((1, 2), "Point"))
        with self.assertRaises(RuntimeTypeError):
            registry.register("Point", tuple)


    def test_enum_types(self):
        class Colour(enum.Enum):
            RED = 1
            BLUE = 2

        class Permission(enum.IntFlag):
            READ = 1
            WRITE = 2

        self.assertEqual(TYPE_REGISTRY.type_of(Colour.RED).name, "Enum")
        self.assertEqual(TYPE_REGISTRY.type_of(Permission.READ).name, "IntFlag")
        self.assertTrue(TYPE_REGISTRY.is_instance(Colour.RED, "Enum"))
        self.assertTrue(TYPE_REGISTRY.is_instance(Permission.READ, "IntFlag"))

    def test_struct_type(self):
        Point = Struct("Point", [("x", int), ("y", int)])
        point = Point(3, 4)
        self.assertEqual(TYPE_REGISTRY.type_of(point).name, "Struct")
        self.assertEqual(point.as_dict(), {"x": 3, "y": 4})
        self.assertEqual(tuple(point), (3, 4))
        self.assertEqual(point.replace(x=8).x, 8)

    def test_named_tuple_type(self):
        from collections import namedtuple
        Point = namedtuple("Point", "x y")
        point = Point(3, 4)
        self.assertEqual(TYPE_REGISTRY.type_of(point).name, "NamedTuple")

    def test_option(self):
        value = Option.some(5)
        self.assertTrue(value.is_some)
        self.assertEqual(value.value, 5)
        self.assertEqual(value.map(lambda item: item * 2).value, 10)
        self.assertTrue(Option.none().is_none)
        with self.assertRaises(ValueError):
            _ = Option.none().value

    def test_result(self):
        result = Result.ok(5)
        self.assertTrue(result.is_ok)
        self.assertEqual(result.value, 5)
        self.assertEqual(result.map(lambda item: item + 1).value, 6)
        error = Result.err("bad")
        self.assertTrue(error.is_err)
        self.assertEqual(error.error, "bad")
        self.assertEqual(error.unwrap_or(10), 10)

    def test_conversions(self):
        self.assertEqual(convert("42", "int"), 42)
        self.assertEqual(convert("3.5", "float"), 3.5)
        self.assertEqual(convert("true", "bool"), True)
        self.assertEqual(convert("false", "bool"), False)
        self.assertEqual(convert("1.25", "Decimal"), decimal.Decimal("1.25"))
        self.assertEqual(convert("1/3", "Fraction"), fractions.Fraction(1, 3))
        self.assertEqual(convert("chef", "bytes"), b"chef")
        self.assertEqual(convert("folder/file", "Path"), pathlib.Path("folder/file"))
        self.assertEqual(convert("2026-12-10", "date"), datetime.date(2026, 12, 10))

    def test_failed_conversion(self):
        with self.assertRaises(ConversionError):
            convert("not a number", "int")
        self.assertFalse(can_convert("not a number", "int"))
        self.assertTrue(can_convert("123", "int"))


if __name__ == "__main__":
    unittest.main()
