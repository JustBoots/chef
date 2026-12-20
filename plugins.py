import hashlib
import importlib.util
import sys

from pathlib import Path
from types import ModuleType


class PluginError(Exception):
    pass


class PluginManager:
    def __init__(self, plugin_directory):
        self.plugin_directory = Path(plugin_directory).resolve()
        self.plugins = {}
        self._plugin_paths = {}
        self._module_paths = {}
        self._sys_path_references = {}

    def _normalise_target(self, name):
        if not isinstance(name, str) or not name.strip():
            raise PluginError("Plugin name cannot be empty.")

        target = Path(name).expanduser()
        if target.suffix.lower() != ".py":
            target = target.with_suffix(".py")
        return target

    def _is_within(self, path, root):
        try:
            path.relative_to(root)
            return True
        except ValueError:
            return False

    def resolve_path(self, name, search_paths=None):
        target = self._normalise_target(name)
        roots = []
        for root in [*(search_paths or []), self.plugin_directory]:
            resolved = Path(root).expanduser().resolve()
            if resolved not in roots:
                roots.append(resolved)

        if target.is_absolute():
            candidates = [target.resolve()]
        else:
            candidates = [(root / target).resolve() for root in roots]

        for candidate in candidates:
            if not any(self._is_within(candidate, root) for root in roots):
                continue
            if candidate.is_file():
                return candidate

        searched = ", ".join(str(root) for root in roots) or "(no plugin directories)"
        raise PluginError(
            f"Plugin '{name}' does not exist. Searched: {searched}"
        )

    def module_identifier(self, name, path):
        digest = hashlib.sha256(
            str(path).encode("utf-8")
        ).hexdigest()[:12]
        safe_name = Path(name).stem.replace("-", "_")
        return f"chef_plugin_{safe_name}_{digest}"

    def load(self, name, reload=False, search_paths=None):
        path = self.resolve_path(name, search_paths)
        cache_key = str(path)
        public_name = Path(name).stem

        if cache_key in self._module_paths and not reload:
            module = self._module_paths[cache_key]
            self.plugins[public_name] = module
            self._plugin_paths[public_name] = cache_key
            return module

        previous_path = self._plugin_paths.get(public_name)
        previous = self.plugins.get(public_name)
        module_name = self.module_identifier(public_name, path)

        module = ModuleType(module_name)
        module.__file__ = str(path)
        module.__package__ = ""

        plugin_directory = str(path.parent)
        if plugin_directory not in sys.path:
            sys.path.insert(0, plugin_directory)
            self._sys_path_references[plugin_directory] = 1
        else:
            self._sys_path_references[plugin_directory] = (
                self._sys_path_references.get(plugin_directory, 0) + 1
            )

        sys.modules[module_name] = module
        try:
            source = path.read_bytes()
            code = compile(source, str(path), "exec")
            exec(code, module.__dict__)
        except Exception as error:
            sys.modules.pop(module_name, None)
            self._release_sys_path(plugin_directory)
            raise PluginError(
                f"Failed to load plugin '{name}' from '{path}': {error}"
            ) from error

        if previous is not None:
            sys.modules.pop(previous.__name__, None)
            self._module_paths.pop(previous_path, None)
            self._release_sys_path(str(Path(previous.__file__).parent))

        self.plugins[public_name] = module
        self._plugin_paths[public_name] = cache_key
        self._module_paths[cache_key] = module
        return module

    def _release_sys_path(self, directory):
        count = self._sys_path_references.get(directory, 0)
        if count <= 1:
            self._sys_path_references.pop(directory, None)
            try:
                sys.path.remove(directory)
            except ValueError:
                pass
        else:
            self._sys_path_references[directory] = count - 1

    def get(self, name):
        public_name = Path(str(name)).stem
        if public_name not in self.plugins:
            return self.load(name)
        return self.plugins[public_name]

    def unload(self, name):
        public_name = Path(str(name)).stem
        module = self.plugins.pop(public_name, None)
        path = self._plugin_paths.pop(public_name, None)
        if module is None:
            return False

        sys.modules.pop(module.__name__, None)
        if path:
            self._module_paths.pop(path, None)
            self._release_sys_path(str(Path(module.__file__).parent))
        return True

    def reload(self, name, search_paths=None):
        return self.load(name, reload=True, search_paths=search_paths)

    def unload_all(self):
        for name in list(self.plugins):
            self.unload(name)

    def list_plugins(self):
        results = set()
        for root in [self.plugin_directory]:
            if root.exists():
                results.update(
                    path.stem for path in root.glob("*.py")
                    if path.name != "__init__.py"
                )
        return sorted(results)

    def loaded_plugins(self):
        return sorted(self.plugins.keys())

    def has(self, name):
        return Path(str(name)).stem in self.plugins

    def get_attribute(self, plugin_name, attribute):
        module = self.get(plugin_name)
        if not isinstance(attribute, str):
            raise PluginError("Invalid plugin attribute.")
        if attribute.startswith("_"):
            raise PluginError("Private plugin attributes cannot be accessed.")
        if not hasattr(module, attribute):
            raise PluginError(
                f"Plugin '{plugin_name}' has no attribute '{attribute}'."
            )
        return getattr(module, attribute)

    def call(self, plugin_name, function_name, *args, **kwargs):
        function = self.get_attribute(plugin_name, function_name)
        if not callable(function):
            raise PluginError(f"'{function_name}' is not callable.")
        return function(*args, **kwargs)

    def __contains__(self, name):
        return self.has(name)

    def __getitem__(self, name):
        return self.get(name)
