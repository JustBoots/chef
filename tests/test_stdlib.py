import os
import tempfile
import unittest
from pathlib import Path

from environment import Environment
from interpreter import ChefInterpreter


class StandardLibraryTests(unittest.TestCase):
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
        self.interpreter.plugin_manager.unload_all()
        self.temp_directory.cleanup()

    def execute(self, source, filename=None):
        return self.interpreter.execute_source(
            source,
            str(filename) if filename else None,
        )

    def test_import_fs_and_resolve_paths_from_script(self):
        project = self.directory / "other_project"
        project.mkdir()
        script = project / "main.chef"
        script.write_text("", encoding="utf-8")

        self.execute(
            'import fs\n'
            'fs.write_text("created.txt", "hello")\n'
            'print fs.read_text("created.txt")',
            script,
        )

        self.assertEqual(self.output, ["hello"])
        self.assertTrue((project / "created.txt").is_file())

    def test_import_env(self):
        self.execute(
            'import env\n'
            'env.set("CHEF_TEST_VALUE", "works")\n'
            'print env.get("CHEF_TEST_VALUE")'
        )
        self.assertEqual(self.output, ["works"])
        os.environ.pop("CHEF_TEST_VALUE", None)

    def test_import_os_and_change_interpreter_directory(self):
        destination = self.directory / "destination"
        destination.mkdir()
        self.execute(
            'import os\n'
            f'os.chdir("{destination.as_posix()}")\n'
            'print os.cwd()'
        )
        self.assertEqual(self.output, [str(destination.resolve())])
        self.assertEqual(self.interpreter.current_directory, self.directory.resolve())

    def test_import_time(self):
        self.execute(
            'import time\n'
            'print time.format(0, "%Y")'
        )
        self.assertEqual(self.output, ["1970"])

    def test_import_net_url_parser(self):
        self.execute(
            'import net\n'
            'print net.url_parts("https://example.com/path").host'
        )
        self.assertEqual(self.output, ["example.com"])

    def test_local_chef_module_takes_precedence_over_stdlib(self):
        local_module = self.directory / "fs.chef"
        local_module.write_text('answer = 123', encoding="utf-8")
        self.execute('import "fs"')
        self.assertEqual(self.interpreter.environment.get("answer"), 123)

    def test_unknown_standard_library_member_is_rejected(self):
        with self.assertRaises(Exception):
            self.execute('import fs\nprint fs.delete_everything()')


if __name__ == "__main__":
    unittest.main()
