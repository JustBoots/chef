import decimal
import fractions
import operator

from runtime.errors import RuntimeTypeError


BINARY_OPERATORS = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "//": operator.floordiv,
    "%": operator.mod,
    "**": operator.pow,
    "&": operator.and_,
    "|": operator.or_,
    "^": operator.xor,
    "<<": operator.lshift,
    ">>": operator.rshift,
}

COMPARISON_OPERATORS = {
    "==": operator.eq,
    "!=": operator.ne,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
    "in": lambda left, right: left in right,
    "not in": lambda left, right: left not in right,
    "is": operator.is_,
    "is not": operator.is_not,
}


def _is_numeric(value):
    return isinstance(value, (int, float, complex, decimal.Decimal, fractions.Fraction)) and not isinstance(value, bool)


def _as_decimal(value):
    if isinstance(value, fractions.Fraction):
        return decimal.Decimal(value.numerator) / decimal.Decimal(value.denominator)
    if isinstance(value, float):
        raise RuntimeTypeError("Decimal and float cannot be mixed implicitly; convert explicitly to Decimal or float.")
    if isinstance(value, complex):
        raise RuntimeTypeError("Decimal and complex numbers cannot be mixed.")
    return decimal.Decimal(value)


def promote_numeric(left, right):
    if not (_is_numeric(left) and _is_numeric(right)):
        return left, right

    if isinstance(left, decimal.Decimal) or isinstance(right, decimal.Decimal):
        if isinstance(left, complex) or isinstance(right, complex):
            raise RuntimeTypeError("Decimal and complex numbers cannot be mixed.")
        return _as_decimal(left), _as_decimal(right)

    if isinstance(left, complex) or isinstance(right, complex):
        return complex(left), complex(right)

    if isinstance(left, float) or isinstance(right, float):
        return float(left), float(right)

    if isinstance(left, fractions.Fraction) or isinstance(right, fractions.Fraction):
        return fractions.Fraction(left), fractions.Fraction(right)

    return left, right


def apply_binary(operator_symbol, left, right):
    function = BINARY_OPERATORS.get(operator_symbol)
    if function is None:
        raise RuntimeTypeError(f"Unsupported binary operator: {operator_symbol!r}.")
    try:
        if operator_symbol in ("+", "-", "*", "/", "//", "%", "**"):
            left, right = promote_numeric(left, right)
        return function(left, right)
    except RuntimeTypeError:
        raise
    except (TypeError, ValueError, ArithmeticError, OverflowError, decimal.DecimalException) as error:
        raise RuntimeTypeError(str(error)) from error


def compare(operator_symbol, left, right):
    function = COMPARISON_OPERATORS.get(operator_symbol)
    if function is None:
        raise RuntimeTypeError(f"Unsupported comparison operator: {operator_symbol!r}.")
    try:
        if operator_symbol not in ("in", "not in", "is", "is not"):
            left, right = promote_numeric(left, right)
        return function(left, right)
    except RuntimeTypeError:
        raise
    except (TypeError, ValueError, ArithmeticError, decimal.DecimalException) as error:
        raise RuntimeTypeError(str(error)) from error


def apply_unary(operator_symbol, value):
    functions = {"+": operator.pos, "-": operator.neg, "not": operator.not_}
    function = functions.get(operator_symbol)
    if function is None:
        raise RuntimeTypeError(f"Unsupported unary operator: {operator_symbol!r}.")
    try:
        return function(value)
    except (TypeError, ValueError, ArithmeticError) as error:
        raise RuntimeTypeError(str(error)) from error
