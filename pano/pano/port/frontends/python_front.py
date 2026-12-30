"""Python source becomes the IR, through the `ast` module.

Python is the front end that has to be right, because it is the language a
port most often starts from: the standard library reads it, so the only
work here is deciding what means the same thing and what is refused.
"""

from __future__ import annotations

import ast as py_ast

from .. import ir
from ..ir import PortError

_BINOPS = {
    py_ast.Add: "+", py_ast.Sub: "-", py_ast.Mult: "*",
    py_ast.Div: "truediv", py_ast.FloorDiv: "/", py_ast.Mod: "%",
    py_ast.Pow: "**",
}

_CMPOPS = {
    py_ast.Eq: "==", py_ast.NotEq: "!=", py_ast.Lt: "<",
    py_ast.LtE: "<=", py_ast.Gt: ">", py_ast.GtE: ">=",
}

_METHODS = {
    "append": "push", "upper": "upper", "lower": "lower", "split": "split",
    "join": "join", "startswith": "starts_with", "endswith": "ends_with",
    "strip": "trim", "replace": "replace", "keys": "keys", "values": "values",
    "pop": "pop",
}


def read(source, filename="<source>"):
    try:
        tree = py_ast.parse(source, filename=filename)
    except SyntaxError as error:
        raise PortError("the file is not Python: %s" % error.msg,
                        line=error.lineno or 0, construct="SyntaxError",
                        source=filename)
    return Reader(filename).module(tree)


class Reader:
    """One pass over the tree.  The scope stack is only there to tell a
    first binding (`let`) from a later assignment (`x = ...`)."""

    def __init__(self, filename):
        self.filename = filename
        self.scopes = [set()]

    def refuse(self, node, what):
        raise PortError("%s is not in the port core" % what,
                        line=getattr(node, "lineno", 0),
                        construct=type(node).__name__, source=self.filename)

    def module(self, node):
        return self.body(node.body)

    def body(self, nodes):
        out = []
        for item in nodes:
            statement = self.statement(item)
            if statement is None:
                continue
            if isinstance(statement, list):
                out.extend(statement)
            else:
                out.append(statement)
        return out

    # ---- statements ---------------------------------------------------

    def statement(self, node):
        name = type(node).__name__
        if name == "FunctionDef":
            if node.decorator_list:
                self.refuse(node, "a decorated function")
            params = []
            args = node.args
            if args.vararg or args.kwarg or args.kwonlyargs or args.posonlyargs:
                self.refuse(node, "a function with `*args`, `**kwargs` or keyword-only parameters")
            defaults = [None] * (len(args.args) - len(args.defaults)) + list(args.defaults)
            for item, default in zip(args.args, defaults):
                if item.annotation is not None:
                    self.refuse(node, "an annotated parameter")
                params.append(ir.param(item.arg,
                                       self.expr(default) if default is not None else None))
            if node.returns is not None:
                self.refuse(node, "a return annotation")
            self.scopes.append({item.arg for item in args.args})
            body = self.body(node.body)
            self.scopes.pop()
            return ir.fn(node.name, params, body)
        if name == "Return":
            return ir.ret(self.expr(node.value) if node.value is not None else None)
        if name == "Assign":
            if len(node.targets) != 1:
                self.refuse(node, "a chained assignment")
            return self.assign(node.targets[0], node.value)
        if name == "AnnAssign":
            if node.value is None:
                return None
            return self.assign(node.target, node.value)
        if name == "AugAssign":
            op = _BINOPS.get(type(node.op))
            if op is None:
                self.refuse(node, "the augmented operator `%s`" % type(node.op).__name__)
            return ir.aug(self.target(node.target), op, self.expr(node.value))
        if name == "If":
            otherwise = self.body(node.orelse) if node.orelse else None
            return ir.if_(self.expr(node.test), self.body(node.body), otherwise)
        if name == "While":
            if node.orelse:
                self.refuse(node, "a `while` with an `else`")
            return ir.while_(self.expr(node.test), self.body(node.body))
        if name == "For":
            if node.orelse:
                self.refuse(node, "a `for` with an `else`")
            if not isinstance(node.target, py_ast.Name):
                self.refuse(node, "a `for` that unpacks its target")
            return ir.for_(node.target.id, self.expr(node.iter), self.body(node.body))
        if name == "Break":
            return ir.break_()
        if name == "Continue":
            return ir.continue_()
        if name == "Pass":
            return None
        if name == "Expr":
            value = node.value
            if (isinstance(value, py_ast.Call) and isinstance(value.func, py_ast.Name)
                    and value.func.id == "print" and not value.keywords):
                return ir.print_([self.expr(arg) for arg in value.args])
            return ir.expr(self.expr(value))
        if name == "Import":
            out = []
            for alias in node.names:
                out.append(ir.import_(alias.name, (), alias.asname))
            return out
        if name == "ImportFrom":
            if node.level:
                self.refuse(node, "a relative import")
            names = [alias.name for alias in node.names]
            return ir.import_(node.module or "", names)
        if name == "Assert":
            # `assert cond, msg` is a statement Pano has too; the port keeps it
            # as a refusal because its failure mode (which exception) differs.
            self.refuse(node, "an `assert` statement")
        self.refuse(node, "a `%s` statement" % name)

    def assign(self, target, value):
        if isinstance(target, py_ast.Name):
            scope = self.scopes[-1]
            first = target.id not in scope
            scope.add(target.id)
            if first:
                return ir.let(target.id, self.expr(value), mutable=True)
            return ir.assign(ir.var(target.id), self.expr(value))
        if isinstance(target, py_ast.Subscript):
            return ir.assign(ir.index(self.expr(target.value),
                                      self.expr(target.slice)), self.expr(value))
        if isinstance(target, py_ast.Attribute):
            self.refuse(target, "an assignment to an attribute")
        if isinstance(target, (py_ast.Tuple, py_ast.List)):
            self.refuse(target, "an unpacking assignment")
        self.refuse(target, "an assignment to a %s" % type(target).__name__)

    def target(self, node):
        if isinstance(node, py_ast.Name):
            return ir.var(node.id)
        if isinstance(node, py_ast.Subscript):
            return ir.index(self.expr(node.value), self.expr(node.slice))
        self.refuse(node, "an assignment to a %s" % type(node).__name__)

    # ---- expressions --------------------------------------------------

    def expr(self, node):
        name = type(node).__name__
        if name == "Constant":
            return ir.literal(node.value)
        if name == "Name":
            return ir.var(node.id)
        if name == "List":
            return ir.list_([self.expr(item) for item in node.elts])
        if name == "Tuple":
            return ir.list_([self.expr(item) for item in node.elts])
        if name == "Dict":
            if any(key is None for key in node.keys):
                self.refuse(node, "a dictionary with `**` expansion")
            return ir.dict_([(self.expr(k), self.expr(v))
                             for k, v in zip(node.keys, node.values)])
        if name == "BinOp":
            op = _BINOPS.get(type(node.op))
            if op is None:
                self.refuse(node, "the operator `%s`" % type(node.op).__name__)
            return ir.bin_(op, self.expr(node.left), self.expr(node.right))
        if name == "UnaryOp":
            if isinstance(node.op, py_ast.USub):
                return ir.un_("-", self.expr(node.operand))
            if isinstance(node.op, py_ast.UAdd):
                return self.expr(node.operand)
            if isinstance(node.op, py_ast.Not):
                return ir.un_("not", self.expr(node.operand))
            self.refuse(node, "the unary operator `%s`" % type(node.op).__name__)
        if name == "BoolOp":
            op = "and" if isinstance(node.op, py_ast.And) else "or"
            values = [self.expr(item) for item in node.values]
            result = values[0]
            for item in values[1:]:
                result = ir.bin_(op, result, item)
            return result
        if name == "Compare":
            left = self.expr(node.left)
            pieces = []
            for op, comparator in zip(node.ops, node.comparators):
                spelled = _CMPOPS.get(type(op))
                if spelled is None:
                    self.refuse(node, "the comparison `%s`" % type(op).__name__)
                right = self.expr(comparator)
                pieces.append(ir.bin_(spelled, left, right))
                left = right
            if len(pieces) == 1:
                return pieces[0]
            result = pieces[0]
            for item in pieces[1:]:
                result = ir.bin_("and", result, item)
            return result
        if name == "Call":
            if node.keywords:
                self.refuse(node, "a call with keyword arguments")
            if isinstance(node.func, py_ast.Name) and node.func.id == "print":
                return ir.call(ir.var("print"), [self.expr(arg) for arg in node.args])
            if isinstance(node.func, py_ast.Attribute):
                return self.method(node.func, node.args)
            return ir.call(self.expr(node.func), [self.expr(arg) for arg in node.args])
        if name == "Subscript":
            if isinstance(node.slice, py_ast.Slice):
                self.refuse(node, "a slice expression")
            return ir.index(self.expr(node.value), self.expr(node.slice))
        if name == "JoinedStr":
            parts = []
            for item in node.values:
                if isinstance(item, py_ast.Constant):
                    parts.append({"lit": item.value})
                elif isinstance(item, py_ast.FormattedValue):
                    if item.format_spec is not None or item.conversion != -1:
                        self.refuse(node, "a formatted field with a conversion")
                    parts.append({"expr": self.expr(item.value)})
                else:
                    self.refuse(node, "a formatted string part")
            return ir.fstring(parts)
        if name == "Attribute":
            self.refuse(node, "a bare attribute access")
        self.refuse(node, "a `%s` expression" % name)

    def method(self, func, args):
        receiver = self.expr(func.value)
        spelled = _METHODS.get(func.attr)
        if spelled is None:
            self.refuse(func, "the method `%s`" % func.attr)
        if spelled == "join":
            # Python's `sep.join(items)` is Pano's `items.join(sep)`.
            if len(args) != 1:
                self.refuse(func, "a `join` with %d arguments" % len(args))
            return ir.method(self.expr(args[0]), "join", [receiver])
        return ir.method(receiver, spelled, [self.expr(arg) for arg in args])
