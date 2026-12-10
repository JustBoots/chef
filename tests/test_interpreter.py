
import tempfile
import unittest

from pathlib import Path

from interpreter import ChefInterpreter, ChefError
from environment import Environment


class InterpreterTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.environment = Environment()

        self.interpreter = ChefInterpreter(
            environment=self.environment,
            output=self.output.append,
            input_function=lambda prompt: "test input",
        )

    def execute(self, source):
        return self.interpreter.execute_source(source)

    def test_print_string(self):
        self.execute('print "Hello"')

        self.assertEqual(self.output, ["Hello"])

    def test_print_number(self):
        self.execute("print 42")

        self.assertEqual(self.output, ["42"])

    def test_print_multiple_lines(self):
        self.execute(
            'print "First"\n'
            'print "Second"\n'
            'print "Third"'
        )

        self.assertEqual(
            self.output,
            ["First", "Second", "Third"]
        )

    def test_variable_assignment(self):
        self.execute("x = 10")

        self.assertEqual(
            self.environment.get("x"),
            10
        )

    def test_variable_retrieval(self):
        self.execute(
            'x = 25\n'
            'print x'
        )

        self.assertEqual(self.output, ["25"])

    def test_variable_arithmetic(self):
        self.execute(
            'x = 10\n'
            'y = 5\n'
            'print x + y'
        )

        self.assertEqual(self.output, ["15"])

    def test_assignment_arithmetic(self):
        self.execute(
            'x = 10\n'
            'x += 5\n'
            'print x'
        )

        self.assertEqual(self.output, ["15"])

    def test_boolean_expression(self):
        self.execute("print 10 > 5")

        self.assertEqual(self.output, ["true"])

    def test_boolean_values(self):
        self.execute(
            'x = true\n'
            'print x'
        )

        self.assertEqual(self.output, ["true"])

    def test_if_true(self):
        self.execute(
            'if 10 > 5\n'
            '    print "True branch"\n'
            'endif'
        )

        self.assertEqual(self.output, ["True branch"])

    def test_if_false(self):
        self.execute(
            'if 5 > 10\n'
            '    print "Wrong"\n'
            'endif'
        )

        self.assertEqual(self.output, [])

    def test_if_else(self):
        self.execute(
            'if 5 > 10\n'
            '    print "Wrong"\n'
            'else\n'
            '    print "Correct"\n'
            'endif'
        )

        self.assertEqual(self.output, ["Correct"])

    def test_repeat(self):
        self.execute(
            'repeat 3\n'
            '    print "Hello"\n'
            'endrepeat'
        )

        self.assertEqual(
            self.output,
            ["Hello", "Hello", "Hello"]
        )

    def test_repeat_zero_times(self):
        self.execute(
            'repeat 0\n'
            '    print "Hello"\n'
            'endrepeat'
        )

        self.assertEqual(self.output, [])

    def test_while(self):
        self.execute(
            'x = 0\n'
            'while x < 3\n'
            '    print x\n'
            '    x += 1\n'
            'endwhile'
        )

        self.assertEqual(
            self.output,
            ["0", "1", "2"]
        )

    def test_function_definition_and_call(self):
        self.execute(
            'def greet(name)\n'
            '    print name\n'
            'endef\n'
            'greet("Elliot")'
        )

        self.assertEqual(self.output, ["Elliot"])

    def test_function_return(self):
        self.execute(
            'def add(a, b)\n'
            '    return a + b\n'
            'endef\n'
            'result = add(10, 5)\n'
            'print result'
        )

        self.assertEqual(self.output, ["15"])

    def test_function_local_variables(self):
        self.execute(
            'x = 10\n'
            'def change()\n'
            '    x = 20\n'
            'endef\n'
            'change()\n'
            'print x'
        )

        self.assertEqual(self.output, ["10"])

    def test_input(self):
        self.execute(
            'input username\n'
            'print username'
        )

        self.assertEqual(self.output, ["test input"])

    def test_right_composition_order(self):
        self.execute(
            'print "B" >> print "A"'
        )

        self.assertEqual(
            self.output,
            ["A", "B"]
        )

    def test_right_composition_repetition(self):
        self.execute(
            'print "B" >> print "A" >> repeat 3'
        )

        self.assertEqual(
            self.output,
            [
                "A", "B",
                "A", "B",
                "A", "B",
            ]
        )

    def test_deferred_composition(self):
        self.execute(
            'print "Done" >< repeat "Working..." 3'
        )

        self.assertEqual(
            self.output,
            [
                "Working...",
                "Working...",
                "Working...",
                "Done",
            ]
        )

    def test_append_redirection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "output.txt"

            self.interpreter.current_directory = Path(directory)

            self.execute(
                'print "Hello" > "output.txt"'
            )

            self.assertEqual(
                path.read_text(encoding="utf-8"),
                "Hello\n"
            )

            self.assertEqual(self.output, [])

    def test_append_redirection_appends(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "output.txt"

            path.write_text(
                "Existing\n",
                encoding="utf-8"
            )

            self.interpreter.current_directory = Path(directory)

            self.execute(
                'print "New" > "output.txt"'
            )

            self.assertEqual(
                path.read_text(encoding="utf-8"),
                "Existing\nNew\n"
            )

    def test_throw(self):
        with self.assertRaises(ChefError):
            self.execute('throw "Something went wrong"')

    def test_negative_repeat_count(self):
        with self.assertRaises(ChefError):
            self.execute(
                'repeat -1\n'
                '    print "Hello"\n'
                'endrepeat'
            )

    def test_invalid_expression(self):
        with self.assertRaises(ChefError):
            self.execute("print unknown_variable")

    def test_persistent_environment(self):
        self.execute("x = 100")
        self.execute("print x")

        self.assertEqual(self.output, ["100"])

    def test_string_interpolation(self):
        self.execute(
            'name = "Elliot"\n'
            'print "Hello {name}"'
        )

        self.assertEqual(
            self.output,
            ["Hello Elliot"]
        )

    def test_runtime_type_builtins(self):
        self.execute(
            'print type_of(Decimal("0.1"))\n'
            'print is_type(42, "int")\n'
            'print cast("123", "int")'
        )

        self.assertEqual(
            self.output,
            ["Decimal", "true", "123"]
        )


    def test_enum_struct_and_namedtuple_builtins(self):
        self.execute(
            'Colour = Enum("Colour", {"RED": 1, "BLUE": 2})\n'
            'print Colour.RED\n'
            'Point = Struct("Point", [("x", int), ("y", int)])\n'
            'point = Point(3, 4)\n'
            'print point.x\n'
            'print point.as_dict()["y"]\n'
            'Pair = NamedTuple("Pair", [("left", int), ("right", int)])\n'
            'pair = Pair(5, 6)\n'
            'print pair.left\n'
            'print type_of(pair)'
        )
        self.assertEqual(
            self.output,
            ["Colour.RED", "3", "4", "5", "NamedTuple"]
        )

    def test_extended_runtime_constructors(self):
        self.execute(
            'print type_of(Fraction(1, 3))\n'
            'print type_of(Path("folder"))\n'
            'print type_of(Regex("chef"))\n'
            'print type_of(UUID("12345678-1234-5678-1234-567812345678"))'
        )

        self.assertEqual(
            self.output,
            ["Fraction", "Path", "Regex", "UUID"]
        )


if __name__ == "__main__":
    unittest.main()
