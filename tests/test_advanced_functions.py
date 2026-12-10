import unittest
from environment import Environment
from interpreter import ChefInterpreter, ChefError


class AdvancedFunctionTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(environment=Environment(), output=self.output.append)

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_default_arguments(self):
        self.run_chef('''def greet(name, greeting="Hello")
 return greeting + " " + name
endef
print greet("Ada")
print greet("Grace", greeting="Hi")
''')
        self.assertEqual(self.output, ["Hello Ada", "Hi Grace"])

    def test_positional_and_keyword_arguments(self):
        self.run_chef('''def describe(name, age)
 return name + " is " + str(age)
endef
print describe(age=30, name="Ada")
''')
        self.assertEqual(self.output, ["Ada is 30"])

    def test_variadic_arguments(self):
        self.run_chef('''def collect(first, *rest, **options)
 return [first, rest, options]
endef
result = collect(1, 2, 3, colour="blue", active=true)
print result[0]
print result[1]
print result[2]["colour"]
print result[2]["active"]
''')
        self.assertEqual(self.output, ["1", "(2, 3)", "blue", "true"])

    def test_nested_function_closure_survives_return(self):
        self.run_chef('''def make_adder(amount)
 def add(value)
  return amount + value
 endef
 return add
endef
add_five = make_adder(5)
print add_five(7)
''')
        self.assertEqual(self.output, ["12"])

    def test_closure_captures_definition_scope(self):
        self.run_chef('''value = 10
def make_reader()
 value = 20
 def read()
  return value
 endef
 return read
endef
reader = make_reader()
value = 99
print reader()
''')
        self.assertEqual(self.output, ["20"])

    def test_decorator(self):
        self.run_chef('''def add_exclamation(function)
 def wrapper(*args, **kwargs)
  return function(*args, **kwargs) + "!"
 endef
 return wrapper
endef
@add_exclamation
def greet(name)
 return "Hello " + name
endef
print greet("Ada")
''')
        self.assertEqual(self.output, ["Hello Ada!"])

    def test_decorators_apply_bottom_up(self):
        self.run_chef('''def add_a(function)
 def wrapper(value)
  return function(value) + "A"
 endef
 return wrapper
endef
def add_b(function)
 def wrapper(value)
  return function(value) + "B"
 endef
 return wrapper
endef
@add_a
@add_b
def value(text)
 return text
endef
print value("X")
''')
        self.assertEqual(self.output, ["XBA"])

    def test_first_class_function(self):
        self.run_chef('''def multiply(a, b)
 return a * b
endef
operation = multiply
print operation(6, 7)
''')
        self.assertEqual(self.output, ["42"])

    def test_method_default_arguments_and_keywords(self):
        self.run_chef('''class Greeter
 def greet(self, name, greeting="Hello")
  return greeting + " " + name
 endef
endclass
greeter = Greeter()
print greeter.greet("Ada")
print greeter.greet(name="Grace", greeting="Hi")
''')
        self.assertEqual(self.output, ["Hello Ada", "Hi Grace"])

    def test_keyword_arguments_in_command_style_statement(self):
        self.run_chef('''def show(name, **options)
 print name
 print options["mode"]
endef
show("Chef", mode="fast")
''')
        self.assertEqual(self.output, ["Chef", "fast"])

    def test_missing_argument_has_clear_error(self):
        with self.assertRaises(ChefError):
            self.run_chef('''def greet(name)
 return name
endef
print greet()
''')

    def test_duplicate_argument_has_clear_error(self):
        with self.assertRaises(ChefError):
            self.run_chef('''def greet(name)
 return name
endef
print greet("Ada", name="Grace")
''')


if __name__ == "__main__":
    unittest.main()
