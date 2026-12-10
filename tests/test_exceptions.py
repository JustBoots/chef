import unittest

from interpreter import ChefInterpreter, ChefError
from environment import Environment
from parser import Parser
from ast_nodes import Try


class ExceptionHandlingTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.environment = Environment()
        self.interpreter = ChefInterpreter(
            environment=self.environment,
            output=self.output.append,
        )

    def execute(self, source):
        return self.interpreter.execute_source(source)

    def test_parse_try_catch(self):
        program = Parser.from_source(
            'try\n print "safe"\ncatch error\n print error\nendtry'
        ).parse()
        self.assertIsInstance(program.statements[0], Try)
        self.assertEqual(program.statements[0].error_name, "error")

    def test_catches_thrown_error(self):
        self.execute(
            'try\n'
            '    throw "something went wrong"\n'
            'catch error\n'
            '    print error\n'
            'endtry'
        )
        self.assertEqual(len(self.output), 1)
        self.assertIn("something went wrong", self.output[0])

    def test_finally_runs_after_success(self):
        self.execute(
            'try\n'
            '    print "body"\n'
            'finally\n'
            '    print "cleanup"\n'
            'endtry'
        )
        self.assertEqual(self.output, ["body", "cleanup"])

    def test_finally_runs_after_caught_error(self):
        self.execute(
            'try\n'
            '    throw "failure"\n'
            'catch error\n'
            '    print "caught"\n'
            'finally\n'
            '    print "cleanup"\n'
            'endtry'
        )
        self.assertEqual(self.output, ["caught", "cleanup"])

    def test_unhandled_error_is_rethrown_after_finally(self):
        with self.assertRaises(ChefError):
            self.execute(
                'try\n'
                '    throw "failure"\n'
                'finally\n'
                '    print "cleanup"\n'
                'endtry'
            )
        self.assertEqual(self.output, ["cleanup"])

    def test_catch_variable_is_scoped(self):
        self.execute(
            'try\n'
            '    throw "failure"\n'
            'catch error\n'
            '    print error\n'
            'endtry'
        )
        self.assertFalse(self.environment.contains("error"))

    def test_try_requires_handler_or_finally(self):
        with self.assertRaises(ChefError):
            self.execute('try\n print "x"\nendtry')


if __name__ == "__main__":
    unittest.main()
