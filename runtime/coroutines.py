from collections.abc import Coroutine


class ChefCoroutine(Coroutine):
    def __init__(self, coroutine, name=None):
        self._coroutine = coroutine
        self.__name__ = name or "<coroutine>"

    def __await__(self):
        return self

    def __iter__(self):
        return self

    def __next__(self):
        return self.send(None)

    def send(self, value):
        return self._coroutine.send(value)

    def throw(self, typ, val=None, tb=None):
        if val is None:
            return self._coroutine.throw(typ)
        if tb is None:
            return self._coroutine.throw(typ, val)
        return self._coroutine.throw(typ, val, tb)

    def close(self):
        return self._coroutine.close()

    def __repr__(self):
        return f"<coroutine {self.__name__}>"
