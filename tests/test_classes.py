import unittest
from environment import Environment
from interpreter import ChefInterpreter, ChefError
from parser import Parser
from runtime.classes import ChefClass, ChefInstance


class ClassTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.environment = Environment()
        self.interpreter = ChefInterpreter(environment=self.environment, output=self.output.append)

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_class_and_constructor(self):
        self.run_chef('''class Person
 def init(self, name)
  self.name = name
 endef
endclass
person = Person("Ada")
print person.name
''')
        self.assertEqual(self.output, ["Ada"])

    def test_instance_method_and_return(self):
        self.run_chef('''class Calculator
 def add(self, a, b)
  return a + b
 endef
endclass
calc = Calculator()
print calc.add(4, 5)
''')
        self.assertEqual(self.output, ["9"])

    def test_instance_state_mutation(self):
        self.run_chef('''class Counter
 def init(self)
  self.value = 0
 endef
 def increment(self)
  self.value += 1
 endef
endclass
c = Counter()
c.increment()
c.increment()
print c.value
''')
        self.assertEqual(self.output, ["2"])

    def test_inheritance_and_override(self):
        self.run_chef('''class Animal
 def sound(self)
  return "noise"
 endef
endclass
class Dog(Animal)
 def sound(self)
  return "bark"
 endef
endclass
dog = Dog()
print dog.sound()
''')
        self.assertEqual(self.output, ["bark"])

    def test_super_method_call(self):
        self.run_chef('''class Animal
 def sound(self)
  return "noise"
 endef
endclass
class Dog(Animal)
 def sound(self)
  return super().sound() + " bark"
 endef
endclass
dog = Dog()
print dog.sound()
''')
        self.assertEqual(self.output, ["noise bark"])

    def test_inherited_constructor(self):
        self.run_chef('''class Animal
 def init(self, name)
  self.name = name
 endef
endclass
class Dog(Animal)
endclass
dog = Dog("Milo")
print dog.name
''')
        self.assertEqual(self.output, ["Milo"])

    def test_private_attributes_are_restricted(self):
        self.run_chef('''class Secret
 def init(self)
  self._value = 1
 endef
 def reveal(self)
  return self._value
 endef
endclass
secret = Secret()
print secret.reveal()
''')
        self.assertEqual(self.output, ["1"])
        with self.assertRaises(ChefError):
            self.interpreter.evaluate('secret._value')
        with self.assertRaises(ChefError):
            self.run_chef('secret._value = 2')

    def test_base_class_must_be_a_class(self):
        with self.assertRaises(ChefError):
            self.run_chef('''class Child(123)
endclass
''')

    def test_runtime_type_of_custom_instance(self):
        self.run_chef("class Widget\nendclass\nwidget = Widget()\nprint type_of(widget)")
        self.assertEqual(self.output, ["Widget"])

    def test_isinstance_supports_custom_classes(self):
        self.run_chef("class Parent\nendclass\nclass Child(Parent)\nendclass\nchild = Child()\nprint isinstance(child, Child)\nprint isinstance(child, Parent)")
        self.assertEqual(self.output, ["true", "true"])

    def test_issubclass_supports_custom_classes(self):
        self.run_chef("class Parent\nendclass\nclass Child(Parent)\nendclass\nprint issubclass(Child, Parent)")
        self.assertEqual(self.output, ["true"])

    def test_class_is_a_runtime_value(self):
        self.run_chef('''class Thing
endclass
thing = Thing()
''')
        self.assertIsInstance(self.environment.get("Thing"), ChefClass)
        self.assertIsInstance(self.environment.get("thing"), ChefInstance)


if __name__ == "__main__":
    unittest.main()
