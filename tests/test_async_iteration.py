import asyncio
import unittest

from environment import Environment
from interpreter import ChefInterpreter
from runtime.async_generators import ChefAsyncGenerator


class AsyncIteratorTests(unittest.TestCase):
    def setUp(self):
        self.output = []
        self.environment = Environment()
        self.interpreter = ChefInterpreter(environment=self.environment, output=self.output.append)

    def test_async_generator_is_lazy_and_iterable(self):
        self.interpreter.execute_source('''
async def values():
    yield 3
    yield 5
endef
let stream = values()
''')
        stream = self.environment.get("stream")
        self.assertIsInstance(stream, ChefAsyncGenerator)
        async def collect():
            return [value async for value in stream]
        self.assertEqual(asyncio.run(collect()), [3, 5])

    def test_async_for_consumes_async_generator(self):
        self.interpreter.execute_source('''
async def values():
    yield 2
    await async_sleep(0)
    yield 4
endef
async def main():
    let total = 0
    async for value in values():
        total += value
    endfor
    return total
endef
''')
        self.assertEqual(asyncio.run(self.environment.get_function("main")()), 6)

    def test_async_for_inside_nested_if(self):
        self.interpreter.execute_source('''
async def values():
    yield 8
endef
async def main():
    let result = 0
    if true
        async for value in values():
            result = value
        endfor
    endif
    return result
endef
''')
        self.assertEqual(asyncio.run(self.environment.get_function("main")()), 8)

    def test_async_generator_yield_from_sync_iterable(self):
        self.interpreter.execute_source('''
async def values():
    yield from [1, 2, 3]
endef
async def main():
    let result = []
    async for value in values():
        result = result + [value]
    endfor
    return result
endef
''')
        self.assertEqual(asyncio.run(self.environment.get_function("main")()), [1, 2, 3])

    def test_async_generator_can_be_closed(self):
        self.interpreter.execute_source('''
async def values():
    yield 1
    yield 2
endef
let stream = values()
''')
        stream = self.environment.get("stream")
        async def close():
            self.assertEqual(await stream.__anext__(), 1)
            await stream.aclose()
        asyncio.run(close())
        with self.assertRaises(StopAsyncIteration):
            asyncio.run(stream.__anext__())

    def test_async_with_calls_enter_and_exit(self):
        calls = []
        class Manager:
            async def __aenter__(self):
                calls.append("enter")
                return "resource"
            async def __aexit__(self, exc_type, exc, tb):
                calls.append("exit")
                return False
        self.environment.declare("manager", Manager())
        self.interpreter.execute_source('''
async def main():
    async with manager as resource:
        print resource
    endasyncwith
endef
''')
        asyncio.run(self.environment.get_function("main")())
        self.assertEqual(calls, ["enter", "exit"])
        self.assertEqual(self.output, ["resource"])

    def test_async_with_exits_when_returning(self):
        calls = []
        class Manager:
            async def __aenter__(self):
                return None
            async def __aexit__(self, exc_type, exc, tb):
                calls.append(exc_type)
                return False
        self.environment.declare("manager", Manager())
        self.interpreter.execute_source('''
async def main():
    async with manager:
        return 12
    endasyncwith
endef
''')
        self.assertEqual(asyncio.run(self.environment.get_function("main")()), 12)
        self.assertEqual(calls, [None])

    def test_async_with_propagates_exceptions(self):
        calls = []
        class Manager:
            async def __aenter__(self):
                return None
            async def __aexit__(self, exc_type, exc, tb):
                calls.append(exc_type)
                return False
        self.environment.declare("manager", Manager())
        self.interpreter.execute_source('''
async def main():
    async with manager:
        throw "failure"
    endasyncwith
endef
''')
        with self.assertRaises(Exception):
            asyncio.run(self.environment.get_function("main")())
        self.assertTrue(calls and calls[0] is not None)

    def test_custom_chef_async_iterator_protocol(self):
        self.interpreter.execute_source("""
class Counter
    def init(self)
        self.value = 0
    endef
    def __aiter__(self)
        return self
    endef
    async def __anext__(self)
        if self.value >= 3
            stop_async_iteration()
        endif
        self.value += 1
        return self.value
    endef
endclass
async def main()
    let values = []
    async for value in Counter():
        values = values + [value]
    endfor
    return values
endef
""")
        self.assertEqual(asyncio.run(self.environment.get_function("main")()), [1, 2, 3])

    def test_custom_chef_async_context_manager(self):
        self.interpreter.execute_source("""
class Resource
    async def __aenter__(self)
        return 42
    endef
    async def __aexit__(self, exc_type, exc, tb)
        return false
    endef
endclass
async def main()
    async with Resource() as value
        return value
    endasyncwith
endef
""")
        self.assertEqual(asyncio.run(self.environment.get_function("main")()), 42)


if __name__ == "__main__":
    unittest.main()
