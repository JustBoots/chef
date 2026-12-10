import unittest
from environment import Environment
from interpreter import ChefInterpreter, ChefError


class GeneratorTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(environment=Environment(), output=self.output.append)

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_generator_is_lazy(self):
        self.run_chef('''def numbers()
 print "started"
 yield 10
 print "continued"
 yield 20
endef
let generator = numbers()
print "created"
print next(generator)
''')
        self.assertEqual(self.output, ["created", "started", "10"])

    def test_generator_preserves_local_state(self):
        self.run_chef('''def numbers()
 let value = 1
 yield value
 set value = value + 1
 yield value
endef
let generator = numbers()
print next(generator)
print next(generator)
''')
        self.assertEqual(self.output, ["1", "2"])

    def test_generator_can_be_converted_to_list(self):
        self.run_chef('''def numbers()
 yield 1
 yield 2
 yield 3
endef
print list(numbers())
''')
        self.assertEqual(self.output, ["[1, 2, 3]"])

    def test_yield_from_delegates(self):
        self.run_chef('''def first()
 yield 1
 yield 2
endef
def combined()
 yield 0
 yield from first()
 yield 3
endef
print list(combined())
''')
        self.assertEqual(self.output, ["[0, 1, 2, 3]"])

    def test_generator_supports_conditionals_and_loops(self):
        self.run_chef('''def values(count)
 repeat count
  yield 7
 endrepeat
 if count > 0
  yield 9
 endif
endef
print list(values(3))
''')
        self.assertEqual(self.output, ["[7, 7, 7, 9]"])

    def test_generator_return_stops_iteration(self):
        self.run_chef('''def values()
 yield 1
 return 99
 yield 2
endef
print list(values())
''')
        self.assertEqual(self.output, ["[1]"])

    def test_next_default(self):
        self.run_chef('''def values()
 yield 5
endef
let generator = values()
print next(generator, -1)
print next(generator, -1)
''')
        self.assertEqual(self.output, ["5", "-1"])

    def test_generator_has_generator_runtime_type(self):
        self.run_chef('''def values()
 yield 1
endef
let generator = values()
print type_of(generator)
''')
        self.assertEqual(self.output, ["Generator"])

    def test_regular_function_unchanged(self):
        self.run_chef('''def add(a, b)
 return a + b
endef
print add(2, 3)
''')
        self.assertEqual(self.output, ["5"])

    def test_yield_outside_generator_errors(self):
        with self.assertRaises(ChefError):
            self.run_chef('yield 1')


if __name__ == "__main__":
    unittest.main()
