
import tempfile
import unittest

from pathlib import Path

from interpreter import ChefInterpreter, ChefError
from environment import Environment
from plugins import PluginManager, PluginError


class PluginTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp_directory.name)
        self.plugin_directory = self.directory / "ChefPlugins"
        self.plugin_directory.mkdir()

        self.output = []

        self.interpreter = ChefInterpreter(
            environment=Environment(),
            output=self.output.append,
            plugin_directory=self.plugin_directory,
            base_directory=self.directory,
        )

    def tearDown(self):
        self.interpreter.plugin_manager.unload_all()
        self.temp_directory.cleanup()

    def create_plugin(self, name, source):
        path = self.plugin_directory / f"{name}.py"
        path.write_text(source, encoding="utf-8")
        return path

    def execute(self, source, filename=None):
        return self.interpreter.execute_source(
            source,
            str(filename) if filename else None,
        )

    def test_import_plugin(self):
        self.create_plugin(
            "math_tools",
            "def square(value):\n"
            "    return value * value\n",
        )

        self.execute('import plugin "math_tools"')

        self.assertTrue(
            self.interpreter.environment.has_plugin("math_tools")
        )

    def test_call_plugin_function(self):
        self.create_plugin(
            "math_tools",
            "def square(value):\n"
            "    return value * value\n",
        )

        self.execute('import plugin "math_tools"')
        self.execute('print math_tools.square(5)')

        self.assertEqual(self.output, ["25"])

    def test_multiple_plugin_functions(self):
        self.create_plugin(
            "math_tools",
            "def add(a, b):\n"
            "    return a + b\n"
            "\n"
            "def multiply(a, b):\n"
            "    return a * b\n",
        )

        self.execute('import plugin "math_tools"')
        self.execute('print math_tools.add(10, 20)')
        self.execute('print math_tools.multiply(5, 6)')

        self.assertEqual(
            self.output,
            ["30", "30"],
        )

    def test_plugin_is_cached(self):
        self.create_plugin(
            "math_tools",
            "value = 42\n",
        )

        self.execute('import plugin "math_tools"')

        first = self.interpreter.environment.get_plugin(
            "math_tools"
        )

        self.execute('import plugin "math_tools"')

        second = self.interpreter.environment.get_plugin(
            "math_tools"
        )

        self.assertIs(first, second)

    def test_missing_plugin(self):
        with self.assertRaises(ChefError):
            self.execute('import plugin "missing"')

    def test_private_plugin_attribute(self):
        self.create_plugin(
            "math_tools",
            "def _secret():\n"
            "    return 42\n",
        )

        self.execute('import plugin "math_tools"')

        with self.assertRaises(ChefError):
            self.execute('print math_tools._secret()')

    def test_missing_plugin_attribute(self):
        self.create_plugin(
            "math_tools",
            "def square(value):\n"
            "    return value * value\n",
        )

        self.execute('import plugin "math_tools"')

        with self.assertRaises(ChefError):
            self.execute('print math_tools.missing()')

    def test_plugin_can_be_loaded_next_to_executing_script(self):
        script_directory = self.directory / "separate_project" / "scripts"
        plugin_directory = script_directory / "ChefPlugins"
        plugin_directory.mkdir(parents=True)

        (plugin_directory / "local_tools.py").write_text(
            "def triple(value):\\n"
            "    return value * 3\\n",
            encoding="utf-8",
        )

        script = script_directory / "main.chef"
        script.write_text("", encoding="utf-8")

        self.execute(
            'import plugin "local_tools"\\n'
            'print local_tools.triple(7)',
            script,
        )

        self.assertEqual(self.output, ["21"])

    def test_script_local_plugin_can_import_sibling_module(self):
        script_directory = self.directory / "separate_project" / "scripts"
        plugin_directory = script_directory / "ChefPlugins"
        plugin_directory.mkdir(parents=True)

        (plugin_directory / "helper.py").write_text(
            "VALUE = 42\\n",
            encoding="utf-8",
        )
        (plugin_directory / "local_tools.py").write_text(
            "from helper import VALUE\\n"
            "def get_value():\\n"
            "    return VALUE\\n",
            encoding="utf-8",
        )

        script = script_directory / "main.chef"
        script.write_text("", encoding="utf-8")

        self.execute(
            'import plugin "local_tools"\\n'
            'print local_tools.get_value()',
            script,
        )

        self.assertEqual(self.output, ["42"])

    def test_plugin_manager_unload(self):
        self.create_plugin(
            "math_tools",
            "value = 42\n",
        )

        manager = self.interpreter.plugin_manager

        manager.load("math_tools")

        self.assertTrue(manager.has("math_tools"))
        self.assertTrue(manager.unload("math_tools"))
        self.assertFalse(manager.has("math_tools"))

    def test_plugin_manager_reload(self):
        path = self.create_plugin(
            "math_tools",
            "value = 10\n",
        )

        manager = self.interpreter.plugin_manager

        first = manager.load("math_tools")

        path.write_text(
            "value = 20\n",
            encoding="utf-8",
        )

        second = manager.reload("math_tools")

        self.assertIsNot(first, second)
        self.assertEqual(second.value, 20)


if __name__ == "__main__":
    unittest.main()
