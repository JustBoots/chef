class ChefAsyncGenerator:
    def __init__(self, generator, name=None):
        self._generator = generator
        self.__name__ = name or "<async-generator>"
        self._closed = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._closed:
            raise StopAsyncIteration
        try:
            return await self._generator.__anext__()
        except StopAsyncIteration:
            self._closed = True
            raise

    async def aclose(self):
        if not self._closed:
            await self._generator.aclose()
            self._closed = True

    def __repr__(self):
        state = "closed" if self._closed else "active"
        return f"<async-generator {state} {self.__name__}>"
