import unittest
from environment import Environment
from interpreter import ChefInterpreter, ChefError


class IterationTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(environment=Environment(), output=self.output.append)

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_for_over_list(self):
        self.run_chef('''for item in [1, 2, 3]
 print item
endfor''')
        self.assertEqual(self.output, ["1", "2", "3"])

    def test_for_over_range(self):
        self.run_chef('''for item in range(3)
 print item
endfor''')
        self.assertEqual(self.output, ["0", "1", "2"])

    def test_for_over_generator(self):
        self.run_chef('''def values()
 yield 4
 yield 5
endef
for item in values()
 print item
endfor''')
        self.assertEqual(self.output, ["4", "5"])

    def test_for_in_generator_function(self):
        self.run_chef('''def values()
 for item in [2, 3]
  yield item * 2
 endfor
endef
print list(values())''')
        self.assertEqual(self.output, ["[4, 6]"])

    def test_custom_iterator_protocol(self):
        self.run_chef('''class Counter
 def init(self, limit)
  let self.limit = limit
  let self.value = 0
 endef
 def __iter__(self)
  return self
 endef
 def __next__(self)
  if self.value >= self.limit
   stop_iteration()
  endif
  let current = self.value
  set self.value = self.value + 1
  return current
 endef
endclass
for number in Counter(3)
 print number
endfor''')
        self.assertEqual(self.output, ["0", "1", "2"])

    def test_non_iterable_has_clear_error(self):
        with self.assertRaises(ChefError):
            self.run_chef('''for item in 42
 print item
endfor''')

    def test_loop_variable_available_after_loop(self):
        self.run_chef('''for item in [7]
 print item
endfor
print item''')
        self.assertEqual(self.output, ["7", "7"])


if __name__ == "__main__":
    unittest.main()
