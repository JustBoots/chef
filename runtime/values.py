from dataclasses import dataclass
from typing import Generic, TypeVar


T = TypeVar("T")
E = TypeVar("E")


@dataclass(frozen=True)
class Option(Generic[T]):
    _value: T | None = None
    _has_value: bool = False

    @classmethod
    def some(cls, value):
        return cls(value, True)

    @classmethod
    def none(cls):
        return cls()

    @property
    def is_some(self):
        return self._has_value

    @property
    def is_none(self):
        return not self._has_value

    @property
    def value(self):
        if not self._has_value:
            raise ValueError("Cannot read the value of None.")
        return self._value

    def unwrap_or(self, default):
        return self._value if self._has_value else default

    def map(self, function):
        if not self._has_value:
            return Option.none()
        return Option.some(function(self._value))

    def __bool__(self):
        return self._has_value


@dataclass(frozen=True)
class Result(Generic[T, E]):
    _value: object = None
    _error: object = None
    _is_ok: bool = True

    @classmethod
    def ok(cls, value):
        return cls(_value=value, _is_ok=True)

    @classmethod
    def err(cls, error):
        return cls(_error=error, _is_ok=False)

    @property
    def is_ok(self):
        return self._is_ok

    @property
    def is_err(self):
        return not self._is_ok

    @property
    def value(self):
        if not self._is_ok:
            raise ValueError("Cannot read the value of an error result.")
        return self._value

    @property
    def error(self):
        if self._is_ok:
            raise ValueError("Cannot read the error of a successful result.")
        return self._error

    def unwrap_or(self, default):
        return self._value if self._is_ok else default

    def map(self, function):
        if not self._is_ok:
            return Result.err(self._error)
        try:
            return Result.ok(function(self._value))
        except Exception as error:
            return Result.err(error)

    def __bool__(self):
        return self._is_ok
