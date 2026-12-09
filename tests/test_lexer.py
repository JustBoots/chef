
import unittest

from lexer import Lexer, LexerError


class TestLexer(unittest.TestCase):

    def tokenize(self, source):
        return Lexer(source).tokenize()

    def token_pairs(self, source):
        return [
            (token.type, token.value)
            for token in self.tokenize(source)
            if token.type not in ("NEWLINE", "EOF")
        ]

    def test_print_statement(self):
        tokens = self.token_pairs('print "Hello, Chef!"')

        self.assertEqual(
            tokens,
            [
                ("KEYWORD", "print"),
                ("STRING", "Hello, Chef!"),
            ]
        )

    def test_integer_and_float(self):
        tokens = self.token_pairs("x = 10 + 2.5")

        self.assertEqual(
            tokens,
            [
                ("IDENTIFIER", "x"),
                ("OPERATOR", "="),
                ("INTEGER", 10),
                ("OPERATOR", "+"),
                ("FLOAT", 2.5),
            ]
        )

    def test_boolean_values(self):
        tokens = self.token_pairs("true false")

        self.assertEqual(
            tokens,
            [
                ("BOOLEAN", True),
                ("BOOLEAN", False),
            ]
        )

    def test_null_value(self):
        tokens = self.token_pairs("null")

        self.assertEqual(
            tokens,
            [
                ("NULL", None),
            ]
        )

    def test_composition_operators(self):
        tokens = self.token_pairs(">> >< >")

        self.assertEqual(
            tokens,
            [
                ("OPERATOR", ">>"),
                ("OPERATOR", "><"),
                ("OPERATOR", ">"),
            ]
        )

    def test_comparison_operators(self):
        tokens = self.token_pairs("== != <= >=")

        self.assertEqual(
            tokens,
            [
                ("OPERATOR", "=="),
                ("OPERATOR", "!="),
                ("OPERATOR", "<="),
                ("OPERATOR", ">="),
            ]
        )

    def test_assignment_operators(self):
        tokens = self.token_pairs("+= -= *= /=")

        self.assertEqual(
            tokens,
            [
                ("OPERATOR", "+="),
                ("OPERATOR", "-="),
                ("OPERATOR", "*="),
                ("OPERATOR", "/="),
            ]
        )

    def test_string_with_spaces(self):
        tokens = self.token_pairs('print "Hello there, world!"')

        self.assertEqual(
            tokens[1],
            ("STRING", "Hello there, world!")
        )

    def test_string_escape_sequences(self):
        tokens = self.token_pairs(r'print "Hello\nWorld"')

        self.assertEqual(
            tokens[1],
            ("STRING", "Hello\nWorld")
        )

    def test_identifiers(self):
        tokens = self.token_pairs(
            "player player_name _private variable123"
        )

        self.assertEqual(
            tokens,
            [
                ("IDENTIFIER", "player"),
                ("IDENTIFIER", "player_name"),
                ("IDENTIFIER", "_private"),
                ("IDENTIFIER", "variable123"),
            ]
        )

    def test_arithmetic_operators(self):
        tokens = self.token_pairs("+ - * / // ** %")

        self.assertEqual(
            tokens,
            [
                ("OPERATOR", "+"),
                ("OPERATOR", "-"),
                ("OPERATOR", "*"),
                ("OPERATOR", "/"),
                ("OPERATOR", "//"),
                ("OPERATOR", "**"),
                ("OPERATOR", "%"),
            ]
        )


    def test_punctuation(self):
        tokens = self.token_pairs("(a, b):")

        self.assertEqual(
            tokens,
            [
                ("LPAREN", "("),
                ("IDENTIFIER", "a"),
                ("COMMA", ","),
                ("IDENTIFIER", "b"),
                ("RPAREN", ")"),
                ("COLON", ":"),
            ]
        )


    def test_comments_are_ignored(self):
        tokens = self.token_pairs(
            'print "Hello" # This is a comment'
        )

        self.assertEqual(
            tokens,
            [
                ("KEYWORD", "print"),
                ("STRING", "Hello"),
            ]
        )

    def test_multiple_lines(self):
        tokens = self.tokenize(
            'print "First"\nprint "Second"'
        )

        newlines = [
            token for token in tokens
            if token.type == "NEWLINE"
        ]

        self.assertEqual(len(newlines), 1)

    def test_line_numbers(self):
        tokens = self.tokenize(
            'print "First"\nprint "Second"'
        )

        second_print = next(
            token for token in tokens
            if token.type == "KEYWORD"
            and token.value == "print"
            and token.line == 2
        )

        self.assertEqual(second_print.line, 2)

    def test_eof_token(self):
        tokens = self.tokenize('print "Hello"')

        self.assertEqual(tokens[-1].type, "EOF")

    def test_empty_source(self):
        tokens = self.tokenize("")

        self.assertEqual(
            [token.type for token in tokens],
            ["EOF"]
        )


if __name__ == "__main__":
    unittest.main()
