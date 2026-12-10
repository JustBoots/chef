class ChefFunction:
    def __init__(self, interpreter, definition, closure, defaults=None):
        self.interpreter = interpreter
        self.definition = definition
        self.closure = closure
        self.defaults = dict(defaults or {})
        self.__name__ = definition.name
        self.__doc__ = None

    def __call__(self, *arguments, **keyword_arguments):
        return self.interpreter.invoke_function(
            self.definition,
            arguments,
            keyword_arguments,
            self.closure,
            self.defaults,
        )

    def __repr__(self):
        return f"<function {self.__name__}>"
