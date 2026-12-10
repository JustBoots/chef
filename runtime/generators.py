class ChefGenerator:
    def __init__(self, generator):
        self._generator = generator
        self._closed = False

    def __iter__(self):
        return self

    def __next__(self):
        if self._closed:
            raise StopIteration
        try:
            return next(self._generator)
        except StopIteration:
            self._closed = True
            raise

    def close(self):
        if not self._closed:
            self._generator.close()
            self._closed = True

    def __repr__(self):
        state = "closed" if self._closed else "active"
        return f"<generator {state}>"
