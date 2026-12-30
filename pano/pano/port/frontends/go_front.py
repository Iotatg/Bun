"""Go source becomes the IR.

A hand-written reader for the Go a program is written in: `package`,
`import`, `func`, `var`/`:=`, `if`, the three `for` forms, `return`,
`fmt.Println`, arithmetic and calls.  The type names are read and dropped
-- `var n int = 3` is the binding `n = 3` -- because the core is dynamic
and the port keeps the program, not the declarations.  A construct outside
that set is refused with its line.
"""

from __future__ import annotations

from .. import ir
from ..ir import PortError

PUNCTUATORS = ["...", "==", "!=", "<=", ">=", "&&", "||", ":=", "++", "--",
               "+=", "-=", "*=", "/=", "%=", "&^", "(", ")", "{", "}", "[",
               "]", ",", ";", ".", ":", "+", "-", "*", "/", "%", "<", ">",
               "=", "!", "&", "|"]

PRECEDENCE = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4,
              ">=": 4, "+": 5, "-": 5, "|": 5, "^": 5, "*": 6, "/": 6,
              "%": 6}

TYPE_WORDS = {"int", "int8", "int16", "int32", "int64", "uint", "uint8",
              "uint16", "uint32", "uint64", "float32", "float64", "string",
              "bool", "byte", "rune", "error", "any", "interface{}"}

CONVERSIONS = {"int": "int", "int64": "int", "int32": "int", "float64": "float",
               "float32": "float", "string": "str", "bool": "bool"}


class Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind = kind
        self.value = value
        self.line = line


class Lexer:
    def __init__(self, text, filename):
        self.text = text
        self.at = 0
        self.line = 1
        self.filename = filename
        self.tokens = []

    def run(self):
        text = self.text
        while self.at < len(text):
            char = text[self.at]
            if char in " \t\r":
                self.at += 1
                continue
            if char == "\n":
                self.line += 1
                self.at += 1
                continue
            if text.startswith("//", self.at):
                while self.at < len(text) and text[self.at] != "\n":
                    self.at += 1
                continue
            if text.startswith("/*", self.at):
                end = text.find("*/", self.at + 2)
                if end < 0:
                    raise PortError("an unterminated comment", line=self.line,
                                    construct="comment", source=self.filename)
                self.line += text.count("\n", self.at, end)
                self.at = end + 2
                continue
            if char == "`":
                end = text.find("`", self.at + 1)
                if end < 0:
                    raise PortError("an unterminated raw string", line=self.line,
                                    construct="string", source=self.filename)
                self.tokens.append(Token("str", text[self.at + 1:end], self.line))
                self.line += text.count("\n", self.at, end)
                self.at = end + 1
                continue
            if char == '"':
                self.at += 1
                out = []
                while True:
                    if self.at >= len(text):
                        raise PortError("an unterminated string", line=self.line,
                                        construct="string", source=self.filename)
                    if text[self.at] == '"':
                        self.at += 1
                        break
                    if text[self.at] == "\\":
                        self.at += 1
                        escape = text[self.at]
                        out.append({"n": "\n", "t": "\t", "r": "\r", "\\": "\\",
                                    '"': '"'}.get(escape, escape))
                        self.at += 1
                        continue
                    out.append(text[self.at])
                    self.at += 1
                self.tokens.append(Token("str", "".join(out), self.line))
                continue
            if char.isdigit():
                start = self.at
                while self.at < len(text) and (text[self.at].isdigit()
                                               or text[self.at] in ".xXabcdefABCDEF_"):
                    self.at += 1
                raw = text[start:self.at].replace("_", "")
                if raw.startswith(("0x", "0X")):
                    value = int(raw, 16)
                elif "." in raw or "e" in raw:
                    value = float(raw)
                else:
                    value = int(raw)
                self.tokens.append(Token("num", value, self.line))
                continue
            if char.isalpha() or char == "_":
                start = self.at
                while self.at < len(text) and (text[self.at].isalnum()
                                               or text[self.at] == "_"):
                    self.at += 1
                self.tokens.append(Token("ident", text[start:self.at], self.line))
                continue
            for punct in PUNCTUATORS:
                if text.startswith(punct, self.at):
                    self.tokens.append(Token("punct", punct, self.line))
                    self.at += len(punct)
                    break
            else:
                raise PortError("the character %r is not in the port core" % char,
                                line=self.line, construct="character",
                                source=self.filename)
        self.tokens.append(Token("eof", "", self.line))
        return self.tokens


class Parser:
    def __init__(self, tokens, filename):
        self.tokens = tokens
        self.at = 0
        self.filename = filename

    def peek(self, offset=0):
        return self.tokens[min(self.at + offset, len(self.tokens) - 1)]

    def next(self):
        token = self.tokens[self.at]
        self.at += 1
        return token

    def at_punct(self, value):
        token = self.peek()
        return token.kind == "punct" and token.value == value

    def at_word(self, value):
        token = self.peek()
        return token.kind == "ident" and token.value == value

    def accept(self, value):
        if self.at_punct(value) or self.at_word(value):
            return self.next()
        return None

    def expect(self, value):
        token = self.accept(value)
        if token is None:
            found = self.peek()
            raise PortError("expected `%s`, found `%s`" % (value, found.value or "end of file"),
                            line=found.line, construct="syntax", source=self.filename)
        return token

    def refuse(self, token, what):
        raise PortError("%s is not in the port core" % what, line=token.line,
                        construct=what, source=self.filename)

    # ---- top level ----------------------------------------------------

    def program(self):
        out = []
        while self.peek().kind != "eof":
            token = self.peek()
            if self.at_word("package"):
                self.next()
                self.next()
                continue
            if self.at_word("import"):
                self.import_()
                continue
            if self.at_word("func"):
                out.append(self.function())
                continue
            if self.at_word("type") or self.at_word("const"):
                self.refuse(token, "a `%s` declaration" % token.value)
            if self.at_punct(";"):
                self.next()
                continue
            self.refuse(token, "the top-level statement `%s`" % token.value)
        return out

    def import_(self):
        self.next()
        if self.at_punct("("):
            self.next()
            while not self.at_punct(")"):
                self.next()
            self.expect(")")
            return
        self.next()

    def function(self):
        self.next()
        name = self.next()
        if name.kind != "ident":
            self.refuse(name, "an anonymous function")
        if name.value == "main":
            name = Token("ident", "main", name.line)
        self.expect("(")
        params = []
        while not self.at_punct(")"):
            names = [self.next()]
            while self.at_punct(","):
                self.next()
                names.append(self.next())
            if self.peek().kind == "ident" and self.peek().value in TYPE_WORDS:
                self.next()
            if self.at_punct("..."):
                self.refuse(self.peek(), "a variadic parameter")
            for item in names:
                if item.kind != "ident":
                    self.refuse(item, "a parameter without a name")
                params.append(ir.param(item.value))
            if not self.accept(","):
                break
        self.expect(")")
        # A return type, and possibly several.
        if self.at_punct("("):
            self.refuse(self.peek(), "a function with several results")
        if self.peek().kind == "ident" and self.peek().value in TYPE_WORDS:
            self.next()
        body = self.block()
        if name.value == "main":
            return ir.fn("main", [], body)
        return ir.fn(name.value, params, body)

    def block(self):
        self.expect("{")
        body = []
        while not self.at_punct("}"):
            if self.peek().kind == "eof":
                self.refuse(self.peek(), "an unterminated block")
            statement = self.statement()
            if statement is None:
                continue
            if isinstance(statement, list):
                body.extend(statement)
            else:
                body.append(statement)
        self.expect("}")
        return body

    # ---- statements ---------------------------------------------------

    def statement(self):
        token = self.peek()
        if self.at_punct(";"):
            self.next()
            return None
        if self.at_word("var") or self.at_word("const"):
            return self.var_declaration()
        if self.at_word("if"):
            return self.if_()
        if self.at_word("for"):
            return self.for_()
        if self.at_word("return"):
            self.next()
            if self.at_punct("}") or self.peek().kind == "eof":
                return ir.ret()
            value = self.expression()
            return ir.ret(value)
        if self.at_word("switch") or self.at_word("select") or self.at_word("go") \
                or self.at_word("defer") or self.at_word("panic"):
            self.refuse(token, "a `%s` statement" % token.value)
        if self.at_word("break"):
            self.next()
            return ir.break_()
        if self.at_word("continue"):
            self.next()
            return ir.continue_()
        return self.simple()

    def var_declaration(self):
        self.next()
        out = []
        while True:
            name = self.next()
            if name.kind != "ident":
                self.refuse(name, "a destructured declaration")
            if self.peek().kind == "ident" and self.peek().value in TYPE_WORDS:
                self.next()
            value = ir.null()
            if self.accept("="):
                value = self.expression()
            out.append(ir.let(name.value, value, mutable=True))
            if not self.accept(","):
                break
        return out if len(out) > 1 else out[0]

    def simple(self):
        token = self.peek()
        # `x := e`
        if (token.kind == "ident" and self.peek(1).kind == "punct"
                and self.peek(1).value == ":="):
            name = self.next()
            self.next()
            value = self.expression()
            return ir.let(name.value, value, mutable=True)
        # `for _, v := range xs` handled in for_
        expr = self.expression()
        if self.at_punct("="):
            self.next()
            return ir.assign(expr, self.expression())
        for op in ("+=", "-=", "*=", "/=", "%="):
            if self.at_punct(op):
                self.next()
                return ir.aug(expr, op[0], self.expression())
        if self.at_punct("++") or self.at_punct("--"):
            op = self.next().value
            return ir.aug(expr, "+" if op == "++" else "-", ir.int_(1))
        return ir.expr(expr)

    def if_(self):
        self.next()
        if self.at_punct(";"):
            self.refuse(self.peek(), "an `if` with an initialiser")
        cond = self.expression()
        then = self.block()
        otherwise = None
        if self.accept("else"):
            if self.at_word("if"):
                otherwise = [self.if_()]
            else:
                otherwise = self.block()
        return ir.if_(cond, then, otherwise)

    def for_(self):
        self.next()  # `for`
        # for _, v := range items { }
        if (self.peek().kind == "ident"
                and (self.peek(1).kind == "punct" and self.peek(1).value in (":=", ","))
                and "range" in [self.peek(i).value for i in range(2, 5)]):
            first = self.next()
            name = first
            if self.at_punct(","):
                self.next()
                name = self.next()
            self.expect(":=")
            self.expect("range")
            iterable = self.expression()
            if first.value != "_" and first.value != name.value:
                self.refuse(first, "a `for range` with two live targets")
            return ir.for_(name.value, iterable, self.block())
        # for { }
        if self.at_punct("{"):
            return ir.while_(ir.bool_(True), self.block())
        # for cond { }
        if not self._looks_like_clause():
            cond = self.expression()
            return ir.while_(cond, self.block())
        # for init; cond; step { }
        init = None
        if not self.at_punct(";"):
            init = self.simple()
        self.expect(";")
        cond = ir.bool_(True) if self.at_punct(";") else self.expression()
        self.expect(";")
        step = None
        if not self.at_punct("{"):
            step = self.simple()
        body = self.block()
        if step is not None:
            body = list(body) + [step]
        loop = ir.while_(cond, body)
        return loop if init is None else [init, loop]

    def _looks_like_clause(self):
        """`for i := 0; ...` or `for _, v := range xs`."""
        if self.peek().kind != "ident":
            return False
        offset = 1
        if self.peek(offset).kind == "punct" and self.peek(offset).value == ",":
            offset += 2
        token = self.peek(offset)
        if token.kind == "punct" and token.value == ":=":
            after = self.peek(offset + 1)
            return not (after.kind == "ident" and after.value == "range")
        if token.kind == "punct" and token.value == "=":
            return True
        return False

    # ---- expressions --------------------------------------------------

    def expression(self, minimum=0):
        left = self.unary()
        while True:
            token = self.peek()
            if token.kind != "punct" or token.value not in PRECEDENCE:
                break
            precedence = PRECEDENCE[token.value]
            if precedence < minimum:
                break
            self.next()
            right = self.expression(precedence + 1)
            op = token.value
            if op == "/":
                left = ir.bin_("truediv" if self._floatish(left, right) else "/",
                               left, right)
            elif op in ("&&", "||"):
                left = ir.bin_("and" if op == "&&" else "or", left, right)
            elif op in ("|", "^"):
                self.refuse(token, "the bitwise operator `%s`" % op)
            else:
                left = ir.bin_(op, left, right)
        return left

    def _floatish(self, left, right):
        return (left.get("k") == "float" or right.get("k") == "float")

    def unary(self):
        token = self.peek()
        if self.at_punct("-") or self.at_punct("+"):
            self.next()
            operand = self.unary()
            return ir.un_("-", operand) if token.value == "-" else operand
        if self.at_punct("!"):
            self.next()
            return ir.un_("not", self.unary())
        if self.at_punct("&") or self.at_punct("*"):
            self.refuse(token, "a pointer expression")
        return self.postfix(self.primary())

    def postfix(self, expr):
        while True:
            if self.at_punct("("):
                self.next()
                args = []
                while not self.at_punct(")"):
                    args.append(self.expression())
                    if not self.accept(","):
                        break
                self.expect(")")
                expr = self.call(expr, args)
                continue
            if self.at_punct("["):
                self.next()
                index = self.expression()
                self.expect("]")
                expr = ir.index(expr, index)
                continue
            if self.at_punct("."):
                self.next()
                name = self.next()
                if name.kind != "ident":
                    self.refuse(name, "a computed selector")
                expr = ir.index(expr, ir.str_(name.value))
                continue
            return expr

    def call(self, callee, args):
        if callee["k"] == "var":
            name = callee["name"]
            if name in CONVERSIONS:
                return ir.call(ir.var(CONVERSIONS[name]), args)
            if name == "len":
                return ir.call(ir.var("len"), args)
            if name in ("append", "make", "delete", "copy", "new"):
                self.refuse(self.peek(), "the builtin `%s`" % name)
        return ir.call(callee, args)

    def primary(self):
        token = self.next()
        if token.kind == "num":
            return ir.literal(token.value)
        if token.kind == "str":
            return ir.str_(token.value)
        if token.kind == "ident":
            if token.value == "true":
                return ir.bool_(True)
            if token.value == "false":
                return ir.bool_(False)
            if token.value == "nil":
                return ir.null()
            if token.value == "fmt":
                return self.fmt()
            if token.value in ("string", "int", "int64", "float64", "bool"):
                return ir.var(CONVERSIONS[token.value])
            if token.value in ("struct", "map", "chan", "go", "func"):
                self.refuse(token, "a `%s` expression" % token.value)
            return ir.var(token.value)
        if token.kind == "punct" and token.value == "(":
            expr = self.expression()
            self.expect(")")
            return expr
        if token.kind == "punct" and token.value == "[":
            self.expect("]")
            if self.peek().kind == "ident" and self.peek().value in TYPE_WORDS:
                self.next()
            self.expect("{")
            items = []
            while not self.at_punct("}"):
                items.append(self.expression())
                if not self.accept(","):
                    break
            self.expect("}")
            return ir.list_(items)
        if token.kind == "punct" and token.value == "{":
            self.refuse(token, "a composite literal")
        self.refuse(token, "the token `%s`" % (token.value or "end of file"))

    def fmt(self):
        self.expect(".")
        name = self.next()
        self.expect("(")
        args = []
        while not self.at_punct(")"):
            args.append(self.expression())
            if not self.accept(","):
                break
        self.expect(")")
        if name.value == "Println":
            return ir.call(ir.var("__print"), args)
        if name.value == "Print":
            self.refuse(name, "`fmt.Print` (no newline)")
        if name.value == "Printf":
            return self.printf(args)
        self.refuse(name, "`fmt.%s`" % name.value)

    def printf(self, args):
        if not args or args[0]["k"] != "str":
            self.refuse(self.peek(), "a `fmt.Printf` with a computed format")
        text = args[0]["v"]
        rest = list(args[1:])
        parts = []
        buffer = []
        index = 0
        while index < len(text):
            char = text[index]
            if char == "%" and index + 1 < len(text):
                verb = text[index + 1]
                if verb == "%":
                    buffer.append("%")
                    index += 2
                    continue
                if verb not in "dsvqfx":
                    self.refuse(self.peek(), "the format verb `%%%s`" % verb)
                if buffer:
                    parts.append({"lit": "".join(buffer)})
                    buffer = []
                if not rest:
                    self.refuse(self.peek(), "a format with fewer arguments than verbs")
                value = rest.pop(0)
                if verb in "dfx":
                    value = ir.call(ir.var("str"), [value])
                parts.append({"expr": value})
                index += 2
                continue
            buffer.append(char)
            index += 1
        if buffer:
            parts.append({"lit": "".join(buffer)})
        return ir.call(ir.var("__print"), [ir.fstring(parts)])


def read(source, filename="<go>"):
    tokens = Lexer(source, filename).run()
    program = Parser(tokens, filename).program()
    # `fmt.Println` and `fmt.Printf` arrive as a call to `__print`; make them
    # the print statement the other front ends produce.
    program = _lower_print(program)
    # Go runs `main` for you; Pano does not, so the port calls it.
    if any(statement.get("k") == "fn" and statement["name"] == "main"
           for statement in program):
        program.append(ir.expr(ir.call(ir.var("main"), [])))
    return program


def _lower_print(program):
    out = []
    for statement in program:
        out.append(_lower_statement(statement))
    return out


def _lower_statement(statement):
    if isinstance(statement, list):
        return [_lower_statement(item) for item in statement]
    kind = statement["k"]
    if kind == "expr":
        inner = statement["expr"]
        if (inner["k"] == "call" and inner["callee"] == {"k": "var", "name": "__print"}):
            return ir.print_(inner["args"])
    for key in ("then", "body"):
        if key in statement and isinstance(statement[key], list):
            statement[key] = [_lower_statement(item) for item in statement[key]]
    if statement.get("else"):
        statement["else"] = [_lower_statement(item) for item in statement["else"]]
    if kind == "fn":
        statement["body"] = [_lower_statement(item) for item in statement["body"]]
    return statement
