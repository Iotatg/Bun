"""JavaScript and TypeScript source becomes the IR.

A tokenizer and a precedence-climbing parser for the subset of JavaScript
a program is actually written in: `let`/`const`, functions, `if`, `while`,
the two `for` forms, arithmetic, comparison, calls, member access, array
and object literals, template strings.  Everything else is refused by name
-- an arrow function, a class, a `try`, a destructuring pattern -- so a
port never quietly changes what a program does.

TypeScript is read by the same parser after its annotations are dropped,
because the annotations say nothing about what the program computes.
"""

from __future__ import annotations

import re

from .. import ir
from ..ir import PortError

KEYWORDS = {"let", "const", "var", "function", "if", "else", "while", "for",
            "of", "in", "return", "break", "continue", "true", "false",
            "null", "undefined", "new", "typeof", "class", "try", "catch",
            "throw", "switch", "case", "default", "do", "elseif", "async",
            "await", "yield", "import", "export", "extends", "super", "this"}

PUNCTUATORS = ["===", "!==", "**=", "=>", "==", "!=", "<=", ">=", "&&", "||",
               "++", "--", "+=", "-=", "*=", "/=", "%=", "**", "?", ":", ";",
               ",", "(", ")", "{", "}", "[", "]", ".", "+", "-", "*", "/",
               "%", "<", ">", "=", "!", "&", "|", "^", "~"]

PRECEDENCE = {
    "||": 1, "&&": 2,
    "==": 3, "!=": 3, "===": 3, "!==": 3,
    "<": 4, "<=": 4, ">": 4, ">=": 4,
    "+": 5, "-": 5,
    "*": 6, "/": 6, "%": 6,
    "**": 7,
}


class Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind = kind
        self.value = value
        self.line = line

    def __repr__(self):
        return "Token(%s, %r, %d)" % (self.kind, self.value, self.line)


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
            if char in "\"'":
                self.string(char)
                continue
            if char == "`":
                self.template()
                continue
            if char.isdigit() or (char == "." and self.at + 1 < len(text)
                                  and text[self.at + 1].isdigit()):
                self.number()
                continue
            if char.isalpha() or char in "_$":
                start = self.at
                while self.at < len(text) and (text[self.at].isalnum()
                                               or text[self.at] in "_$"):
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

    def string(self, quote_char):
        text = self.text
        self.at += 1
        out = []
        while True:
            if self.at >= len(text):
                raise PortError("an unterminated string", line=self.line,
                                construct="string", source=self.filename)
            char = text[self.at]
            if char == quote_char:
                self.at += 1
                break
            if char == "\\":
                self.at += 1
                escape = text[self.at]
                mapping = {"n": "\n", "t": "\t", "r": "\r", "b": "\b",
                           "f": "\f", "0": "\0", "\\": "\\", "'": "'",
                           '"': '"', "`": "`", "$": "$", "\n": ""}
                if escape == "u":
                    code = text[self.at + 1:self.at + 5]
                    out.append(chr(int(code, 16)))
                    self.at += 5
                    continue
                if escape == "x":
                    code = text[self.at + 1:self.at + 3]
                    out.append(chr(int(code, 16)))
                    self.at += 3
                    continue
                out.append(mapping.get(escape, escape))
                self.at += 1
                continue
            if char == "\n":
                self.line += 1
            out.append(char)
            self.at += 1
        self.tokens.append(Token("str", "".join(out), self.line))

    def template(self):
        """A template string becomes literal parts and `${}` expressions."""
        text = self.text
        self.at += 1
        parts = []
        buffer = []
        while True:
            if self.at >= len(text):
                raise PortError("an unterminated template string", line=self.line,
                                construct="template", source=self.filename)
            char = text[self.at]
            if char == "`":
                self.at += 1
                break
            if text.startswith("${", self.at):
                if buffer:
                    parts.append(Token("str", "".join(buffer), self.line))
                    buffer = []
                depth = 1
                self.at += 2
                start = self.at
                while self.at < len(text) and depth:
                    if text[self.at] == "{":
                        depth += 1
                    elif text[self.at] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    self.at += 1
                source = text[start:self.at]
                self.at += 1
                inner = Lexer(source, self.filename).run()
                parser = Parser(inner, self.filename, self.line)
                parts.append(Token("expr", parser.expression(), self.line))
                continue
            if char == "\\":
                self.at += 1
                escape = text[self.at]
                buffer.append({"n": "\n", "t": "\t", "`": "`", "$": "$",
                               "\\": "\\"}.get(escape, escape))
                self.at += 1
                continue
            if char == "\n":
                self.line += 1
            buffer.append(char)
            self.at += 1
        if buffer:
            parts.append(Token("str", "".join(buffer), self.line))
        self.tokens.append(Token("template", parts, self.line))

    def number(self):
        text = self.text
        start = self.at
        if text.startswith(("0x", "0X"), self.at):
            self.at += 2
            while self.at < len(text) and text[self.at] in "0123456789abcdefABCDEF":
                self.at += 1
            self.tokens.append(Token("num", int(text[start:self.at], 16), self.line))
            return
        seen_dot = False
        while self.at < len(text):
            char = text[self.at]
            if char.isdigit():
                self.at += 1
            elif char == "." and not seen_dot:
                seen_dot = True
                self.at += 1
            elif char in "eE" and self.at + 1 < len(text):
                self.at += 1
                if text[self.at] in "+-":
                    self.at += 1
            else:
                break
        raw = text[start:self.at]
        value = float(raw) if ("." in raw or "e" in raw or "E" in raw) else int(raw)
        self.tokens.append(Token("num", value, self.line))


class Parser:
    def __init__(self, tokens, filename, line=1):
        self.tokens = tokens
        self.at = 0
        self.filename = filename
        self.line = line
        self.allow_increment = False

    # ---- token helpers ------------------------------------------------

    def peek(self, offset=0):
        index = min(self.at + offset, len(self.tokens) - 1)
        return self.tokens[index]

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

    # ---- statements ---------------------------------------------------

    def program(self):
        out = []
        while self.peek().kind != "eof":
            statement = self.statement()
            if statement is None:
                continue
            if isinstance(statement, list):
                out.extend(statement)
            else:
                out.append(statement)
        return out

    def statement(self):
        token = self.peek()
        if self.at_punct("{"):
            self.next()
            body = []
            while not self.at_punct("}"):
                if self.peek().kind == "eof":
                    self.refuse(token, "an unterminated block")
                item = self.statement()
                if item is not None:
                    body.append(item)
            self.expect("}")
            return body
        if token.kind == "ident":
            word = token.value
            if word in ("let", "const", "var"):
                return self.declaration()
            if word == "function":
                return self.function()
            if word == "if":
                return self.if_()
            if word == "while":
                return self.while_()
            if word == "for":
                return self.for_()
            if word == "return":
                self.next()
                if self.at_punct(";") or self.at_punct("}") or self.peek().kind == "eof":
                    self.accept(";")
                    return ir.ret()
                value = self.expression()
                self.accept(";")
                return ir.ret(value)
            if word == "break":
                self.next()
                self.accept(";")
                return ir.break_()
            if word == "continue":
                self.next()
                self.accept(";")
                return ir.continue_()
            if word in ("class", "try", "switch", "do", "throw", "import",
                        "export", "async"):
                self.refuse(token, "a `%s` statement" % word)
        if self.at_punct(";"):
            self.next()
            return None
        return self.expression_statement()

    def declaration(self):
        """`let a = 1, b = 2;` is two bindings, in the order written."""
        keyword = self.next()
        out = []
        while True:
            name = self.next()
            if name.kind != "ident":
                self.refuse(name, "a destructuring pattern")
            if self.at_punct(":"):
                self.refuse(name, "a TypeScript type annotation")
            value = None
            if self.accept("="):
                value = self.expression()
            out.append(ir.let(name.value, value if value is not None else ir.null(),
                              mutable=keyword.value != "const"))
            if self.accept(","):
                continue
            break
        self.accept(";")
        return out if len(out) > 1 else out[0]

    def function(self):
        self.next()
        name = self.next()
        if name.kind != "ident":
            self.refuse(name, "an anonymous function expression")
        self.expect("(")
        params = []
        while not self.at_punct(")"):
            item = self.next()
            if item.kind != "ident":
                self.refuse(item, "a destructured parameter")
            if self.at_punct(":"):
                self.refuse(item, "a TypeScript parameter type")
            default = None
            if self.accept("="):
                default = self.expression()
            params.append(ir.param(item.value, default))
            if not self.accept(","):
                break
        self.expect(")")
        if self.at_punct(":"):
            self.refuse(self.peek(), "a TypeScript return type")
        body = self.block()
        return ir.fn(name.value, params, body)

    def block(self):
        self.expect("{")
        body = []
        while not self.at_punct("}"):
            if self.peek().kind == "eof":
                self.refuse(self.peek(), "an unterminated block")
            item = self.statement()
            if item is None:
                continue
            if isinstance(item, list):
                body.extend(item)
            else:
                body.append(item)
        self.expect("}")
        return body

    def if_(self):
        self.next()
        self.expect("(")
        cond = self.expression()
        self.expect(")")
        then = self.block()
        otherwise = None
        if self.accept("else"):
            if self.at_word("if"):
                otherwise = [self.if_()]
            else:
                otherwise = self.block()
        return ir.if_(cond, then, otherwise)

    def while_(self):
        self.next()
        self.expect("(")
        cond = self.expression()
        self.expect(")")
        return ir.while_(cond, self.block())

    def for_(self):
        token = self.next()
        self.expect("(")
        # for (const x of items)
        if (self.peek().kind == "ident" and self.peek().value in ("let", "const", "var")
                and self.peek(1).kind == "ident"
                and self.peek(2).kind == "ident" and self.peek(2).value in ("of", "in")):
            self.next()
            name = self.next().value
            mode = self.next().value
            if mode == "in":
                self.refuse(token, "a `for ... in` loop over keys")
            iterable = self.expression()
            self.expect(")")
            return ir.for_(name, iterable, self.block())
        # for (let i = 0; i < n; i += 1)
        init = None
        if not self.at_punct(";"):
            init = self.simple_statement()
        self.expect(";")
        cond = None if self.at_punct(";") else self.expression()
        self.expect(";")
        step = None
        if not self.at_punct(")"):
            step = self.simple_statement()
        self.expect(")")
        body = self.block()
        if step is not None:
            body = list(body) + [step]
        loop = ir.while_(cond if cond is not None else ir.bool_(True), body)
        if init is None:
            return loop
        return [init, loop]

    def simple_statement(self):
        """A declaration, an assignment or an increment, without `;`."""
        token = self.peek()
        if token.kind == "ident" and token.value in ("let", "const", "var"):
            self.next()
            name = self.next()
            value = ir.null()
            if self.accept("="):
                value = self.expression()
            return ir.let(name.value, value, mutable=token.value != "const")
        if self.at_punct("++") or self.at_punct("--"):
            op = self.next().value
            target = self.expression(9)
            return ir.aug(target, "+" if op == "++" else "-", ir.int_(1))
        return self.expression_statement()

    def expression_statement(self):
        token = self.peek()
        self.allow_increment = True
        try:
            return self._expression_statement(token)
        finally:
            self.allow_increment = False

    def _expression_statement(self, token):
        if (token.kind == "ident" and token.value == "console"
                and self.peek(1).value == "." and self.peek(2).value == "log"):
            self.next()
            self.next()
            self.next()
            self.expect("(")
            args = []
            while not self.at_punct(")"):
                args.append(self.expression())
                if not self.accept(","):
                    break
            self.expect(")")
            self.accept(";")
            return ir.print_(args)
        expr = self.expression()
        if self.at_punct("="):
            self.next()
            value = self.expression()
            self.accept(";")
            return ir.assign(expr, value)
        if self.at_punct("+=") or self.at_punct("-=") or self.at_punct("*=") \
                or self.at_punct("/=") or self.at_punct("%="):
            op = self.next().value[:-1]
            value = self.expression()
            self.accept(";")
            return ir.aug(expr, op, value)
        if self.at_punct("++") or self.at_punct("--"):
            op = self.next().value
            self.accept(";")
            return ir.aug(expr, "+" if op == "++" else "-", ir.int_(1))
        self.accept(";")
        return ir.expr(expr)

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
            left = self.binary(token, left, right)
        if minimum == 0 and self.at_punct("?"):
            self.refuse(self.peek(), "a conditional expression")
        return left

    def binary(self, token, left, right):
        op = token.value
        if op == "/":
            return ir.bin_("truediv", left, right)
        if op in ("===", "=="):
            return ir.bin_("==", left, right)
        if op in ("!==", "!="):
            return ir.bin_("!=", left, right)
        if op in ("&&", "||"):
            return ir.bin_("and" if op == "&&" else "or", left, right)
        return ir.bin_(op, left, right)

    def unary(self):
        token = self.peek()
        if token.kind == "punct" and token.value in ("-", "+", "!", "~"):
            self.next()
            operand = self.unary()
            if token.value == "-":
                return ir.un_("-", operand)
            if token.value == "+":
                return operand
            if token.value == "!":
                return ir.un_("not", operand)
            self.refuse(token, "the bitwise operator `~`")
        if token.kind == "ident" and token.value == "typeof":
            self.refuse(token, "a `typeof` expression")
        if token.kind == "ident" and token.value == "new":
            self.refuse(token, "a `new` expression")
        if token.kind == "ident" and token.value == "await":
            self.refuse(token, "an `await` expression")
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
                expr = ir.call(expr, args)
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
                    self.refuse(name, "a computed member name")
                if name.value == "length":
                    expr = ir.method(expr, "len", [])
                    continue
                if self.at_punct("("):
                    self.next()
                    args = []
                    while not self.at_punct(")"):
                        args.append(self.expression())
                        if not self.accept(","):
                            break
                    self.expect(")")
                    expr = self.method(expr, name, args)
                    continue
                expr = ir.index(expr, ir.str_(name.value))
                continue
            if self.at_punct("++") or self.at_punct("--"):
                if self.allow_increment:
                    return expr
                self.refuse(self.peek(), "an increment inside an expression")
            return expr

    def method(self, receiver, name, args):
        mapping = {"push": "push", "pop": "pop", "join": "join",
                   "split": "split", "slice": "slice", "trim": "trim",
                   "toUpperCase": "upper", "toLowerCase": "lower",
                   "startsWith": "starts_with", "endsWith": "ends_with",
                   "replace": "replace", "includes": "contains",
                   "indexOf": "index_of", "charAt": "char_at"}
        spelled = mapping.get(name.value)
        if spelled is None:
            self.refuse(name, "the method `%s`" % name.value)
        return ir.method(receiver, spelled, args)

    def primary(self):
        token = self.next()
        if token.kind == "num":
            return ir.literal(token.value)
        if token.kind == "str":
            return ir.str_(token.value)
        if token.kind == "template":
            parts = []
            for piece in token.value:
                if piece.kind == "str":
                    parts.append({"lit": piece.value})
                else:
                    parts.append({"expr": piece.value})
            return ir.fstring(parts)
        if token.kind == "ident":
            if token.value == "true":
                return ir.bool_(True)
            if token.value == "false":
                return ir.bool_(False)
            if token.value in ("null", "undefined"):
                return ir.null()
            if token.value == "console":
                self.refuse(token, "`console` outside a `console.log` statement")
            if token.value == "Math":
                return self.math()
            if token.value == "Object":
                self.expect(".")
                name = self.next()
                if name.value not in ("keys", "values"):
                    self.refuse(name, "`Object.%s`" % name.value)
                self.expect("(")
                argument = self.expression()
                self.expect(")")
                return ir.method(argument, name.value, [])
            if token.value in ("function", "class", "new", "this"):
                self.refuse(token, "a `%s` expression" % token.value)
            return ir.var(token.value)
        if token.kind == "punct" and token.value == "(":
            expr = self.expression()
            self.expect(")")
            return expr
        if token.kind == "punct" and token.value == "[":
            items = []
            while not self.at_punct("]"):
                items.append(self.expression())
                if not self.accept(","):
                    break
            self.expect("]")
            return ir.list_(items)
        if token.kind == "punct" and token.value == "{":
            entries = []
            while not self.at_punct("}"):
                key = self.next()
                if key.kind == "ident":
                    key_node = ir.str_(key.value)
                elif key.kind == "str":
                    key_node = ir.str_(key.value)
                elif key.kind == "num":
                    key_node = ir.str_(str(key.value))
                else:
                    self.refuse(key, "a computed object key")
                self.expect(":")
                entries.append((key_node, self.expression()))
                if not self.accept(","):
                    break
            self.expect("}")
            return ir.dict_(entries)
        self.refuse(token, "the token `%s`" % (token.value or "end of file"))

    def math(self):
        self.next()  # the dot
        name = self.next()
        mapping = {"floor": "int", "abs": "abs", "min": "min", "max": "max",
                   "pow": "pow", "sqrt": "sqrt"}
        spelled = mapping.get(name.value)
        if spelled is None:
            self.refuse(name, "`Math.%s`" % name.value)
        self.expect("(")
        args = []
        while not self.at_punct(")"):
            args.append(self.expression())
            if not self.accept(","):
                break
        self.expect(")")
        return ir.call(ir.var(spelled), args)


def read(source, filename="<source>"):
    if filename.endswith((".ts", ".tsx")):
        source = strip_types(source)
    tokens = Lexer(source, filename).run()
    return Parser(tokens, filename).program()


def strip_types(source):
    """Drop the annotations TypeScript adds, keeping the program.

    `let x: number = 1` becomes `let x = 1`, `function f(a: string): void`
    becomes `function f(a)`, and `interface`/`type` blocks are removed.
    This is not a type checker; it is the shortest path from TypeScript to
    the same program the JavaScript backend reads.
    """
    lines = []
    skip_depth = 0
    for line in source.split("\n"):
        stripped = line.strip()
        if skip_depth:
            skip_depth += line.count("{") - line.count("}")
            continue
        if re.match(r"^(export\s+)?(interface|type)\s+\w+", stripped):
            if "{" in line and line.count("{") > line.count("}"):
                skip_depth = line.count("{") - line.count("}")
            continue
        if re.match(r"^(export\s+)?(const\s+)?enum\s+\w+", stripped):
            raise PortError("an enum is not in the port core", construct="enum",
                            source="<typescript>")
        line = re.sub(r"(?<=[\w\)\]\}])\s*:\s*[A-Za-z_][\w\.<>\[\]|, ]*?(?=\s*[=,\)\{;])",
                      "", line)
        line = re.sub(r"\)\s*:\s*[A-Za-z_][\w\.<>\[\]|, ]*?(?=\s*\{)", ")", line)
        line = re.sub(r"\bas\s+[A-Za-z_][\w\.<>\[\]|]*", "", line)
        line = re.sub(r"<[A-Za-z_][\w,\s]*>(?=\()", "", line)
        lines.append(line)
    return "\n".join(lines)
