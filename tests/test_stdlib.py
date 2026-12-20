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


    def test_math_module(self):
        self.execute(
            'import math\n'
            'print math.clamp(15, 0, 10)\n'
            'print math.sqrt(81)\n'
            'print math.lerp(10, 20, 0.5)'
        )
        self.assertEqual(self.output, ["10", "9.0", "15.0"])

    def test_strings_module(self):
        self.execute(
            'import strings\n'
            'print strings.upper("chef")\n'
            'print strings.join("-", ["one", "two", "three"])\n'
            'print strings.word_count("one two three")'
        )
        self.assertEqual(self.output, ["CHEF", "one-two-three", "3"])

    def test_collections_module(self):
        self.execute(
            'import collections\n'
            'print collections.unique([1, 2, 1, 3])\n'
            'print collections.chunk([1, 2, 3, 4, 5], 2)\n'
            'print collections.frequencies(["a", "b", "a"])'
        )
        self.assertEqual(self.output, ["[1, 2, 3]", "[[1, 2], [3, 4], [5]]", "{a: 2, b: 1}"])

    def test_collections_median(self):
        self.execute(
            'import collections\\n'
            'print collections.median([1, 3, 2])\\n'
            'print collections.median([1, 2, 3, 4])'
        )
        self.assertEqual(self.output, ["2", "2.5"])

    def test_json_module_round_trip(self):
        self.execute(
            'import json\n'
            "data = json.parse('{\"name\": \"Chef\", \"version\": 2}')\n"
            'print data.name\n'
            'print json.stringify(data)'
        )
        self.assertEqual(self.output[0], "Chef")
        self.assertIn('"version": 2', self.output[1])

    def test_json_file_helpers(self):
        self.execute(
            'import json\n'
            'json.write("data.json", {"enabled": true, "count": 3})\n'
            'data = json.read("data.json")\n'
            'print data.enabled\n'
            'print data.count'
        )
        self.assertEqual(self.output[-2:], ["true", "3"])
        self.assertTrue((self.directory / "data.json").is_file())

    def test_random_module_seed_and_choice(self):
        self.execute(
            'import random\n'
            'random.seed(123)\n'
            'print random.integer(4, 4)\n'
            'print random.chance(0)'
        )
        self.assertEqual(self.output, ["4", "false"])


    def test_csv_module_round_trip(self):
        self.execute(
            'import csv\n'
            'rows = [{"name": "Chef", "version": "1"}, {"name": "Tools", "version": "2"}]\n'
            'csv.write("items.csv", rows)\n'
            'loaded = csv.read("items.csv")\n'
            'print loaded[0].name\n'
            'print loaded[1].version'
        )
        self.assertEqual(self.output, ["Chef", "2"])

    def test_path_module(self):
        self.execute(
            'import path\n'
            'print path.name("folder/example.chef")\n'
            'print path.stem("folder/example.chef")\n'
            'print path.suffix("folder/example.chef")'
        )
        self.assertEqual(self.output, ["example.chef", "example", ".chef"])

    def test_module_private_storage_is_not_exposed(self):
        with self.assertRaises(Exception):
            self.execute('import math\nprint math._exports')

    def test_encoding_module(self):
        self.execute(
            'import encoding\n'
            'encoded = encoding.base64_encode("hello")\n'
            'print encoded\n'
            'print encoding.base64_decode(encoded)\n'
            'print encoding.url_decode(encoding.url_encode("hello world"))'
        )
        self.assertEqual(self.output, ["aGVsbG8=", "hello", "hello world"])

    def test_unknown_standard_library_member_is_rejected(self):
        with self.assertRaises(Exception):
            self.execute('import fs\nprint fs.delete_everything()')


if __name__ == "__main__":
    unittest.main()
