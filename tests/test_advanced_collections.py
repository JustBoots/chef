import collections
import unittest

from interpreter import ChefInterpreter
from runtime.type_registry import TYPE_REGISTRY


class AdvancedCollectionTests(unittest.TestCase):
    def run_expression(self, expression):
        output = []
        interpreter = ChefInterpreter(output=output.append)
        interpreter.execute_source(f"print {expression}")
        return output[-1]

    def test_deque_constructor_and_mutation(self):
        queue = collections.deque([1, 2])
        queue.appendleft(0)
        queue.append(3)
        self.assertEqual(list(queue), [0, 1, 2, 3])
        self.assertEqual(TYPE_REGISTRY.type_of(queue).name, "deque")

    def test_counter_constructor(self):
        counts = collections.Counter("banana")
        self.assertEqual(counts["a"], 3)
        self.assertEqual(counts.most_common(1), [("a", 3)])
        self.assertEqual(TYPE_REGISTRY.type_of(counts).name, "Counter")

    def test_defaultdict_constructor(self):
        values = collections.defaultdict(list)
        values["items"].append(4)
        self.assertEqual(values["items"], [4])
        self.assertEqual(TYPE_REGISTRY.type_of(values).name, "defaultdict")

    def test_set_operations(self):
        self.assertEqual(self.run_expression("sorted(set([1, 2, 2, 3]))"), "[1, 2, 3]")
        self.assertEqual(self.run_expression("sorted(frozenset([3, 1, 2]))"), "[1, 2, 3]")

    def test_map_filter_and_reduce(self):
        self.assertEqual(self.run_expression("list(map(abs, [-1, -2, 3]))"), "[1, 2, 3]")
        self.assertEqual(self.run_expression("list(filter(bool, [0, 1, 2]))"), "[1, 2]")
        self.assertEqual(self.run_expression("reduce(lambda x, y: x + y, [1, 2, 3])"), "6")

    def test_list_comprehension(self):
        self.assertEqual(self.run_expression("[x * 2 for x in range(4)]"), "[0, 2, 4, 6]")

    def test_filtered_list_comprehension(self):
        self.assertEqual(self.run_expression("[x for x in range(6) if x % 2 == 0]"), "[0, 2, 4]")

    def test_nested_comprehension(self):
        self.assertEqual(self.run_expression("[(x, y) for x in range(2) for y in range(2)]"), "[(0, 0), (0, 1), (1, 0), (1, 1)]")

    def test_set_comprehension(self):
        self.assertEqual(self.run_expression("{x % 2 for x in range(5)}"), "{0, 1}")

    def test_dict_comprehension(self):
        self.assertEqual(self.run_expression("{x: x * x for x in range(3)}"), "{0: 0, 1: 1, 2: 4}")

    def test_generator_expression(self):
        self.assertEqual(self.run_expression("sum(x * x for x in range(4))"), "14")

    def test_comprehension_does_not_leak_variable(self):
        output = []
        interpreter = ChefInterpreter(output=output.append)
        interpreter.execute_source("let x = 99\nprint [x for x in range(3)]\nprint x")
        self.assertEqual(output, ["[0, 1, 2]", "99"])

    def test_iterator_helpers(self):
        self.assertEqual(self.run_expression("list(chain([1, 2], [3]))"), "[1, 2, 3]")
        self.assertEqual(self.run_expression("list(product([1, 2], [3]))"), "[(1, 3), (2, 3)]")
        self.assertEqual(self.run_expression("list(combinations([1, 2, 3], 2))"), "[(1, 2), (1, 3), (2, 3)]")


if __name__ == "__main__":
    unittest.main()
