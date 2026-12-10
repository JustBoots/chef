import threading
import unittest
from concurrent.futures import Future

from environment import Environment
from interpreter import ChefInterpreter
from runtime.concurrency import (
    CancellationToken, Channel, ConcurrentList, cancel, join,
    process_spawn, thread_spawn,
)


class ConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.environment = Environment()
        self.interpreter = ChefInterpreter(environment=self.environment, output=lambda value: None)

    def test_thread_spawn_and_join(self):
        future = thread_spawn(pow, 3, 4)
        self.assertEqual(join(future), 81)

    def test_thread_task_propagates_exception(self):
        def fail():
            raise ValueError("worker failed")
        future = thread_spawn(fail)
        with self.assertRaisesRegex(ValueError, "worker failed"):
            join(future)

    def test_process_spawn_and_join(self):
        future = process_spawn(pow, 2, 8)
        self.assertEqual(join(future, timeout=10), 256)

    def test_cancel_pending_task(self):
        pending = Future()
        self.assertTrue(cancel(pending))

    def test_cancellation_token(self):
        token = CancellationToken()
        self.assertFalse(token.cancelled)
        self.assertTrue(token.cancel())
        self.assertTrue(token.is_cancelled())
        self.assertTrue(token.cancelled)

    def test_channel_send_receive(self):
        channel = Channel()
        channel.send("message")
        self.assertEqual(channel.receive(timeout=1), "message")
        self.assertIsNone(channel.try_receive())
        channel.close()
        self.assertTrue(channel.closed)
        with self.assertRaises(EOFError):
            channel.receive(timeout=0.1)
        with self.assertRaises(RuntimeError):
            channel.send("late")

    def test_channel_rejects_invalid_capacity(self):
        with self.assertRaises(ValueError):
            Channel(-1)

    def test_channel_close_unblocks_waiting_receiver(self):
        channel = Channel()
        future = thread_spawn(channel.receive)
        channel.close()
        with self.assertRaises(EOFError):
            join(future, timeout=1)

    def test_bounded_channel_applies_backpressure(self):
        channel = Channel(1)
        channel.send(1)
        with self.assertRaises(Exception):
            channel.send(2, timeout=0.01)
        self.assertEqual(channel.receive(timeout=0.1), 1)

    def test_concurrent_list_operations(self):
        values = ConcurrentList()
        threads = [thread_spawn(values.append, number) for number in range(100)]
        for future in threads:
            join(future)
        self.assertEqual(len(values), 100)
        self.assertEqual(sorted(values.snapshot()), list(range(100)))

    def test_language_can_spawn_and_join_thread(self):
        self.interpreter.execute_source('''
def square(value)
    return value * value
endef
let task = thread_spawn(square, 12)
let answer = join(task)
''')
        self.assertEqual(self.environment.get("answer"), 144)

    def test_language_concurrency_primitives(self):
        self.interpreter.execute_source('''
let values = ConcurrentList()
let channel = Channel()
values.append(5)
channel.send(values.get(0))
let received = channel.receive()
''')
        self.assertEqual(self.environment.get("received"), 5)

    def test_language_lock_and_semaphore(self):
        self.interpreter.execute_source('''
let lock = Lock()
let semaphore = Semaphore(2)
''')
        self.assertTrue(self.environment.get("lock").acquire(timeout=1))
        self.environment.get("lock").release()
        self.assertTrue(self.environment.get("semaphore").acquire(timeout=1))
        self.environment.get("semaphore").release()


if __name__ == "__main__":
    unittest.main()
