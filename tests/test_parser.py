
import unittest

from parser import Parser, ParserError
from ast_nodes import (
    Program,
    Print,
    Input,
    Assignment,
    If,
    Repeat,
    While,
    FunctionDef,
    Composition,
    AppendRedirection,
)


class ParserTests(unittest.TestCase):
    def parse(self, source):
        return Parser.from_source(source).parse()

    def first_statement(self, source):
        program = self.parse(source)
        self.assertIsInstance(program, Program)
        self.assertGreater(len(program.statements), 0)
        return program.statements[0]

    def test_empty_source(self):
        program = self.parse("")
        self.assertIsInstance(program, Program)
        self.assertEqual(program.statements, [])

    def test_print_statement(self):
        statement = self.first_statement('print "Hello"')
        self.assertIsInstance(statement, Print)

    def test_input_statement(self):
        statement = self.first_statement("input username")
        self.assertIsInstance(statement, Input)

    def test_variable_assignment(self):
        statement = self.first_statement("x = 10")
        self.assertIsInstance(statement, Assignment)
        self.assertEqual(statement.name, "x")

    def test_variable_declaration(self):
        statement = self.first_statement("let x = 10")
        self.assertIsInstance(statement, Assignment)
        self.assertEqual(statement.name, "x")
        self.assertTrue(statement.declaration)

    def test_multiple_statements(self):
        program = self.parse(
            'x = 10\n'
            'print x\n'
            'y = 20'
        )

        self.assertEqual(len(program.statements), 3)
        self.assertIsInstance(program.statements[0], Assignment)
        self.assertIsInstance(program.statements[1], Print)
        self.assertIsInstance(program.statements[2], Assignment)

    def test_if_statement(self):
        statement = self.first_statement(
            'if x > 5\n'
            '    print "Large"\n'
            'endif'
        )

        self.assertIsInstance(statement, If)

    def test_if_else_statement(self):
        statement = self.first_statement(
            'if x > 5\n'
            '    print "Large"\n'
            'else\n'
            '    print "Small"\n'
            'endif'
        )

        self.assertIsInstance(statement, If)
        self.assertIsNotNone(statement.else_body)

    def test_repeat_statement(self):
        statement = self.first_statement(
            'repeat 5\n'
            '    print "Hello"\n'
            'endrepeat'
        )

        self.assertIsInstance(statement, Repeat)

    def test_while_statement(self):
        statement = self.first_statement(
            'while x < 10\n'
            '    print x\n'
            'endwhile'
        )

        self.assertIsInstance(statement, While)

    def test_function_definition(self):
        statement = self.first_statement(
            'def greet(name)\n'
            '    print name\n'
            'endef'
        )

        self.assertIsInstance(statement, FunctionDef)
        self.assertEqual(statement.name, "greet")
        self.assertEqual(statement.parameters, ["name"])

    def test_right_composition(self):
        statement = self.first_statement(
            'print "B" >> print "A"'
        )

        self.assertIsInstance(statement, Composition)
        self.assertEqual(statement.operator, ">>")

    def test_deferred_composition(self):
        statement = self.first_statement(
            'print "Done" >< print "Working"'
        )

        self.assertIsInstance(statement, Composition)
        self.assertEqual(statement.operator, "><")

    def test_repeat_composition(self):
        statement = self.first_statement(
            'print "Hello" >> repeat 3'
        )

        self.assertIsInstance(statement, Composition)
        self.assertEqual(statement.operator, ">>")

    def test_repeat_with_message_composition(self):
        statement = self.first_statement(
            'print "Done" >< repeat "Working..." 3'
        )

        self.assertIsInstance(statement, Composition)
        self.assertEqual(statement.operator, "><")

    def test_append_redirection(self):
        statement = self.first_statement(
            'print "Hello" > output.txt'
        )

        self.assertIsInstance(statement, AppendRedirection)

    def test_parenthesised_expression(self):
        statement = self.first_statement(
            'print (2 + 3) * 4'
        )

        self.assertIsInstance(statement, Print)

    def test_invalid_syntax(self):
        with self.assertRaises(ParserError):
            self.parse("if x > 5\nprint x")

    def test_missing_assignment_value(self):
        with self.assertRaises(ParserError):
            self.parse("x =")


if __name__ == "__main__":
    unittest.main()
