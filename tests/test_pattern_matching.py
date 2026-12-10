import unittest
from environment import Environment
from interpreter import ChefInterpreter, ChefError


class PatternMatchingTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(environment=Environment(), output=self.output.append)

    def run_chef(self, source):
        return self.interpreter.execute_source(source)

    def test_literal_match(self):
        self.run_chef('''match 2
 case 1
  print "one"
 case 2
  print "two"
 case _
  print "other"
endmatch''')
        self.assertEqual(self.output, ["two"])

    def test_wildcard_match(self):
        self.run_chef('''match 99
 case 1
  print "one"
 case _
  print "fallback"
endmatch''')
        self.assertEqual(self.output, ["fallback"])

    def test_capture_pattern(self):
        self.run_chef('''match 42
 case result
  print result
endmatch''')
        self.assertEqual(self.output, ["42"])

    def test_sequence_destructuring(self):
        self.run_chef('''match ["hello", 7]
 case [word, number]
  print word
  print number
endmatch''')
        self.assertEqual(self.output, ["hello", "7"])

    def test_mapping_destructuring(self):
        self.run_chef('''match {"name": "Chef", "version": 5}
 case {"name": app, "version": version}
  print app
  print version
endmatch''')
        self.assertEqual(self.output, ["Chef", "5"])

    def test_or_pattern(self):
        self.run_chef('''match 3
 case 1 | 2 | 3
  print "small"
 case _
  print "large"
endmatch''')
        self.assertEqual(self.output, ["small"])

    def test_failed_case_does_not_leak_bindings(self):
        self.run_chef('''match [1, 2]
 case [first, 3]
  print "wrong"
 case _
  print "fallback"
endmatch''')
        self.assertEqual(self.output, ["fallback"])
        self.assertFalse(self.interpreter.environment.contains("first"))

    def test_type_pattern(self):
        self.run_chef('''match 12
 case int()
  print "integer"
 case str()
  print "string"
endmatch''')
        self.assertEqual(self.output, ["integer"])

    def test_match_inside_generator(self):
        self.run_chef('''def choose(value)
 match value
  case 1
   yield "one"
  case _
   yield "other"
 endmatch
endef
print list(choose(1))''')
        self.assertEqual(self.output, ["[one]"])

    def test_match_without_case_is_rejected(self):
        with self.assertRaises(ChefError):
            self.run_chef('''match 1
endmatch''')


if __name__ == "__main__":
    unittest.main()
