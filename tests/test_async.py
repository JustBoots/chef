import asyncio
import unittest

from environment import Environment
from interpreter import ChefInterpreter
from runtime.coroutines import ChefCoroutine


class AsyncTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.interpreter = ChefInterpreter(environment=Environment(), output=self.output.append)

    def test_async_function_returns_coroutine_without_running(self):
        self.interpreter.execute_source('''
async def answer()
 return 42
endef
let pending = answer()
''')
        self.assertIsInstance(self.interpreter.environment.get("pending"), ChefCoroutine)

    def test_await_returns_function_result(self):
        self.interpreter.execute_source('''
async def answer()
 return 42
endef
async def main()
 let result = await answer()
 return result
endef
''')
        result = asyncio.run(self.interpreter.environment.get_function("main")())
        self.assertEqual(result, 42)

    def test_async_sleep_and_concurrent_gather(self):
        self.interpreter.execute_source('''
async def worker(value)
 await async_sleep(0.01)
 return value * 2
endef
async def main()
 let results = await gather(worker(2), worker(3))
 return results
endef
''')
        result = asyncio.run(self.interpreter.environment.get_function("main")())
        self.assertEqual(result, [4, 6])

    def test_task_scheduler_runs_created_tasks(self):
        self.interpreter.execute_source('''
async def worker()
 await async_sleep(0)
 return 7
endef
async def main()
 let task = create_task(worker())
 await task
 return 9
endef
''')
        self.assertEqual(asyncio.run(self.interpreter.environment.get_function("main")()), 9)

    def test_async_exception_propagates(self):
        self.interpreter.execute_source('''
async def fail()
 throw "async failure"
endef
async def main()
 await fail()
endef
''')
        with self.assertRaises(Exception):
            asyncio.run(self.interpreter.environment.get_function("main")())


if __name__ == "__main__":
    unittest.main()
