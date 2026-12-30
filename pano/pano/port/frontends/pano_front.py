"""Pano source, read through Pano's own parser, becomes the IR.

This is the front end that matters most: it is what makes `pano port to
<language>` a translation of the *program* rather than of its text.  The
parser already knows the line and column of everything, so a refusal can
point at the construct.
"""

from __future__ import annotations

from .. import ir
from ..ir import PortError


def read(source, filename="<source>"):
    """Pano source text to IR statements."""
    from ...lexer import Lexer
    from ...parser import Parser

    program = Parser(Lexer(source).tokenize()).parse()
    return Program().statements(program.statements, filename)


class Program:
    """The visitor.  One method per node, named after the node."""

    def __init__(self):
        self.filename = "<source>"
        self.modules = set()

    def statements(self, nodes, filename="<source>"):
        self.filename = filename
        self.modules = set()
        for node in nodes:
            if type(node).__name__ == "ImportStmt" and node.alias:
                self.modules.add(node.alias)
        return [self.statement(node) for node in nodes]

    def refuse(self, node, what):
        raise PortError(
            "%s is not in the port core" % what,
            line=getattr(node, "line", 0),
            construct=type(node).__name__,
            source=self.filename)

    def statement(self, node):
        from ... import ast as pano_ast

        name = type(node).__name__
        if name == "LetStmt":
            return ir.let(node.name, self.expr(node.value), mutable=node.mutable)
        if name == "AssignStmt":
            return ir.assign(self.target(node.target), self.expr(node.value))
        if name == "OpAssignStmt":
            return ir.aug(self.target(node.target), node.op, self.expr(node.value))
        if name == "IncDecStmt":
            step = ir.int_(1)
            return ir.aug(self.target(node.target), "+" if node.op == "++" else "-", step)
        if name == "ExprStmt":
            call = node.expr
            if (isinstance(call, pano_ast.Call)
                    and isinstance(call.callee, pano_ast.Identifier)
                    and call.callee.name == "print" and not call.kwargs):
                return ir.print_([self.expr(arg) for arg in call.args])
            return ir.expr(self.expr(call))
        if name == "IfStmt":
            return ir.if_(self.expr(node.condition),
                          self.block(node.then_branch),
                          self.branch(node.else_branch))
        if name == "WhileStmt":
            if node.orelse:
                self.refuse(node, "a `while` with an `else`")
            return ir.while_(self.expr(node.condition), self.block(node.body))
        if name == "ForStmt":
            if len(node.targets) != 1:
                self.refuse(node, "a `for` with %d targets" % len(node.targets))
            if node.orelse:
                self.refuse(node, "a `for` with an `else`")
            return ir.for_(node.targets[0], self.expr(node.iterable), self.block(node.body))
        if name == "FnDecl":
            if node.decorators:
                self.refuse(node, "a decorated function")
            if node.type_params:
                self.refuse(node, "a generic function")
            params = []
            for item in node.params:
                if item.param_kind != "positional":
                    self.refuse(node, "a `%s` parameter" % item.param_kind)
                params.append(ir.param(item.name,
                                       self.expr(item.default) if item.default else None))
            return ir.fn(node.name, params, self.block(node.body), node.exported)
        if name == "ReturnStmt":
            return ir.ret(self.expr(node.value) if node.value is not None else None)
        if name == "BreakStmt":
            return ir.break_()
        if name == "ContinueStmt":
            return ir.continue_()
        if name == "ImportStmt":
            return ir.import_(node.path, node.names, node.alias)
        self.refuse(node, "a `%s` statement" % name)

    def block(self, node):
        if node is None:
            return []
        statements = getattr(node, "statements", None)
        if statements is None:
            return []
        return [self.statement(item) for item in statements]

    def branch(self, node):
        """An `else` is either a block or another `if`."""
        if node is None:
            return None
        if type(node).__name__ == "IfStmt":
            return [self.statement(node)]
        return self.block(node)

    def target(self, node):
        name = type(node).__name__
        if name == "Identifier":
            return ir.var(node.name)
        if name == "Index":
            return ir.index(self.expr(node.target), self.expr(node.index))
        self.refuse(node, "an assignment to a %s" % name)

    def expr(self, node):
        from ... import ast as pano_ast

        if node is None:
            return ir.null()
        name = type(node).__name__
        if name == "Literal":
            return ir.literal(node.value)
        if name == "Identifier":
            return ir.var(node.name)
        if name == "FString":
            parts = []
            for part in node.parts:
                if part.literal is not None:
                    parts.append({"lit": part.literal})
                else:
                    if part.spec or part.conv:
                        self.refuse(node, "a formatted field with a conversion")
                    parts.append({"expr": self.expr(part.expr)})
            return ir.fstring(parts)
        if name == "ListLiteral":
            return ir.list_([self.expr(item) for item in node.elements])
        if name == "DictLiteral":
            return ir.dict_([(self.expr(key), self.expr(value))
                             for key, value in node.entries])
        if name == "Unary":
            return ir.un_("not" if node.op == "not" else node.op, self.expr(node.operand))
        if name == "Binary":
            if node.op not in ir.BINARY_OPS:
                self.refuse(node, "the operator `%s`" % node.op)
            return ir.bin_(node.op, self.expr(node.left), self.expr(node.right))
        if name == "Logical":
            return ir.bin_(node.op, self.expr(node.left), self.expr(node.right))
        if name == "Call":
            if node.kwargs:
                self.refuse(node, "a call with keyword arguments")
            return ir.call(self.expr(node.callee), [self.expr(arg) for arg in node.args])
        if name == "Index":
            return ir.index(self.expr(node.target), self.expr(node.index))
        if name == "MethodCall":
            if (isinstance(node.receiver, pano_ast.Identifier)
                    and node.receiver.name in self.modules):
                return ir.call(ir.attr(ir.var(node.receiver.name), node.method),
                               [self.expr(arg) for arg in node.args])
            return ir.method(self.expr(node.receiver), node.method,
                             [self.expr(arg) for arg in node.args])
        self.refuse(node, "a `%s` expression" % name)
