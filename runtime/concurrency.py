import concurrent.futures
import multiprocessing
import queue
import threading
import time


_THREAD_POOL = concurrent.futures.ThreadPoolExecutor(thread_name_prefix="chef-worker")
_PROCESS_POOL = concurrent.futures.ProcessPoolExecutor(
    mp_context=multiprocessing.get_context("spawn")
)


def thread_spawn(function, *args, **kwargs):
    return _THREAD_POOL.submit(function, *args, **kwargs)


def process_spawn(function, *args, **kwargs):
    return _PROCESS_POOL.submit(function, *args, **kwargs)


def join(future, timeout=None):
    if not isinstance(future, concurrent.futures.Future):
        raise TypeError("join() expects a thread or process task")
    return future.result(timeout=timeout)


def cancel(future):
    if not isinstance(future, concurrent.futures.Future):
        raise TypeError("cancel() expects a thread or process task")
    return future.cancel()


class CancellationToken:
    def __init__(self):
        self._event = threading.Event()

    def cancel(self):
        self._event.set()
        return True

    def is_cancelled(self):
        return self._event.is_set()

    def wait(self, timeout=None):
        return self._event.wait(timeout)

    @property
    def cancelled(self):
        return self._event.is_set()


class Channel:
    def __init__(self, capacity=0):
        if not isinstance(capacity, int) or capacity < 0:
            raise ValueError("Channel capacity must be a non-negative integer")
        self._queue = queue.Queue(maxsize=capacity)
        self._closed = False
        self._lock = threading.Lock()

    def send(self, value, timeout=None):
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            with self._lock:
                if self._closed:
                    raise RuntimeError("Cannot send to a closed channel")
            wait = 0.05
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise queue.Full
                wait = min(wait, remaining)
            try:
                self._queue.put(value, timeout=wait)
                return value
            except queue.Full:
                if deadline is not None and time.monotonic() >= deadline:
                    raise

    def receive(self, timeout=None):
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            with self._lock:
                if self._closed and self._queue.empty():
                    raise EOFError("Channel is closed and empty")
            wait = 0.05
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise queue.Empty
                wait = min(wait, remaining)
            try:
                return self._queue.get(timeout=wait)
            except queue.Empty:
                if deadline is not None and time.monotonic() >= deadline:
                    raise

    def try_receive(self):
        try:
            return self._queue.get_nowait()
        except queue.Empty:
            return None

    def close(self):
        with self._lock:
            self._closed = True
        return True

    @property
    def closed(self):
        with self._lock:
            return self._closed

    def __len__(self):
        return self._queue.qsize()


class ConcurrentList:
    def __init__(self, values=()):
        self._values = list(values)
        self._lock = threading.RLock()

    def append(self, value):
        with self._lock:
            self._values.append(value)
            return len(self._values)

    def extend(self, values):
        with self._lock:
            self._values.extend(values)
            return len(self._values)

    def get(self, index):
        with self._lock:
            return self._values[index]

    def snapshot(self):
        with self._lock:
            return list(self._values)

    def __getitem__(self, index):
        with self._lock:
            return self._values[index]

    def __setitem__(self, index, value):
        with self._lock:
            self._values[index] = value

    def pop(self, index=-1):
        with self._lock:
            return self._values.pop(index)

    def __len__(self):
        with self._lock:
            return len(self._values)

    def __iter__(self):
        return iter(self.snapshot())

    def __repr__(self):
        return f"ConcurrentList({self.snapshot()!r})"
