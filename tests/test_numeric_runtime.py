import decimal
import fractions
import unittest

from interpreter import ChefInterpreter, ChefError
from runtime.errors import RuntimeTypeError
from runtime.operators import apply_binary, compare, promote_numeric


class NumericRuntimeTests(unittest.TestCase):
    def test_integer_float_promotes_to_float(self):
        result = apply_binary("+", 2, 0.5)
        self.assertEqual(result, 2.5)
        self.assertIsInstance(result, float)

    def test_integer_fraction_promotes_to_fraction(self):
        result = apply_binary("+", 1, fractions.Fraction(1, 3))
        self.assertEqual(result, fractions.Fraction(4, 3))
        self.assertIsInstance(result, fractions.Fraction)

    def test_fraction_float_promotes_to_float(self):
        result = apply_binary("+", fractions.Fraction(1, 3), 0.5)
        self.assertIsInstance(result, float)
        self.assertAlmostEqual(result, 5 / 6)

    def test_integer_decimal_promotes_to_decimal(self):
        result = apply_binary("+", 1, decimal.Decimal("0.1"))
        self.assertEqual(result, decimal.Decimal("1.1"))
        self.assertIsInstance(result, decimal.Decimal)

    def test_fraction_decimal_promotes_to_decimal(self):
        result = apply_binary("+", fractions.Fraction(1, 2), decimal.Decimal("0.1"))
        self.assertEqual(result, decimal.Decimal("0.6"))

    def test_decimal_float_requires_explicit_conversion(self):
        with self.assertRaises(RuntimeTypeError):
            apply_binary("+", decimal.Decimal("0.1"), 0.2)

    def test_decimal_complex_is_rejected(self):
        with self.assertRaises(RuntimeTypeError):
            apply_binary("+", decimal.Decimal("1"), 2j)

    def test_complex_promotes_integer(self):
        result = apply_binary("+", 2, 3j)
        self.assertEqual(result, 2 + 3j)
        self.assertIsInstance(result, complex)

    def test_exact_fraction_division(self):
        result = apply_binary("/", fractions.Fraction(1, 3), 2)
        self.assertEqual(result, fractions.Fraction(1, 6))

    def test_numeric_comparison_promotion(self):
        self.assertTrue(compare("<", fractions.Fraction(1, 3), 0.5))
        self.assertTrue(compare("==", 1, decimal.Decimal("1")))

    def test_division_by_zero_has_runtime_error(self):
        with self.assertRaises(RuntimeTypeError):
            apply_binary("/", 1, 0)

    def test_interpreter_uses_numeric_runtime(self):
        output = []
        interpreter = ChefInterpreter(output=output.append)
        interpreter.execute_source(
            'print type_of(1 + 0.5)\n'
            'print type_of(1 + Fraction(1, 3))\n'
            'print type_of(1 + Decimal("0.1"))\n'
            'print Fraction(1, 3) + Fraction(1, 6)'
        )
        self.assertEqual(output, ["float", "Fraction", "Decimal", "1/2"])

    def test_interpreter_reports_mixed_decimal_float(self):
        interpreter = ChefInterpreter(output=lambda value: None)
        with self.assertRaises(ChefError):
            interpreter.execute_source('print Decimal("0.1") + 0.2')


if __name__ == "__main__":
    unittest.main()
