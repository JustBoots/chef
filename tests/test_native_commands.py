import tempfile
import unittest
from pathlib import Path

from commands import CommandManager
from environment import Environment
from interpreter import ChefInterpreter


class NativeCommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.output = []
        self.history = []
        self.manager = CommandManager(
            base_directory=self.root,
            command_directory=self.root / "ChefCommands",
            history=self.history,
        )
        self.interpreter = ChefInterpreter(
            environment=Environment(),
            output=self.output.append,
            input_function=lambda prompt: "",
            command_handler=self.manager.execute,
            base_directory=self.root,
        )
        self.interpreter.current_directory = self.root

    def tearDown(self):
        self.temp.cleanup()

    def run_command(self, name, args):
        self.manager.execute(name, args, self.interpreter)

    def test_hash_and_verifyhash(self):
        import hashlib
        target = self.root / "sample.txt"
        target.write_text("chef", encoding="utf-8")
        expected = hashlib.sha256(b"chef").hexdigest()
        self.run_command("hash", "sample.txt")
        self.assertIn(expected, self.output[-1])
        self.run_command("verifyhash", f"sample.txt {expected}")
        self.assertIn("MATCH", self.output[-1])

    def test_grep_reports_line_numbers(self):
        (self.root / "sample.txt").write_text("alpha\nbeta\nalphabet\n", encoding="utf-8")
        self.run_command("grep", "alpha sample.txt")
        self.assertEqual(self.output, [
            f"{self.root / 'sample.txt'}:1:alpha",
            f"{self.root / 'sample.txt'}:3:alphabet",
        ])

    def test_copy_and_move(self):
        (self.root / "source.txt").write_text("hello", encoding="utf-8")
        self.run_command("cp", "source.txt copy.txt")
        self.assertEqual((self.root / "copy.txt").read_text(encoding="utf-8"), "hello")
        self.run_command("mv", "copy.txt moved.txt")
        self.assertTrue((self.root / "moved.txt").exists())
        self.assertFalse((self.root / "copy.txt").exists())

    def test_json_pretty_print(self):
        (self.root / "data.json").write_text('{"ok":true,"count":2}', encoding="utf-8")
        self.run_command("json", "data.json")
        self.assertIn('"count": 2', self.output[0])

    def test_uuid_is_valid(self):
        import uuid
        self.run_command("uuid", "")
        self.assertEqual(str(uuid.UUID(self.output[0])), self.output[0])

    def test_dns_localhost(self):
        self.run_command("dns", "localhost")
        self.assertTrue(self.output)


if __name__ == "__main__":
    unittest.main()
