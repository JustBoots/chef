
import importlib.util
import sys
import hashlib

from pathlib import Path
from types import ModuleType


class PluginError(Exception):
    pass


class PluginManager:
    def __init__(self, plugin_directory):
        self.plugin_directory = Path(plugin_directory).resolve()
        self.plugins = {}

    def validate_name(self, name):
        if not isinstance(name, str) or not name:
            raise PluginError("Plugin name cannot be empty.")

        if not name.isidentifier():
            raise PluginError(
                f"Invalid plugin name: {name!r}."
            )

        return name

    def resolve_path(self, name):
        name = self.validate_name(name)

        path = (
            self.plugin_directory / f"{name}.py"
        ).resolve()

        try:
            path.relative_to(self.plugin_directory)
        except ValueError:
            raise PluginError(
                "Plugin path is outside the plugin directory."
            )

        if not path.is_file():
            raise PluginError(
                f"Plugin '{name}' does not exist."
            )

        return path

    def module_identifier(self, name, path):
        digest = hashlib.sha256(
            str(path).encode("utf-8")
        ).hexdigest()[:12]

        return f"chef_plugin_{name}_{digest}"

    
    def load(self, name, reload=False):
        name = self.validate_name(name)

        if name in self.plugins and not reload:
            return self.plugins[name]

        path = self.resolve_path(name)
        module_name = self.module_identifier(name, path)

        previous = self.plugins.get(name)

        module = ModuleType(module_name)
        module.__file__ = str(path)
        module.__package__ = ""

        sys.modules[module_name] = module

        try:
            source = path.read_bytes()
            code = compile(source, str(path), "exec")
            exec(code, module.__dict__)

        except Exception as error:
            sys.modules.pop(module_name, None)

            raise PluginError(
                f"Failed to load plugin '{name}': {error}"
            ) from error

        if previous is not None:
            previous_module_name = previous.__name__

            if previous_module_name != module_name:
                sys.modules.pop(previous_module_name, None)

        self.plugins[name] = module

        return module

    def get(self, name):
        name = self.validate_name(name)

        if name not in self.plugins:
            return self.load(name)

        return self.plugins[name]

    def unload(self, name):
        name = self.validate_name(name)

        module = self.plugins.pop(name, None)

        if module is None:
            return False

        sys.modules.pop(module.__name__, None)

        return True

    def reload(self, name):
        return self.load(name, reload=True)

    def unload_all(self):
        for name in list(self.plugins):
            self.unload(name)

    def list_plugins(self):
        if not self.plugin_directory.exists():
            return []

        return sorted(
            path.stem
            for path in self.plugin_directory.glob("*.py")
            if path.name != "__init__.py"
        )

    def loaded_plugins(self):
        return sorted(self.plugins.keys())

    def has(self, name):
        return name in self.plugins

    def get_attribute(self, plugin_name, attribute):
        module = self.get(plugin_name)

        if not isinstance(attribute, str):
            raise PluginError("Invalid plugin attribute.")

        if attribute.startswith("_"):
            raise PluginError(
                "Private plugin attributes cannot be accessed."
            )

        if not hasattr(module, attribute):
            raise PluginError(
                f"Plugin '{plugin_name}' has no attribute '{attribute}'."
            )

        return getattr(module, attribute)

    def call(self, plugin_name, function_name, *args, **kwargs):
        function = self.get_attribute(
            plugin_name,
            function_name,
        )

        if not callable(function):
            raise PluginError(
                f"'{function_name}' is not callable."
            )

        return function(*args, **kwargs)

    def __contains__(self, name):
        return self.has(name)

    def __getitem__(self, name):
        return self.get(name)
