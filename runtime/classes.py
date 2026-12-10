class MethodKind:
    def __init__(self, function, kind):
        self.function = function
        self.kind = kind


class PropertySpec:
    def __init__(self, getter=None, setter=None):
        self.getter = getter
        self.setter = setter


class ChefInstance:
    def __init__(self, chef_class, type_bindings=None):
        object.__setattr__(self, "_chef_class", chef_class)
        object.__setattr__(self, "_attributes", {})
        object.__setattr__(self, "_type_bindings", dict(type_bindings or {}))

    def __getattr__(self, name):
        if name in self._attributes:
            return self._attributes[name]
        descriptor = self._chef_class.find_member(name)
        if isinstance(descriptor, PropertySpec):
            if descriptor.getter is None:
                raise AttributeError(f"Property '{name}' is not readable")
            return self._chef_class.interpreter.call_method(self, descriptor.getter, (), {})
        if isinstance(descriptor, MethodKind):
            if descriptor.kind == "staticmethod":
                return lambda *args, **kwargs: self._chef_class.interpreter.invoke_function(descriptor.function, args, kwargs, descriptor.function.closure, getattr(descriptor.function, "_chef_defaults", {}))
            if descriptor.kind == "classmethod":
                return lambda *args, **kwargs: self._chef_class.interpreter.call_class_method(self._chef_class, descriptor.function, args, kwargs)
            descriptor = descriptor.function
        if descriptor is not None:
            return lambda *args, **kwargs: self._chef_class.interpreter.call_method(self, descriptor, args, kwargs)
        raise AttributeError(f"'{self._chef_class.name}' object has no attribute '{name}'")

    def __setattr__(self, name, value):
        descriptor = self._chef_class.find_member(name)
        if isinstance(descriptor, PropertySpec):
            if descriptor.setter is None:
                raise AttributeError(f"Property '{name}' has no setter")
            self._chef_class.interpreter.call_method(self, descriptor.setter, (value,), {})
            return
        self._attributes[name] = value

    def _operator(self, name, other=None):
        method = self._chef_class.find_method(name)
        if method is None:
            return NotImplemented
        args = () if other is None else (other,)
        return self._chef_class.interpreter.call_method(self, method, args, {})

    def __iter__(self):
        result = self._operator("__iter__")
        if result is NotImplemented:
            raise TypeError(f"'{self._chef_class.name}' object is not iterable")
        return result

    def __next__(self):
        result = self._operator("__next__")
        if result is NotImplemented:
            raise TypeError(f"'{self._chef_class.name}' object is not an iterator")
        return result

    def __aiter__(self):
        result = self._operator("__aiter__")
        if result is NotImplemented:
            if self._chef_class.find_method("__anext__") is None:
                raise TypeError(f"'{self._chef_class.name}' object is not an async iterable")
            return self
        return result

    async def __anext__(self):
        result = self._operator("__anext__")
        if result is NotImplemented:
            raise TypeError(f"'{self._chef_class.name}' object is not an async iterator")
        if hasattr(result, "__await__"):
            return await result
        return result

    async def __aenter__(self):
        result = self._operator("__aenter__")
        if result is NotImplemented:
            raise TypeError(f"'{self._chef_class.name}' object is not an async context manager")
        if hasattr(result, "__await__"):
            return await result
        return result

    async def __aexit__(self, exc_type, exc, tb):
        method = self._chef_class.find_method("__aexit__")
        if method is None:
            raise TypeError(f"'{self._chef_class.name}' object is not an async context manager")
        result = self._chef_class.interpreter.call_method(self, method, (exc_type, exc, tb), {})
        if hasattr(result, "__await__"):
            return await result
        return result

    def __repr__(self):
        return f"<{self._chef_class.name} instance>"


class ChefClass:
    def __init__(self, name, methods, interpreter, parent=None, parents=None, type_parameters=None, interfaces=None):
        self.name = name
        self.type_parameters = tuple(type_parameters or ())
        self.type_variables = {}
        self.methods = dict(methods)
        self.interpreter = interpreter
        self.parents = list(parents if parents is not None else ([parent] if parent else []))
        self.parent = self.parents[0] if self.parents else None
        self.interfaces = list(interfaces or ())
        self.mro = self._calculate_mro()
        self.abstract_methods = set()
        for base in self.parents:
            self.abstract_methods.update(base.abstract_methods)
        for method_name, member in self.methods.items():
            if isinstance(member, MethodKind) and member.kind == "abstract":
                self.abstract_methods.add(method_name)
            elif method_name in self.abstract_methods and member is not None:
                self.abstract_methods.discard(method_name)

    def _calculate_mro(self):
        if not self.parents:
            return [self]
        sequences = [list(parent.mro) for parent in self.parents] + [list(self.parents)]
        result = [self]
        while any(sequences):
            sequences = [sequence for sequence in sequences if sequence]
            candidate = None
            for sequence in sequences:
                head = sequence[0]
                if not any(head in other[1:] for other in sequences):
                    candidate = head
                    break
            if candidate is None:
                raise TypeError(f"Cannot create a consistent method resolution order for '{self.name}'")
            result.append(candidate)
            for sequence in sequences:
                if sequence and sequence[0] is candidate:
                    sequence.pop(0)
        return result

    def find_member(self, name, start_after=None):
        start = 0
        if start_after is not None:
            try:
                start = self.mro.index(start_after) + 1
            except ValueError:
                start = 1
        for cls in self.mro[start:]:
            if name in cls.methods:
                return cls.methods[name]
        return None

    def find_method(self, name, start_after=None):
        member = self.find_member(name, start_after)
        if isinstance(member, MethodKind):
            return member.function
        if isinstance(member, PropertySpec):
            return member.getter
        return member

    def instantiate(self, args, kwargs, type_bindings=None):
        if self.abstract_methods:
            missing = ", ".join(sorted(self.abstract_methods))
            raise TypeError(f"Cannot instantiate abstract class '{self.name}'; missing: {missing}")
        instance = ChefInstance(self, type_bindings)
        initializer = self.find_method("init") or self.find_method("__init__")
        if initializer is not None:
            self.interpreter.call_method(instance, initializer, args, kwargs)
        elif args or kwargs:
            raise TypeError(f"{self.name}() takes no arguments")
        return instance

    def __call__(self, *args, **kwargs):
        if self.type_parameters:
            raise TypeError(f"Generic class '{self.name}' requires type arguments, e.g. {self.name}[int].")
        return self.instantiate(args, kwargs)

    def __getitem__(self, arguments):
        from runtime.generics import GenericClassAlias
        if not self.type_parameters:
            raise TypeError(f"Class '{self.name}' is not generic.")
        if not isinstance(arguments, tuple):
            arguments = (arguments,)
        return GenericClassAlias(self, arguments)

    def __repr__(self):
        return f"<class '{self.name}'>"


class ChefSuper:
    def __init__(self, instance, owner):
        self.instance = instance
        self.owner = owner

    def __getattr__(self, name):
        method = self.instance._chef_class.find_method(name, start_after=self.owner)
        if method is None:
            raise AttributeError(f"No next method '{name}' exists")
        return lambda *args, **kwargs: self.instance._chef_class.interpreter.call_method(self.instance, method, args, kwargs)
