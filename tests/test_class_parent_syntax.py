import unittest

from environment import Environment
from interpreter import ChefError, ChefInterpreter


class ClassParentSyntaxTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(
            environment=Environment(),
            output=self.output.append,
        )

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_csharp_style_single_parent(self):
        self.run_chef('''class Animal()
 def speak(self)
  return "animal"
 endef
endclass
class Dog() : Animal
 def speak(self)
  return "dog"
 endef
endclass
print Dog().speak()
print isinstance(Dog(), Animal)
''')
        self.assertEqual(self.output, ["dog", "true"])

    def test_csharp_style_multiple_parents(self):
        self.run_chef('''class Hello
 def hello(self)
  return "hello"
 endef
endclass
class Greetings
 def greetings(self)
  return "greetings"
 endef
endclass
class Hi() : Hello, Greetings
endclass
value = Hi()
print value.hello()
print value.greetings()
print isinstance(value, Hello)
print isinstance(value, Greetings)
''')
        self.assertEqual(self.output, ["hello", "greetings", "true", "true"])

    def test_csharp_style_multiple_inheritance_uses_mro_for_super(self):
        self.run_chef('''class Root
 def chain(self)
  return "R"
 endef
endclass
class Left() : Root
 def chain(self)
  return "L" + super().chain()
 endef
endclass
class Right() : Root
 def chain(self)
  return "X" + super().chain()
 endef
endclass
class Final() : Left, Right
endclass
print Final().chain()
''')
        self.assertEqual(self.output, ["LXR"])

    def test_parent_can_be_declared_without_empty_parentheses(self):
        self.run_chef('''class Parent
 def value(self)
  return 42
 endef
endclass
class Child : Parent
endclass
print Child().value()
''')
        self.assertEqual(self.output, ["42"])

    def test_legacy_parentheses_syntax_remains_supported(self):
        self.run_chef('''class Parent
 def value(self)
  return 42
 endef
endclass
class Child(Parent)
endclass
print Child().value()
''')
        self.assertEqual(self.output, ["42"])

    def test_parenthesized_and_colon_parents_can_be_combined(self):
        self.run_chef('''class First
 def first(self)
  return 1
 endef
endclass
class Second
 def second(self)
  return 2
 endef
endclass
class Third
 def third(self)
  return 3
 endef
endclass
class Combined(First) : Second, Third
endclass
value = Combined()
print value.first() + value.second() + value.third()
''')
        self.assertEqual(self.output, ["6"])

    def test_inconsistent_mro_still_fails_with_colon_syntax(self):
        with self.assertRaises(ChefError):
            self.run_chef('''class A
endclass
class B
endclass
class AB() : A, B
endclass
class BA() : B, A
endclass
class Impossible() : AB, BA
endclass
''')


if __name__ == "__main__":
    unittest.main()
