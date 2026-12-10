import collections.abc
import typing


_TYPE_ALIASES = {
    "List": list,
    "Dict": dict,
    "Set": set,
    "FrozenSet": frozenset,
    "Tuple": tuple,
    "Sequence": collections.abc.Sequence,
    "Mapping": collections.abc.Mapping,
    "Iterable": collections.abc.Iterable,
    "Iterator": collections.abc.Iterator,
    "Callable": collections.abc.Callable,
}


def type_namespace():
    namespace = dict(_TYPE_ALIASES)
    namespace.update({
        "Optional": typing.Optional,
        "Union": typing.Union,
        "Any": typing.Any,
        "Never": typing.NoReturn,
        "NoReturn": typing.NoReturn,
        "TypeVar": typing.TypeVar,
        "Literal": typing.Literal,
        "Final": typing.Final,
        "ClassVar": typing.ClassVar,
    })
    return namespace


def _matches(value, expected, bindings):
    if isinstance(expected, GenericClassAlias):
        if getattr(value, "_chef_class", None) is not expected.chef_class:
            return False
        expected_bindings = dict(zip(
            (expected.chef_class.type_variables[name] for name in expected.chef_class.type_parameters),
            expected.arguments,
        ))
        actual_bindings = getattr(value, "_type_bindings", {})
        return all(actual_bindings.get(key) == item for key, item in expected_bindings.items())
    if expected is typing.Any or expected is object:
        return True
    if expected is typing.NoReturn:
        return False
    if isinstance(expected, typing.TypeVar):
        if expected.__constraints__:
            if not any(_matches(value, option, bindings) for option in expected.__constraints__):
                return False
        elif expected.__bound__ is not None and not _matches(value, expected.__bound__, bindings):
            return False
        previous = bindings.get(expected)
        if previous is None:
            bindings[expected] = type(value)
            return True
        return isinstance(value, previous)

    origin = typing.get_origin(expected)
    arguments = typing.get_args(expected)

    if origin in (typing.Union, getattr(__import__("types"), "UnionType", object)):
        return any(_matches(value, option, bindings.copy()) for option in arguments)

    if origin is typing.Literal:
        return value in arguments

    if origin is not None:
        try:
            if not isinstance(value, origin):
                return False
        except TypeError:
            return False
        if not arguments:
            return True
        if origin is tuple:
            if len(arguments) == 2 and arguments[1] is Ellipsis:
                return all(_matches(item, arguments[0], bindings) for item in value)
            return len(value) == len(arguments) and all(
                _matches(item, item_type, bindings)
                for item, item_type in zip(value, arguments)
            )
        if origin in (dict,):
            key_type, value_type = arguments
            return all(
                _matches(key, key_type, bindings) and _matches(item, value_type, bindings)
                for key, item in value.items()
            )
        if origin in (list, set, frozenset) or origin in collections.abc.Iterable or origin in collections.abc.Sequence:
            return all(_matches(item, arguments[0], bindings) for item in value)
        if origin in (collections.abc.Mapping,):
            key_type, value_type = arguments
            return all(
                _matches(key, key_type, bindings) and _matches(item, value_type, bindings)
                for key, item in value.items()
            )
        return True

    if isinstance(expected, type):
        return isinstance(value, expected)
    return True


def matches_type(value, expected, bindings=None):
    return _matches(value, expected, dict(bindings or {}))


def describe_type(expected):
    if expected is typing.Any:
        return "Any"
    origin = typing.get_origin(expected)
    arguments = typing.get_args(expected)
    if origin is not None:
        name = getattr(origin, "__name__", str(origin))
        if arguments:
            return f"{name}[{', '.join(describe_type(item) for item in arguments)}]"
        return name
    if isinstance(expected, typing.TypeVar):
        return expected.__name__
    return getattr(expected, "__name__", str(expected))


class GenericClassAlias:
    def __init__(self, chef_class, arguments):
        self.chef_class = chef_class
        self.arguments = tuple(arguments)
        if len(self.arguments) != len(chef_class.type_parameters):
            raise TypeError(
                f"Generic class '{chef_class.name}' expects {len(chef_class.type_parameters)} type argument(s), got {len(self.arguments)}."
            )

    def __call__(self, *args, **kwargs):
        bindings = {
            self.chef_class.type_variables[name]: item
            for name, item in zip(self.chef_class.type_parameters, self.arguments)
        }
        return self.chef_class.instantiate(args, kwargs, bindings)

    def __repr__(self):
        return f"{self.chef_class.name}[{', '.join(describe_type(item) for item in self.arguments)}]"
