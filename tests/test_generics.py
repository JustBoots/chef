import unittest

from interpreter import ChefError, ChefInterpreter


class GenericTypeTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(output=self.output.append)

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_generic_function_with_typevar(self):
        self.run_chef('''T = TypeVar("T")
def first(values: List[T]) -> T
 return values[0]
endef
print first([4, 5, 6])
print first(["chef", "language"])
''')
        self.assertEqual(self.output, ["4", "chef"])

    def test_parameter_annotation_rejects_wrong_type(self):
        with self.assertRaisesRegex(ChefError, "expected int, got str"):
            self.run_chef('''def add_one(value: int) -> int
 return value + 1
endef
print add_one("one")
''')

    def test_return_annotation_rejects_wrong_type(self):
        with self.assertRaisesRegex(ChefError, "expected str, got int"):
            self.run_chef('''def wrong() -> str
 return 123
endef
print wrong()
''')

    def test_optional_annotation(self):
        self.run_chef('''def maybe(value: Optional[int]) -> Optional[int]
 return value
endef
print maybe(null)
print maybe(12)
''')
        self.assertEqual(self.output, ["null", "12"])

    def test_union_annotation(self):
        self.run_chef('''def show(value: Union[int, str]) -> Union[int, str]
 return value
endef
print show("hello")
print show(8)
''')
        self.assertEqual(self.output, ["hello", "8"])

    def test_generic_class_specialization(self):
        self.run_chef('''class Box[T]
 def init(self, value: T)
  self.value = value
 endef
 def get(self) -> T
  return self.value
 endef
endclass
box = Box[int](42)
print box.get()
print isinstance(box, Box[int])
print isinstance(box, Box[str])
''')
        self.assertEqual(self.output, ["42", "true", "false"])

    def test_generic_class_checks_constructor_argument(self):
        with self.assertRaisesRegex(ChefError, "expected T, got str"):
            self.run_chef('''class Box[T]
 def init(self, value: T)
  self.value = value
 endef
endclass
box = Box[int]("wrong")
''')

    def test_generic_class_requires_type_arguments(self):
        with self.assertRaisesRegex(ChefError, "requires type arguments"):
            self.run_chef('''class Box[T]
endclass
box = Box()
''')

    def test_generic_class_checks_type_argument_count(self):
        with self.assertRaisesRegex(ChefError, "expects 1 type argument"):
            self.run_chef('''class Box[T]
endclass
box = Box[int, str]()
''')

    def test_nested_generic_collection_annotation(self):
        self.run_chef('''def names(values: Dict[str, List[int]]) -> int
 return len(values["numbers"])
endef
print names({"numbers": [1, 2, 3]})
''')
        self.assertEqual(self.output, ["3"])

    def test_nested_generic_collection_rejects_bad_value(self):
        with self.assertRaisesRegex(ChefError, r"expected dict\[str, list\[int\]\]"):
            self.run_chef('''def names(values: Dict[str, List[int]]) -> int
 return len(values["numbers"])
endef
print names({"numbers": [1, "two"]})
''')

    def test_builtin_generic_alias(self):
        self.run_chef('''def total(values: list[int]) -> int
 return sum(values)
endef
print total([2, 3, 4])
''')
        self.assertEqual(self.output, ["9"])


if __name__ == "__main__":
    unittest.main()
