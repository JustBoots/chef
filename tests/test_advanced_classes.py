import unittest

from environment import Environment
from interpreter import ChefError, ChefInterpreter


class AdvancedClassTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(environment=Environment(), output=self.output.append)

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_static_method_on_class_and_instance(self):
        self.run_chef('''class Math
 @staticmethod
 def double(value)
  return value * 2
 endef
endclass
print Math.double(4)
math = Math()
print math.double(5)
''')
        self.assertEqual(self.output, ["8", "10"])

    def test_class_method_receives_class(self):
        self.run_chef('''class Item
 @classmethod
 def class_name(cls)
  return cls
 endef
endclass
print Item.class_name()
''')
        self.assertEqual(self.output, ["<class 'Item'>"])

    def test_property_getter_and_setter(self):
        self.run_chef('''class Box
 def init(self, value)
  self._value = value
 endef
 @property
 def value(self)
  return self._value
 endef
 @value.setter
 def value(self, new_value)
  self._value = new_value
 endef
endclass
box = Box(3)
print box.value
box.value = 9
print box.value
''')
        self.assertEqual(self.output, ["3", "9"])

    def test_read_only_property_rejects_assignment(self):
        self.run_chef('''class Box
 @property
 def value(self)
  return 3
 endef
endclass
box = Box()
''')
        with self.assertRaises(ChefError):
            self.run_chef("box.value = 4")

    def test_multiple_inheritance_and_mro(self):
        self.run_chef('''class Root
 def chain(self)
  return "R"
 endef
endclass
class Left(Root)
 def chain(self)
  return "L" + super().chain()
 endef
endclass
class Right(Root)
 def chain(self)
  return "X" + super().chain()
 endef
endclass
class Final(Left, Right)
endclass
value = Final()
print value.chain()
print isinstance(value, Right)
print issubclass(Final, Root)
''')
        self.assertEqual(self.output, ["LXR", "true", "true"])

    def test_multiple_inheritance_rejects_inconsistent_mro(self):
        with self.assertRaises(ChefError):
            self.run_chef('''class A
endclass
class B
endclass
class AB(A, B)
endclass
class BA(B, A)
endclass
class Impossible(AB, BA)
endclass
''')

    def test_binary_operator_overload(self):
        self.run_chef('''class Number
 def init(self, value)
  self.value = value
 endef
 def __add__(self, other)
  return Number(self.value + other.value)
 endef
endclass
a = Number(2)
b = Number(5)
c = a + b
print c.value
''')
        self.assertEqual(self.output, ["7"])

    def test_comparison_operator_overload(self):
        self.run_chef('''class Number
 def init(self, value)
  self.value = value
 endef
 def __lt__(self, other)
  return self.value < other.value
 endef
endclass
print Number(2) < Number(3)
''')
        self.assertEqual(self.output, ["true"])

    def test_abstract_method_blocks_instantiation(self):
        with self.assertRaises(ChefError):
            self.run_chef('''class AbstractWorker
 @abstractmethod
 def work(self)
  return null
 endef
endclass
worker = AbstractWorker()
''')

    def test_subclass_implements_abstract_method(self):
        self.run_chef('''class AbstractWorker
 @abstractmethod
 def work(self)
  return null
 endef
endclass
class Worker(AbstractWorker)
 def work(self)
  return "done"
 endef
endclass
worker = Worker()
print worker.work()
''')
        self.assertEqual(self.output, ["done"])
    def test_abstract_method_implementation_can_be_inherited(self):
        self.run_chef('''class AbstractWorker
 @abstractmethod
 def work(self)
  return null
 endef
endclass
class Worker(AbstractWorker)
 def work(self)
  return "done"
 endef
endclass
class SeniorWorker(Worker)
endclass
worker = SeniorWorker()
print worker.work()
''')
        self.assertEqual(self.output, ["done"])

    def test_unary_operator_overload(self):
        self.run_chef('''class Number
 def init(self, value)
  self.value = value
 endef
 def __neg__(self)
  return Number(-self.value)
 endef
endclass
number = -Number(4)
print number.value
''')
        self.assertEqual(self.output, ["-4"])

    def test_reverse_operator_overload(self):
        self.run_chef('''class Number
 def init(self, value)
  self.value = value
 endef
 def __radd__(self, other)
  return other + self.value
 endef
endclass
print 5 + Number(3)
''')
        self.assertEqual(self.output, ["8"])

