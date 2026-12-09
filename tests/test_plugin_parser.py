
import unittest

from parser import Parser


class PluginParserTests(unittest.TestCase):
    def parse(self, source):
        return Parser.from_source(source).parse()

    def test_normal_import(self):
        program = self.parse('import "utilities"')

        node = program.statements[0]

        self.assertEqual(node.target, "'utilities'")
        self.assertFalse(node.is_plugin)

    def test_plugin_import(self):
        program = self.parse('import plugin "math_tools"')

        node = program.statements[0]

        self.assertEqual(node.target, "'math_tools'")
        self.assertTrue(node.is_plugin)

    def test_plugin_import_with_composition(self):
        program = self.parse(
            'import plugin "math_tools" >> print "loaded"'
        )

        node = program.statements[0]

        self.assertEqual(node.operator, ">>")
        self.assertTrue(node.left.is_plugin)

    def test_missing_plugin_target(self):
        with self.assertRaises(Exception):
            self.parse("import plugin")


if __name__ == "__main__":
    unittest.main()
