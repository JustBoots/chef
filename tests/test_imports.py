
import tempfile
import unittest

from pathlib import Path

from interpreter import ChefInterpreter, ChefError
from environment import Environment


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp_directory.name)

        self.output = []

        self.interpreter = ChefInterpreter(
            environment=Environment(),
            output=self.output.append,
            base_directory=self.directory,
        )

    def tearDown(self):
        self.temp_directory.cleanup()

    def create_file(self, name, source):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        return path

    def execute(self, source, filename=None):
        return self.interpreter.execute_source(
            source,
            str(filename) if filename else None,
        )

    def test_import_variable(self):
        self.create_file(
            "values.chef",
            'answer = 42',
        )

        self.execute('import "values"')

        self.assertEqual(
            self.interpreter.environment.get("answer"),
            42,
        )

    def test_import_function(self):
        self.create_file(
            "functions.chef",
            'def double(x):\n'
            '    return x * 2\n'
            'endef',
        )

        self.execute('import "functions"')
        self.execute('print double(5)')

        self.assertEqual(self.output, ["10"])

    
    def test_relative_import(self):
        self.create_file(
            "modules/values.chef",
            'answer = 100',
        )

        main = self.create_file(
            "modules/main.chef",
            'import "values"\n'
            'print answer',
        )

        self.execute(
            main.read_text(encoding="utf-8"),
            main,
        )

        self.assertEqual(self.output, ["100"])

    def test_import_only_executes_once(self):
        self.create_file(
            "counter.chef",
            'count = 1',
        )

        self.execute('import "counter"')
        self.execute('import "counter"')

        self.assertEqual(
            self.interpreter.environment.get("count"),
            1,
        )

    def test_imported_file_can_access_parent_variables(self):
        self.interpreter.environment.declare("shared", 25)

        self.create_file(
            "reader.chef",
            'result = shared + 5',
        )

        self.execute('import "reader"')

        self.assertEqual(
            self.interpreter.environment.get("result"),
            30,
        )

    def test_missing_import(self):
        with self.assertRaises(ChefError):
            self.execute('import "missing"')

    def test_circular_import(self):
        main = self.create_file(
            "main.chef",
            'import "other"',
        )

        self.create_file(
            "other.chef",
            'import "main"',
        )

        with self.assertRaises(ChefError) as context:
            self.execute(
                main.read_text(encoding="utf-8"),
                main,
            )

        self.assertIn(
            "Circular import detected",
            str(context.exception),
        )


if __name__ == "__main__":
    unittest.main()
