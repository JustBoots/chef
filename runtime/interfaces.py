class ChefInterface:
    def __init__(self, name, methods, parents=None):
        self.name = name
        self.methods = dict(methods)
        self.parents = list(parents or ())
        self.mro = self._calculate_mro()

    def _calculate_mro(self):
        if not self.parents:
            return [self]
        sequences = [list(parent.mro) for parent in self.parents] + [list(self.parents)]
        result = [self]
        while any(sequences):
            sequences = [sequence for sequence in sequences if sequence]
            candidate = next((seq[0] for seq in sequences if not any(seq[0] in other[1:] for other in sequences)), None)
            if candidate is None:
                raise TypeError(f"Cannot create a consistent interface resolution order for '{self.name}'")
            result.append(candidate)
            for sequence in sequences:
                if sequence and sequence[0] is candidate:
                    sequence.pop(0)
        return result

    def all_methods(self):
        result = {}
        for interface in reversed(self.mro):
            result.update(interface.methods)
        return result

    def __repr__(self):
        return f"<interface '{self.name}'>"
