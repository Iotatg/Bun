from .errors import PanoRuntimeError


class Environment:
    def __init__(self, parent=None):
        self.parent = parent
        self.values = {}

    def define(self, name, value, mutable):
        self.values[name] = [value, mutable]

    def get(self, name):
        env = self
        while env is not None:
            if name in env.values:
                return env.values[name][0]
            env = env.parent
        raise PanoRuntimeError("undefined variable '%s'" % name)

    def assign(self, name, value):
        env = self
        while env is not None:
            if name in env.values:
                if not env.values[name][1]:
                    raise PanoRuntimeError("cannot assign to immutable variable '%s'" % name)
                env.values[name][0] = value
                return
            env = env.parent
        raise PanoRuntimeError("undefined variable '%s'" % name)

    def has(self, name):
        """Whether the name is bound here or in a parent."""
        env = self
        while env is not None:
            if name in env.values:
                return True
            env = env.parent
        return False

    def delete(self, name):
        """Remove a name from the scope that holds it."""
        env = self
        while env is not None:
            if name in env.values:
                del env.values[name]
                return
            env = env.parent
        raise PanoRuntimeError("undefined variable '%s'" % name)
