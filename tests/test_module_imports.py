import tempfile
import unittest
from pathlib import Path

from environment import Environment
from interpreter import ChefInterpreter


class NamespacedModuleImportTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_directory.name)
        self.output = []
        self.interpreter = ChefInterpreter(
            environment=Environment(),
            output=self.output.append,
            base_directory=self.root,
        )

    def tearDown(self):
        self.interpreter.plugin_manager.unload_all()
        self.temp_directory.cleanup()

    def execute(self, source, filename=None):
        return self.interpreter.execute_source(
            source,
            str(filename) if filename else None,
        )

    def test_aliased_module_has_isolated_namespace(self):
        (self.root / "maths.chef").write_text(
            'answer = 42\n_private_value = "hidden"\n'
            'def double(value)\n'
            '    return value * 2\n'
            'endef\n',
            encoding="utf-8",
        )
        self.execute(
            'import "maths" as maths\n'
            'print maths.answer\n'
            'print maths.double(21)'
        )
        self.assertEqual(self.output, ["42", "42"])
        self.assertFalse(self.interpreter.environment.contains("answer"))
        with self.assertRaises(Exception):
            self.execute('print maths._private_value')

    def test_package_initializer_and_dotted_submodule(self):
        package = self.root / "tools"
        package.mkdir()
        (package / "__init__.chef").write_text('name = "tools"', encoding="utf-8")
        (package / "text.chef").write_text('kind = "text-tools"', encoding="utf-8")
        self.execute(
            'import "tools" as tools\n'
            'import "tools.text" as text_tools\n'
            'print tools.name\n'
            'print text_tools.kind'
        )
        self.assertEqual(self.output, ["tools", "text-tools"])

    def test_circular_imports_expose_partial_module_then_finish(self):
        (self.root / "first.chef").write_text(
            'import "second" as second\nfirst_value = 1',
            encoding="utf-8",
        )
        (self.root / "second.chef").write_text(
            'import "first" as first\nsecond_value = 2',
            encoding="utf-8",
        )
        self.execute(
            'import "first" as first\n'
            'print first.first_value\n'
            'print first.second.second_value'
        )
        self.assertEqual(self.output, ["1", "2"])

    def test_legacy_import_remains_flat(self):
        (self.root / "legacy.chef").write_text('legacy_value = 99', encoding="utf-8")
        self.execute('import "legacy"')
        self.assertEqual(self.interpreter.environment.get("legacy_value"), 99)


if __name__ == "__main__":
    unittest.main()
