import datetime
import decimal
import fractions
import pathlib
import re
import uuid

from runtime.errors import ConversionError
from runtime.type_registry import TYPE_REGISTRY


def _to_bool(value):
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ("true", "1", "yes", "on"):
            return True
        if normalized in ("false", "0", "no", "off", ""):
            return False
        raise ValueError(f"Cannot convert {value!r} to bool.")
    return bool(value)


def convert(value, target, *, base=10):
    descriptor = (
        TYPE_REGISTRY.get(target)
        if isinstance(target, str)
        else None
    )
    python_type = descriptor.python_type if descriptor else target

    if python_type is object:
        return value
    if python_type is type(None):
        if value is None or (isinstance(value, str) and value.strip().lower() in ("null", "none")):
            return None
        raise ConversionError(f"Cannot convert {value!r} to null.")

    try:
        if python_type is bool:
            return _to_bool(value)
        if python_type is int:
            if isinstance(value, str):
                return int(value.strip(), base)
            return int(value)
        if python_type is float:
            return float(value)
        if python_type is complex:
            return complex(value)
        if python_type is decimal.Decimal:
            return decimal.Decimal(str(value))
        if python_type is fractions.Fraction:
            return fractions.Fraction(value)
        if python_type is str:
            return str(value)
        if python_type is bytes:
            return value.encode() if isinstance(value, str) else bytes(value)
        if python_type is bytearray:
            return bytearray(value.encode() if isinstance(value, str) else value)
        if python_type is memoryview:
            return memoryview(value.encode() if isinstance(value, str) else bytes(value))
        if python_type is pathlib.Path:
            return pathlib.Path(value)
        if python_type is uuid.UUID:
            return uuid.UUID(str(value))
        if python_type is re.Pattern:
            return re.compile(value) if isinstance(value, str) else value
        if python_type is datetime.date:
            if isinstance(value, datetime.datetime):
                return value.date()
            if isinstance(value, str):
                return datetime.date.fromisoformat(value)
        if python_type is datetime.time:
            if isinstance(value, str):
                return datetime.time.fromisoformat(value)
        if python_type is datetime.datetime:
            if isinstance(value, str):
                return datetime.datetime.fromisoformat(value)
        if python_type is datetime.timedelta:
            if isinstance(value, (int, float)):
                return datetime.timedelta(seconds=value)
        if isinstance(value, list):
            return list(value) if not isinstance(value, str) else list(value)
        if python_type is tuple:
            return tuple(value)
        if python_type is set:
            return set(value)
        if python_type is frozenset:
            return frozenset(value)
        if python_type is dict:
            return dict(value)
        if python_type is range:
            if isinstance(value, int):
                return range(value)
            return range(*value)
        if callable(python_type):
            return python_type(value)
    except (TypeError, ValueError, OverflowError, decimal.InvalidOperation) as error:
        name = descriptor.name if descriptor else getattr(python_type, "__name__", str(python_type))
        raise ConversionError(f"Cannot convert {value!r} to {name}: {error}") from error

    raise ConversionError(
        f"Conversion to {getattr(python_type, '__name__', python_type)!s} is not supported."
    )


def can_convert(value, target):
    try:
        convert(value, target)
        return True
    except (ConversionError, TypeError, ValueError):
        return False
