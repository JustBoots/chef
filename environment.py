
class EnvironmentError(Exception):
    pass


class Environment:
    def __init__(self, parent=None, name="global"):
        self.parent = parent
        self.name = name
        self.values = {}
        self.functions = {}
        self.plugins = {}

    def contains_local(self, name):
        return name in self.values

    def contains(self, name):
        if name in self.values:
            return True

        if self.parent is not None:
            return self.parent.contains(name)

        return False

    def get(self, name):
        if name in self.values:
            return self.values[name]

        if self.parent is not None:
            return self.parent.get(name)

        raise EnvironmentError(
            f"Variable '{name}' is not defined."
        )

    def get_or(self, name, default=None):
        try:
            return self.get(name)
        except EnvironmentError:
            return default

    def declare(self, name, value):
        if not isinstance(name, str) or not name.isidentifier():
            raise EnvironmentError(
                f"Invalid variable name: {name!r}."
            )

        if name in self.values:
            raise EnvironmentError(
                f"Variable '{name}' is already declared in this scope."
            )

        self.values[name] = value
        return value

    def assign(self, name, value):
        if not isinstance(name, str) or not name.isidentifier():
            raise EnvironmentError(
                f"Invalid variable name: {name!r}."
            )

        self.values[name] = value
        return value

    def set(self, name, value):
        if name in self.values:
            self.values[name] = value
            return value

        if self.parent is not None and self.parent.contains(name):
            return self.parent.set(name, value)

        raise EnvironmentError(
            f"Cannot set '{name}': variable does not exist."
        )

    def delete(self, name, local_only=False):
        if name in self.values:
            del self.values[name]
            return True

        if not local_only and self.parent is not None:
            return self.parent.delete(name)

        return False

    def define_function(self, name, function):
        if not isinstance(name, str) or not name.isidentifier():
            raise EnvironmentError(
                f"Invalid function name: {name!r}."
            )

        self.functions[name] = function
        return function

    def get_function(self, name):
        if name in self.functions:
            return self.functions[name]

        if self.parent is not None:
            return self.parent.get_function(name)

        raise EnvironmentError(
            f"Function '{name}' is not defined."
        )

    def has_function(self, name):
        if name in self.functions:
            return True

        if self.parent is not None:
            return self.parent.has_function(name)

        return False

    def define_plugin(self, name, plugin):
        self.plugins[name] = plugin
        return plugin

    def get_plugin(self, name):
        if name in self.plugins:
            return self.plugins[name]

        if self.parent is not None:
            return self.parent.get_plugin(name)

        raise EnvironmentError(
            f"Plugin '{name}' is not loaded."
        )

    def has_plugin(self, name):
        if name in self.plugins:
            return True

        if self.parent is not None:
            return self.parent.has_plugin(name)

        return False

    def child(self, name="scope"):
        return Environment(
            parent=self,
            name=name,
        )

    def snapshot(self, include_parents=False):
        result = {}

        if include_parents and self.parent is not None:
            result.update(self.parent.snapshot(True))

        result.update(self.values)

        return result

    def local_snapshot(self):
        return self.values.copy()

    def clear(self, local_only=True):
        self.values.clear()

        if not local_only and self.parent is not None:
            self.parent.clear(False)

    def __contains__(self, name):
        return self.contains(name)

    def __getitem__(self, name):
        return self.get(name)

    def __setitem__(self, name, value):
        self.assign(name, value)

    def __repr__(self):
        return (
            f"Environment(name={self.name!r}, "
            f"variables={list(self.values.keys())!r})"
        )
