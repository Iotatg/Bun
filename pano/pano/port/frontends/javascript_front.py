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

import json
import os
import re

from .. import ir
from ..mapping import COMPAT_PACKAGES
from ..ir import PortError

KEYWORDS = {"let", "const", "var", "function", "if", "else", "while", "for",
            "of", "in", "return", "break", "continue", "true", "false",
            "null", "undefined", "new", "typeof", "class", "try", "catch",
            "throw", "switch", "case", "default", "do", "elseif", "async",
            "await", "yield", "import", "export", "extends", "super", "this"}

PUNCTUATORS = ["===", "!==", "**=", "...", "=>", "==", "!=", "<=", ">=", "&&",
               "||", "??", "?.", "++", "--", "+=", "-=", "*=", "/=", "%=", "**",
               "?", ":", ";", ",", "(", ")", "{", "}", "[", "]", ".", "+", "-",
               "*", "/", "%", "<", ">", "=", "!", "&", "|", "^", "~"]

PRECEDENCE = {
    "||": 1, "??": 1, "&&": 2,
    "==": 3, "!=": 3, "===": 3, "!==": 3,
    "<": 4, "<=": 4, ">": 4, ">=": 4,
    "+": 5, "-": 5,
    "*": 6, "/": 6, "%": 6,
    "**": 7,
}

# A method of the JavaScript library, which has no Pano method of that name.
# A name outside this set is taken to be a method of a struct the file
# declares, and is written as it is: Pano dispatches on the value's type.
JS_ONLY_METHODS = {
    "toString", "toFixed", "toPrecision", "toExponential", "valueOf",
    "toJSON", "stringify", "parse", "then", "catch", "bind", "call", "apply",
    "repeat", "padStart", "padEnd", "replaceAll", "flat", "flatMap",
    "concat", "unshift", "entries", "keys", "values", "has", "add", "clear",
    "at", "charCodeAt", "codePointAt", "localeCompare", "normalize",
    "match", "matchAll", "search", "exec", "test", "getTime",
    "toISOString", "setTimeout", "setInterval", "subscribe", "pipe",
}

# A global object built with `new`, which has no Pano constructor.
BUILTIN_OBJECTS = {
    "Date", "Map", "Set", "WeakMap", "WeakSet", "Error", "TypeError",
    "RangeError", "Array", "Object", "RegExp", "Promise", "URL",
    "TextEncoder", "TextDecoder", "Uint8Array", "Int32Array", "Float64Array",
    "ArrayBuffer", "Buffer", "EventEmitter", "AbortController",
}


# The packages of the project being ported, so that `@scope/pkg` can become
# the relative path of the ported file that holds it.
WORKSPACE = {"root": None, "packages": {}}

# Pano has no promise: `await f()` becomes `f()`, and an `async` function is a
# function.  That is a lowering of the concurrency model, not a translation
# of it, so it is off unless the port asks for it by name.
OPTIONS = {"lower_async": False}


def lower_async(flag=True):
    OPTIONS["lower_async"] = bool(flag)


def use_workspace(root):
    """Read the package names below `root`, so an import can find them."""
    WORKSPACE["root"] = root
    WORKSPACE["packages"] = {}
    candidates = [root]
    nested = os.path.join(root, "packages")
    if os.path.isdir(nested):
        candidates.append(nested)
    for base in candidates:
        for name in sorted(os.listdir(base)):
            manifest = os.path.join(base, name, "package.json")
            if not os.path.isfile(manifest):
                continue
            try:
                with open(manifest, encoding="utf-8") as handle:
                    data = json.load(handle)
            except (ValueError, OSError):
                continue
            package = data.get("name")
            if package:
                WORKSPACE["packages"][package] = os.path.join(base, name)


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
            if char == "/" and self._regex_ahead():
                raise PortError("a regular expression is not in the port core: "
                                "Pano has no pattern literal",
                                line=self.line, construct="regular expression",
                                source=self.filename)
            if char == "\\":
                raise PortError("a backslash outside a string is not in the "
                                "port core", line=self.line,
                                construct="character", source=self.filename)
            for punct in PUNCTUATORS:
                if text.startswith(punct, self.at):
                    if punct == "?." and self.at + 2 < len(text) and text[self.at + 2].isdigit():
                        continue
                    self.tokens.append(Token("punct", punct, self.line))
                    self.at += len(punct)
                    break
            else:
                raise PortError("the character %r is not in the port core" % char,
                                line=self.line, construct="character",
                                source=self.filename)
        self.tokens.append(Token("eof", "", self.line))
        return self.tokens

    def _regex_ahead(self):
        """Is this `/` the start of a pattern rather than a division?

        A `/` divides only after a value; anywhere else it opens a regular
        expression, which the core has no node for.
        """
        if self.at + 1 < len(self.text) and self.text[self.at + 1] in "=*":
            return False
        if not self.tokens:
            return True
        previous = self.tokens[-1]
        if previous.kind in ("num", "str", "template"):
            return False
        if previous.kind == "ident":
            return previous.value in (
                "return", "typeof", "case", "in", "of",
                "throw", "else", "do", "yield", "await",
                "void", "delete", "new", "export", "default",
            )
        if previous.kind == "punct":
            return previous.value not in (")", "]", "}")
        return True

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
            if char.isdigit() or char == "_":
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
        raw = text[start:self.at].replace("_", "")
        value = float(raw) if ("." in raw or "e" in raw or "E" in raw) else int(raw)
        self.tokens.append(Token("num", value, self.line))


class Parser:
    def __init__(self, tokens, filename, line=1):
        self.tokens = tokens
        self.at = 0
        self.filename = filename
        self.line = line
        self.allow_increment = False
        self.classes = {}
        self.hoisted = []
        self.counter = 0
        self.top_names = set()
        self.depth = 0
        self.in_lambda = 0
        self.allow_this = False
        self.export_names = set()
        self.reexports = []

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
        imports = [item for item in out if isinstance(item, dict)
                   and item.get("k") == "import"]
        rest = [item for item in out if not (isinstance(item, dict)
                                             and item.get("k") == "import")]
        if self.export_names:
            for item in rest:
                if isinstance(item, dict) and item.get("k") in ("fn", "let",
                                                               "class") \
                        and item.get("name") in self.export_names:
                    item["exported"] = True
        return imports + self.hoisted + rest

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
                if (self.at_punct(";") or self.at_punct("}")
                        or self.peek().kind == "eof"
                        or self.peek().line > token.line):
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
            if word == "import":
                return self.import_statement()
            if word == "export":
                return self.export_statement()
            if word == "class":
                return self.class_declaration()
            if word == "try":
                return self.try_statement()
            if word == "throw":
                return self.throw_statement()
            if word == "do":
                return self.do_statement()
            if word == "switch":
                return self.switch_statement()
            if word == "async" and OPTIONS["lower_async"]:
                self.next()
                return self.statement()
            if word in ("async", "enum", "namespace", "interface", "declare"):
                self.refuse(token, "an `%s` statement" % word)
        if self.at_punct(";"):
            self.next()
            return None
        return self.expression_statement()

    def declaration(self):
        """`let a = 1, b = 2;` is two bindings, in the order written."""
        keyword = self.next()
        out = []
        mutable = keyword.value != "const"
        while True:
            if self.at_punct("{"):
                out.extend(self._object_destructure(mutable))
                if self.accept(","):
                    continue
                break
            if self.at_punct("["):
                out.extend(self._array_destructure(mutable))
                if self.accept(","):
                    continue
                break
            name = self.next()
            if name.kind != "ident":
                self.refuse(name, "a destructuring pattern")
            if self.at_punct(":"):
                self.refuse(name, "a TypeScript type annotation")
            value = None
            if self.accept("="):
                value = self.expression()
            out.append(ir.let(name.value, value if value is not None else ir.null(),
                              mutable=mutable))
            if self.accept(","):
                continue
            break
        self.accept(";")
        return out if len(out) > 1 else out[0]

    def _with_default(self, expr, default):
        if default is None:
            return expr
        self.counter += 1
        tmp = "__defv_%d" % self.counter
        return ir.call(
            ir.lambda_(
                [ir.param(tmp)],
                [
                    ir.if_(ir.bin_("!=", ir.var(tmp), ir.null()),
                           [ir.ret(ir.var(tmp))]),
                    ir.ret(default),
                ],
            ),
            [expr],
        )

    def _object_destructure(self, mutable):
        brace = self.next()
        bindings = []
        while not self.at_punct("}"):
            if self.at_punct("..."):
                self.refuse(self.peek(), "a rest destructuring pattern")
            key = self.next()
            if key.kind != "ident":
                self.refuse(key, "a destructuring pattern")
            target = key.value
            if self.accept(":"):
                alias = self.next()
                if alias.kind != "ident":
                    self.refuse(alias, "a nested destructuring pattern")
                target = alias.value
            default = None
            if self.accept("="):
                default = self.expression()
            bindings.append((key.value, target, default))
            if not self.accept(","):
                break
        self.expect("}")
        if not self.accept("="):
            self.refuse(brace, "a destructuring declaration without an initializer")
        init = self.expression()
        self.counter += 1
        tmp = "__destr_%d" % self.counter
        stmts = [ir.let(tmp, init, mutable=False)]
        for prop, local, default in bindings:
            read = ir.index(ir.var(tmp), ir.str_(prop))
            stmts.append(ir.let(local, self._with_default(read, default), mutable=mutable))
            self.top_names.add(local)
        return stmts

    def _array_destructure(self, mutable):
        bracket = self.next()
        bindings = []
        index = 0
        while not self.at_punct("]"):
            if self.accept(","):
                index += 1
                continue
            if self.at_punct("..."):
                self.refuse(self.peek(), "a rest destructuring pattern")
            item = self.next()
            if item.kind != "ident":
                self.refuse(item, "a destructuring pattern")
            default = None
            if self.accept("="):
                default = self.expression()
            bindings.append((index, item.value, default))
            index += 1
            if not self.accept(","):
                break
        self.expect("]")
        if not self.accept("="):
            self.refuse(bracket, "a destructuring declaration without an initializer")
        init = self.expression()
        self.counter += 1
        tmp = "__destr_%d" % self.counter
        stmts = [ir.let(tmp, init, mutable=False)]
        for idx, local, default in bindings:
            read = ir.index(ir.var(tmp), ir.int_(idx))
            if default is not None:
                # Guard out-of-bounds cleanly when a default is provided.
                read = ir.call(
                    ir.lambda_(
                        [],
                        [
                            ir.if_(ir.bin_("<", ir.int_(idx), ir.method(ir.var(tmp), "len", [])),
                                   [ir.ret(self._with_default(read, default))]),
                            ir.ret(default),
                        ],
                    ),
                    [],
                )
            stmts.append(ir.let(local, read, mutable=mutable))
            self.top_names.add(local)
        return stmts

    def function(self):
        self.next()
        if self.accept("*"):
            self.generator = True
        else:
            self.generator = False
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
        self.top_names.add(name.value)
        return ir.fn(name.value, params, body)

    # ---- modules ------------------------------------------------------

    def module_path(self, raw, token):
        """A module path Pano can open, or a refusal naming the package."""
        if raw.startswith("pano:kit/"):
            return raw
        if raw in COMPAT_PACKAGES:
            return COMPAT_PACKAGES[raw]
        if raw.startswith("."):
            for extension in (".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx",
                              ".json"):
                if raw.endswith(extension):
                    raw = raw[:-len(extension)]
                    break
            return raw + ".pn"
        if raw in WORKSPACE["packages"]:
            here = os.path.dirname(os.path.abspath(self.filename))
            entry = os.path.join(WORKSPACE["packages"][raw], "src", "index.pn")
            relative = os.path.relpath(entry, here).replace(os.sep, "/")
            if not relative.startswith("."):
                relative = "./" + relative
            return relative
        raise PortError("the package %r has no Pano module: only relative "
                        "imports, workspace packages and `pano:kit` are in the "
                        "port core" % raw,
                        line=token.line, construct="package import",
                        source=self.filename)

    def _import_named_specifiers(self):
        self.expect("{")
        names = []
        while not self.at_punct("}"):
            if (self.at_word("type") and self.peek(1).kind == "ident"
                    and self.peek(1).value != "as"):
                # `import { type X, Y }` names a type; only Y exists
                # at runtime.  `import { type } from "./m"` keeps `type`.
                self.next()
                self.next()
                if self.accept("as"):
                    alias = self.next()
                    if alias.kind != "ident":
                        self.refuse(alias, "an imported name")
                if not self.accept(","):
                    break
                continue
            item = self.next()
            if item.kind != "ident":
                self.refuse(item, "a destructured import")
            if self.accept("as"):
                alias = self.next()
                if alias.kind != "ident":
                    self.refuse(alias, "an imported name")
                if alias.value != item.value:
                    self.refuse(item, "a renamed import")
            names.append(item.value)
            if not self.accept(","):
                break
        self.expect("}")
        return names

    def import_statement(self):
        token = self.next()
        if self.at_punct("("):
            self.refuse(token, "a dynamic `import()`")
        if self.at_word("type"):
            self.skip_statement()
            return None
        if self.peek().kind == "str":
            path = self.module_path(self.next().value, token)
            self.accept(";")
            return ir.import_(path)
        if self.at_punct("*"):
            self.next()
            self.expect("as")
            alias = self.next()
            if alias.kind != "ident":
                self.refuse(alias, "a namespace name")
            self.expect("from")
            path = self.module_path(self.next().value, token)
            self.accept(";")
            self.top_names.add(alias.value)
            return ir.import_(path, alias=alias.value)
        if self.at_punct("{"):
            names = self._import_named_specifiers()
            self.expect("from")
            path = self.module_path(self.next().value, token)
            self.accept(";")
            if not names:
                return None
            self.top_names.update(names)
            return ir.import_(path, names=names)
        if self.peek().kind == "ident":
            default_name = self.next()
            named_names = []
            ns_alias = None
            if self.accept(","):
                if self.at_punct("{"):
                    named_names = self._import_named_specifiers()
                elif self.at_punct("*"):
                    self.next()
                    self.expect("as")
                    alias_tok = self.next()
                    if alias_tok.kind != "ident":
                        self.refuse(alias_tok, "a namespace name")
                    ns_alias = alias_tok.value
                else:
                    self.refuse(self.peek(), "a default import specifier")
            self.expect("from")
            path = self.module_path(self.next().value, token)
            self.accept(";")
            self.counter += 1
            def_alias = "__def_%d" % self.counter
            self.top_names.add(default_name.value)
            out = [
                ir.import_(path, alias=def_alias),
                ir.let(default_name.value,
                       ir.attr(ir.var(def_alias), "__default"),
                       mutable=False),
            ]
            if named_names:
                self.top_names.update(named_names)
                out.append(ir.import_(path, names=named_names))
            if ns_alias is not None:
                self.top_names.add(ns_alias)
                out.append(ir.let(ns_alias, ir.var(def_alias), mutable=False))
            return out
        self.refuse(token, "a default import")

    def export_statement(self):
        token = self.next()
        if self.at_word("default"):
            self.next()
            if self.at_word("async") and OPTIONS["lower_async"]:
                self.next()
            if self.at_word("function"):
                if self.peek(1).kind == "ident":
                    node = self.function()
                    return [node, ir.let("__default", ir.var(node["name"]),
                                         mutable=False, exported=True)]
                value = self.function_expression()
                self.accept(";")
                return ir.let("__default", value, mutable=False, exported=True)
            if self.at_word("class"):
                node = self.class_declaration(exported=False)
                return [node, ir.let("__default", ir.var(node["name"]),
                                     mutable=False, exported=True)]
            value = self.expression()
            self.accept(";")
            return ir.let("__default", value, mutable=False, exported=True)
        if self.at_word("type"):
            self.skip_statement()
            return None
        if self.at_punct("*"):
            self.next()
            if self.at_word("as"):
                self.refuse(token, "a namespace re-export")
            self.expect("from")
            path_token = self.next()
            path = self.module_path(path_token.value, token)
            self.accept(";")
            return ir.reexport(path, None)
        if self.at_punct("{"):
            self.next()
            names = []
            pairs = []
            while not self.at_punct("}"):
                if self.at_word("type"):
                    # `export { type X, Y }` names a type; only Y exists
                    # at runtime.
                    self.next()
                    item = self.next()
                    if self.accept("as"):
                        self.next()
                    if not self.accept(","):
                        break
                    continue
                item = self.next()
                if item.kind != "ident":
                    self.refuse(item, "an exported name")
                if self.accept("as"):
                    alias = self.next()
                    if alias.kind != "ident":
                        self.refuse(alias, "an exported name")
                    pairs.append([item.value, alias.value])
                else:
                    names.append(item.value)
                    pairs.append([item.value, item.value])
                if not self.accept(","):
                    break
            self.expect("}")
            if self.at_word("from"):
                self.next()
                path_token = self.next()
                path = self.module_path(path_token.value, token)
                self.accept(";")
                return ir.reexport(path, pairs)
            self.accept(";")
            self.export_names.update(names)
            for original, exported in pairs:
                if original != exported:
                    self.refuse(token, "a renamed export")
            return None
        if self.at_word("function"):
            node = self.function()
            node["exported"] = True
            return node
        if self.at_word("class"):
            return self.class_declaration(exported=True)
        if self.peek().kind == "ident" and self.peek().value in ("let", "const", "var"):
            node = self.declaration()
            items = node if isinstance(node, list) else [node]
            for item in items:
                item["exported"] = True
                self.top_names.add(item["name"])
            return node
        self.refuse(token, "an exported declaration")

    def skip_statement(self):
        """Skip the tokens of a declaration the core does not keep.

        A type-only import still names a module path, and the path is the
        end of it: stopping at a `;` instead would run past an import that
        is written without one and eat the rest of the file.
        """
        depth = 0
        while self.peek().kind != "eof":
            token = self.peek()
            if token.kind == "str" and depth == 0:
                self.next()
                self.accept(";")
                return
            if token.kind == "punct":
                if token.value in ("{", "(", "["):
                    depth += 1
                elif token.value in ("}", ")", "]"):
                    depth -= 1
                    if depth < 0:
                        return
                elif token.value == ";" and depth == 0:
                    self.next()
                    return
            self.next()

    # ---- types --------------------------------------------------------

    def class_declaration(self, exported=False):
        token = self.next()
        name = self.next()
        if name.kind != "ident":
            self.refuse(name, "an anonymous class")
        if self.at_word("extends"):
            self.refuse(self.peek(), "class inheritance")
        if self.at_word("implements"):
            self.refuse(self.peek(), "an `implements` clause")
        self.expect("{")
        fields = []
        methods = []
        while not self.at_punct("}"):
            if self.peek().kind == "eof":
                self.refuse(token, "an unterminated class")
            self.class_member(fields, methods)
        self.expect("}")
        constructor = next((item for item in methods
                            if item["name"] == "constructor"), None)
        if constructor is not None:
            fields = _fields_from_constructor(constructor, fields)
        node = ir.class_(name.value, fields, methods, exported)
        self.classes[name.value] = node
        return node

    def class_member(self, fields, methods):
        static = False
        while self.peek().kind == "ident" and self.peek().value in (
                "static", "private", "public", "protected", "readonly",
                "async", "override", "declare", "abstract"):
            word = self.next().value
            static = static or word == "static"
        token = self.peek()
        if token.kind == "ident" and token.value in ("get", "set") \
                and self.peek(1).kind == "ident" and self.peek(2).value == "(":
            self.refuse(token, "an accessor")
        if self.at_punct("#"):
            self.refuse(token, "a private field")
        name = self.next()
        if name.kind == "punct" and name.value == ";":
            return
        if name.kind != "ident":
            self.refuse(name, "a computed class member")
        if self.at_punct("("):
            self.next()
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
            saved_this = self.allow_this
            self.allow_this = True
            try:
                body = self.block()
            finally:
                self.allow_this = saved_this
            methods.append(ir.method_(name.value, params, body,
                                      static=static))
            return
        if self.at_punct(":"):
            self.refuse(self.peek(), "a TypeScript field type")
        default = None
        if self.accept("="):
            default = self.expression()
        self.accept(";")
        fields.append(ir.field(name.value, default, mutable=not static))

    # ---- statements the core lowers ------------------------------------

    def try_statement(self):
        token = self.next()
        body = self.block()
        name = None
        handler = []
        final = None
        if self.accept("catch"):
            if self.at_punct("("):
                self.next()
                item = self.next()
                if item.kind != "ident":
                    self.refuse(item, "a destructured catch binding")
                name = item.value
                while not self.at_punct(")") and self.peek().kind != "eof":
                    self.next()
                self.expect(")")
            handler = self.block()
        if self.accept("finally"):
            final = self.block()
        if not handler and final is None:
            self.refuse(token, "a `try` without `catch` or `finally`")
        return ir.try_(body, name, handler, final)

    def throw_statement(self):
        self.next()
        value = self.expression()
        self.accept(";")
        return ir.throw(value)

    def do_statement(self):
        token = self.next()
        body = self.body()
        if not self.accept("while"):
            self.refuse(token, "a `do` without `while`")
        self.expect("(")
        cond = self.expression()
        self.expect(")")
        self.accept(";")
        return ir.while_(ir.bool_(True),
                         list(body) + [ir.if_(ir.un_("not", cond), [ir.break_()])])

    def switch_statement(self):
        """A `switch` over literals becomes the `if` chain it already is."""
        token = self.next()
        self.expect("(")
        subject = self.expression()
        self.expect(")")
        self.expect("{")
        cases = []
        default = None
        pending = []
        while not self.at_punct("}"):
            if self.peek().kind == "eof":
                self.refuse(token, "an unterminated switch")
            if self.accept("case"):
                value = self.expression()
                self.expect(":")
                pending.append(value)
                continue
            if self.accept("default"):
                self.expect(":")
                default = self.block_until_case()
                continue
            body = self.block_until_case()
            if pending:
                cases.append((pending, body))
                pending = []
            else:
                self.refuse(token, "a statement outside a `case`")
        self.expect("}")
        if pending:
            cases.append((pending, []))
        if not cases and default is None:
            self.refuse(token, "an empty `switch`")
        self.counter += 1
        subject_name = "__switch_%d" % self.counter
        chain = default or []
        for values, body in reversed(cases):
            test = None
            for value in values:
                check = ir.bin_("==", ir.var(subject_name), value)
                test = check if test is None else ir.bin_("or", test, check)
            chain = [ir.if_(test, body, chain)]
        return [ir.let(subject_name, subject, mutable=False)] + chain

    def block_until_case(self):
        body = []
        while not (self.at_punct("}") or self.at_word("case")
                   or self.at_word("default")):
            if self.peek().kind == "eof":
                self.refuse(self.peek(), "an unterminated `case`")
            item = self.statement()
            if item is None:
                continue
            if isinstance(item, list):
                body.extend(item)
            else:
                body.append(item)
        if body and body[-1].get("k") not in ("break", "return", "throw"):
            self.refuse(self.peek(), "a `case` that falls through")
        if body and body[-1].get("k") == "break":
            body = body[:-1]
        return body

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

    def body(self):
        """The body of a control statement: a block, or one statement."""
        if self.at_punct("{"):
            return self.block()
        item = self.statement()
        if item is None:
            return []
        return item if isinstance(item, list) else [item]

    def if_(self):
        self.next()
        self.expect("(")
        cond = self.expression()
        self.expect(")")
        then = self.body()
        otherwise = None
        if self.accept("else"):
            if self.at_word("if"):
                otherwise = [self.if_()]
            else:
                otherwise = self.body()
        return ir.if_(cond, then, otherwise)

    def while_(self):
        self.next()
        self.expect("(")
        cond = self.expression()
        self.expect(")")
        return ir.while_(cond, self.body())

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
            return ir.for_(name, iterable, self.body())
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
        body = self.body()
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
            if name.kind != "ident":
                self.refuse(name, "a destructuring pattern")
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
                and self.peek(1).value == "." and self.peek(2).value in
                ("log", "error", "warn", "info", "debug")):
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
                or self.at_punct("/=") or self.at_punct("%=") or self.at_punct("**="):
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
            self.next()
            when_true = self.expression(0)
            self.expect(":")
            when_false = self.expression(0)
            return ir.cond(left, when_true, when_false)
        return left

    def _nullish(self, left, right):
        self.counter += 1
        tmp = "__nullish_%d" % self.counter
        return ir.call(
            ir.lambda_(
                [ir.param(tmp)],
                [
                    ir.if_(ir.bin_("!=", ir.var(tmp), ir.null()),
                           [ir.ret(ir.var(tmp))]),
                    ir.ret(right),
                ],
            ),
            [left],
        )

    def binary(self, token, left, right):
        op = token.value
        if op == "??":
            return self._nullish(left, right)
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
            self.next()
            target = self.next()
            if target.kind != "ident":
                self.refuse(target, "a `new` over an expression")
            if target.value in BUILTIN_OBJECTS and target.value != "Set":
                self.refuse(target, "`new %s`" % target.value)
            args = []
            if self.accept("("):
                while not self.at_punct(")"):
                    args.append(self.expression())
                    if not self.accept(","):
                        break
                self.expect(")")
            if target.value == "Set":
                return self.postfix(ir.call(ir.var("set"), args))
            return self.postfix(ir.new(target.value, args))
        if token.kind == "ident" and token.value == "yield":
            self.next()
            self.accept("*")
            if (self.at_punct(";") or self.at_punct("}") or self.at_punct(")")
                    or self.at_punct("]") or self.at_punct(",")
                    or self.peek().kind == "eof"
                    or self.peek().line > token.line):
                return ir.yield_(None)
            return ir.yield_(self.expression())
        if token.kind == "ident" and token.value == "await":
            if not OPTIONS["lower_async"]:
                self.refuse(token, "an `await` expression")
            self.next()
            return self.unary()
        if token.kind == "ident" and token.value == "async" \
                and OPTIONS["lower_async"]:
            self.next()
            if self.at_word("function"):
                return self.function_expression()
            return self.arrow() if self._arrow_ahead() else self.unary()
        return self.postfix(self.primary())

    def _wrap_null_guard(self, base, body_expr, tmp):
        return ir.call(
            ir.lambda_(
                [ir.param(tmp)],
                [
                    ir.if_(ir.bin_("==", ir.var(tmp), ir.null()),
                           [ir.ret(ir.null())]),
                    ir.ret(body_expr),
                ],
            ),
            [base],
        )

    def _call_args(self):
        self.expect("(")
        args = []
        while not self.at_punct(")"):
            args.append(self.expression())
            if not self.accept(","):
                break
        self.expect(")")
        return args

    def _postfix_step(self, expr):
        if self.at_punct("("):
            return ir.call(expr, self._call_args())
        if self.at_punct("["):
            self.next()
            index = self.expression()
            self.expect("]")
            return ir.index(expr, index)
        if self.at_punct("."):
            self.next()
            name = self.next()
            if name.kind != "ident":
                self.refuse(name, "a computed member name")
            if name.value == "length":
                return ir.method(expr, "len", [])
            if self.at_punct("("):
                return self.method(expr, name, self._call_args())
            if expr.get("k") == "this":
                return ir.attr(expr, name.value)
            return ir.index(expr, ir.str_(name.value))
        return None

    def _optional_chain(self, base):
        """Lower `base?.step...` with short-circuiting and single evaluation."""
        self.next()  # consume `?.`
        self.counter += 1
        tmp = "__opt_%d" % self.counter
        target = ir.var(tmp)
        if self.at_punct("["):
            self.next()
            index = self.expression()
            self.expect("]")
            inner = ir.index(target, index)
        elif self.at_punct("("):
            inner = ir.call(target, self._call_args())
        else:
            name = self.next()
            if name.kind != "ident":
                self.refuse(name, "a computed member name")
            if name.value == "length":
                inner = ir.method(target, "len", [])
            elif self.at_punct("("):
                inner = self.method(target, name, self._call_args())
            else:
                inner = ir.index(target, ir.str_(name.value))
        while True:
            if self.at_punct("?."):
                inner = self._optional_chain(inner)
                break
            nxt = self._postfix_step(inner)
            if nxt is None:
                break
            inner = nxt
        return self._wrap_null_guard(base, inner, tmp)

    def postfix(self, expr):
        while True:
            if self.at_punct("?."):
                expr = self._optional_chain(expr)
                continue
            nxt = self._postfix_step(expr)
            if nxt is not None:
                expr = nxt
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
                   "indexOf": "index_of",
                   "charAt": "char_at",
                   "map": "map", "filter": "filter", "reduce": "reduce",
                   "find": "find", "findIndex": "find_index",
                   "some": "any", "every": "all",
                   "forEach": "each", "reverse": "reverse", "sort": "sort",
                   "shift": "shift", "splice": "splice"}
        spelled = mapping.get(name.value)
        if spelled is None:
            # A method name the JavaScript library has is kept as written:
            # the receiver may be an object that carries its own method
            # (`headers.set`, `stream.on`, an effect's `.pipe`), and the
            # runtime refuses only if the receiver has no such method.
            spelled = name.value
        return ir.method(receiver, spelled, args)

    def function_expression(self):
        """`function (a) { ... }` is a value: the core's lambda.

        A name on the expression is how the function calls itself, so a body
        that uses it is refused rather than written without its recursion.
        A `*` after `function` makes the function a generator.
        """
        token = self.next()
        generator = bool(self.accept("*"))
        name = None
        if self.peek().kind == "ident":
            name = self.next().value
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
        self.in_lambda += 1
        saved_this = self.allow_this
        self.allow_this = False
        try:
            body = self.block()
        finally:
            self.in_lambda -= 1
            self.allow_this = saved_this
        if name is not None:
            for node in ir.walk(body):
                if isinstance(node, dict) and node.get("k") == "var" \
                        and node["name"] == name:
                    self.refuse(token, "a recursive function expression")
        return ir.lambda_(params, body, generator=generator)

    def _arrow_ahead(self):
        """Is the value at this position the head of an arrow function?"""
        if self.peek().kind == "ident":
            following = self.peek(1)
            return following.kind == "punct" and following.value == "=>"
        if not self.at_punct("("):
            return False
        depth = 0
        index = 0
        while True:
            token = self.peek(index)
            if token.kind == "eof":
                return False
            if token.kind == "punct":
                if token.value in ("(", "[", "{"):
                    depth += 1
                elif token.value in (")", "]", "}"):
                    depth -= 1
                    if depth == 0:
                        following = self.peek(index + 1)
                        return (following.kind == "punct"
                                and following.value == "=>")
            index += 1

    def arrow(self):
        params = []
        if self.peek().kind == "ident":
            params.append(ir.param(self.next().value))
        else:
            self.expect("(")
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
        self.expect("=>")
        self.in_lambda += 1
        try:
            if self.at_punct("{"):
                body = self.block()
            else:
                body = [ir.ret(self.expression())]
        finally:
            self.in_lambda -= 1
        return ir.lambda_(params, body)

    def primary(self):
        if self._arrow_ahead():
            return self.arrow()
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
            if token.value == "JSON":
                return self.json()
            if token.value == "Number":
                return self.number_object()
            if token.value == "Date":
                return self.date()
            if token.value == "process":
                return self.process()
            if token.value == "Symbol":
                return self.symbol()
            if token.value in ("Pano", "Deno", "globalThis", "window",
                               "document", "require", "module", "exports"):
                self.refuse(token, "the host object `%s`" % token.value)
            if token.value == "Object":
                self.expect(".")
                name = self.next()
                if name.value not in ("keys", "values"):
                    self.refuse(name, "`Object.%s`" % name.value)
                self.expect("(")
                argument = self.expression()
                self.expect(")")
                return ir.method(argument, name.value, [])
            if token.value in ("function",):
                return self.function_expression()
            if token.value in ("class", "new"):
                self.refuse(token, "a `%s` expression" % token.value)
            if token.value == "this":
                if not self.allow_this:
                    self.refuse(token, "`this` outside a method")
                return ir.this()
            return ir.var(token.value)
        if token.kind == "punct" and token.value == "(":
            expr = self.expression()
            self.expect(")")
            return expr
        if token.kind == "punct" and token.value == "[":
            items = []
            has_spread = False
            while not self.at_punct("]"):
                if self.accept("..."):
                    has_spread = True
                    items.append(("spread", self.expression()))
                else:
                    items.append(("item", self.expression()))
                if not self.accept(","):
                    break
            self.expect("]")
            if not has_spread:
                return ir.list_([val for _, val in items])
            return self._lower_array_spread(items)
        if token.kind == "punct" and token.value == "{":
            elements = []
            has_spread = False
            while not self.at_punct("}"):
                if self.accept("..."):
                    has_spread = True
                    elements.append(("spread", self.expression()))
                    if not self.accept(","):
                        break
                    continue
                key = self.next()
                if key.kind == "ident":
                    key_node = ir.str_(key.value)
                    if self.at_punct("("):
                        self.next()
                        params = [ir.param("self")]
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
                        saved_this = self.allow_this
                        self.allow_this = True
                        self.in_lambda += 1
                        try:
                            body = self.block()
                        finally:
                            self.in_lambda -= 1
                            self.allow_this = saved_this
                        elements.append(("entry", key_node, ir.lambda_(
                            params, body, method=True)))
                        if not self.accept(","):
                            break
                        continue
                    if self.at_punct(",") or self.at_punct("}"):
                        elements.append(("entry", key_node, ir.var(key.value)))
                        if not self.accept(","):
                            break
                        continue
                elif key.kind == "str":
                    key_node = ir.str_(key.value)
                elif key.kind == "num":
                    key_node = ir.str_(str(key.value))
                else:
                    self.refuse(key, "a computed object key")
                self.expect(":")
                elements.append(("entry", key_node, self.expression()))
                if not self.accept(","):
                    break
            self.expect("}")
            if not has_spread:
                return ir.dict_([(k, v) for _, k, v in elements])
            return self._lower_object_spread(elements)
        self.refuse(token, "the token `%s`" % (token.value or "end of file"))

    def _lower_array_spread(self, items):
        self.counter += 1
        out = "__spread_%d" % self.counter
        body = [ir.let(out, ir.list_([]), mutable=False)]
        for kind, val in items:
            if kind == "spread":
                self.counter += 1
                item = "__item_%d" % self.counter
                body.append(ir.for_(item, val, [
                    ir.expr(ir.method(ir.var(out), "push", [ir.var(item)]))
                ]))
            else:
                body.append(ir.expr(ir.method(ir.var(out), "push", [val])))
        body.append(ir.ret(ir.var(out)))
        return ir.call(ir.lambda_([], body), [])

    def _lower_object_spread(self, elements):
        self.counter += 1
        out = "__spread_%d" % self.counter
        body = [ir.let(out, ir.dict_([]), mutable=False)]
        for item in elements:
            if item[0] == "spread":
                self.counter += 1
                src = "__src_%d" % self.counter
                key = "__k_%d" % self.counter
                body.append(ir.let(src, item[1], mutable=False))
                body.append(ir.if_(
                    ir.bin_("!=", ir.var(src), ir.null()),
                    [ir.for_(key, ir.var(src), [
                        ir.assign(ir.index(ir.var(out), ir.var(key)),
                                  ir.index(ir.var(src), ir.var(key)))
                    ])],
                ))
            else:
                _, key_node, val_node = item
                body.append(ir.assign(ir.index(ir.var(out), key_node), val_node))
        body.append(ir.ret(ir.var(out)))
        return ir.call(ir.lambda_([], body), [])

    def json(self):
        """`JSON.stringify` and `JSON.parse` are Pano's `json_stringify`/`json_parse`."""
        self.next()  # the dot
        name = self.next()
        mapping = {"stringify": "json_stringify", "parse": "json_parse"}
        spelled = mapping.get(name.value)
        if spelled is None:
            self.refuse(name, "`JSON.%s`" % name.value)
        self.expect("(")
        args = []
        while not self.at_punct(")"):
            args.append(self.expression())
            if not self.accept(","):
                break
        self.expect(")")
        return ir.call(ir.var(spelled), args)

    def date(self):
        """`Date.now()` is Pano's `now_ms()`; a Date value is not in the core."""
        self.next()  # the dot
        name = self.next()
        if name.value != "now":
            self.refuse(name, "`Date.%s`" % name.value)
        self.expect("(")
        self.expect(")")
        return ir.call(ir.var("now_ms"), [])

    def symbol(self):
        """`Symbol.for("x")` is a registered name; Pano has no symbol type.

        A registered symbol is a stable identity, so it is written as a
        string with a reserved prefix: the same `for` call gives the same
        value, and a dictionary keyed by it reads the same entry.  The
        well-known symbols (`Symbol.iterator`, ...) get the same kind of
        name; a fresh `Symbol("x")` has no stable spelling and is refused.
        """
        self.next()  # the dot
        name = self.next()
        if name.value == "for":
            self.expect("(")
            argument = self.expression()
            self.expect(")")
            return ir.bin_("+", ir.str_("@@symbol:"), argument)
        if name.value == "keyFor":
            self.expect("(")
            argument = self.expression()
            self.expect(")")
            return ir.method(argument, "slice", [ir.int_(9)])
        if name.value in ("iterator", "asyncIterator", "asyncDispose",
                          "dispose", "hasInstance", "toPrimitive",
                          "toStringTag"):
            return ir.str_("@@symbol:" + name.value)
        self.refuse(name, "`Symbol.%s`" % name.value)

    def process(self):
        """`process.env.X` is `getenv("X")`; the rest of the host is not Pano."""
        self.next()  # the dot
        name = self.next()
        if name.value == "env":
            if self.at_punct("."):
                self.next()
                key = self.next()
                return ir.call(ir.var("getenv"), [ir.str_(key.value)])
            if self.at_punct("["):
                self.next()
                key = self.next()
                self.expect("]")
                if key.kind != "str":
                    self.refuse(key, "a computed environment name")
                return ir.call(ir.var("getenv"), [ir.str_(key.value)])
            self.refuse(name, "the whole `process.env` object")
        if name.value == "exit":
            self.expect("(")
            argument = self.expression()
            self.expect(")")
            return ir.call(ir.var("exit"), [argument])
        if name.value == "argv":
            return ir.call(ir.var("args"), [])
        self.refuse(name, "`process.%s`" % name.value)

    def number_object(self):
        """`Number.isInteger`, `Number.MAX_SAFE_INTEGER` and the rest."""
        self.next()  # the dot
        name = self.next()
        constants = {"MAX_SAFE_INTEGER": "9007199254740991",
                     "MIN_SAFE_INTEGER": "-9007199254740991"}
        if name.value in constants:
            return ir.int_(int(constants[name.value]))
        helpers = {"isInteger": "__pano_is_integer",
                   "isSafeInteger": "__pano_is_safe_integer",
                   "isFinite": "__pano_is_finite",
                   "isNaN": "__pano_is_nan"}
        if name.value in helpers:
            self.expect("(")
            argument = self.expression()
            self.expect(")")
            return ir.call(ir.var(helpers[name.value]), [argument])
        if name.value == "parseInt":
            self.expect("(")
            argument = self.expression()
            if self.accept(","):
                self.expression()
            self.expect(")")
            return ir.call(ir.var("int"), [argument])
        self.refuse(name, "`Number.%s`" % name.value)

    def math(self):
        self.next()  # the dot
        name = self.next()
        mapping = {"floor": "floor", "abs": "abs", "min": "min", "max": "max",
                   "pow": "pow", "sqrt": "sqrt", "round": "round",
                   "ceil": "ceil", "trunc": "trunc", "sign": "sign"}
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
        if spelled in ("min", "max"):
            return ir.call(ir.var(spelled), [ir.list_(args)])
        return ir.call(ir.var(spelled), args)


def _fields_from_constructor(constructor, fields):
    """The fields a constructor writes, in the order it writes them.

    A field the class body declares keeps the place it was declared in; a
    field that only the constructor mentions joins at the front, because
    the constructor is what fixes the order the value is built in.
    """
    declared = {item["name"] for item in fields}
    found = []
    for statement in constructor["body"]:
        if statement.get("k") != "assign":
            continue
        target = statement["target"]
        if target.get("k") == "attr" and target["obj"].get("k") == "this":
            name = target["name"]
            if name not in declared:
                found.append(ir.field(name))
                declared.add(name)
    return found + list(fields)


def read(source, filename="<source>"):
    if filename.endswith((".ts", ".tsx")):
        source = strip_types(source, filename)
    tokens = Lexer(source, filename).run()
    return Parser(tokens, filename).program()


DECLARATION = re.compile(r"^\s*(export\s+)?(declare\s+)?(let|const|var)\s+"
                         r"[A-Za-z_$][\w$]*\s*:")
ANNOTATION = re.compile(r":\s*[A-Za-z_$][\w$.]*(?:<[^<>]*>)?[\w$.\[\]|&, ]*?(?=\s*[=,);{]|$)")
RETURN_TYPE = re.compile(r"\)\s*:\s*(?:\{[^{}]*\}|[^;{}()\n]*?)(?=\s*(?:\{|=>))")


def _mask_literals(source):
    """Hide string and comment text from the annotation stripper.

    The stripper works with regular expressions over the program text, and a
    string is program text too: `"Signed in as ${name}"` has the word `as`,
    `"a: b"` has a colon and `/` in a comment can open a block.  Every
    literal and comment is replaced by a placeholder that keeps its quotes
    and newlines, so the line numbers and the token stream survive, and the
    original text is put back after the stripping.
    """
    out = []
    hidden = []
    at = 0
    length = len(source)

    def hide(text):
        index = len(hidden)
        padded = "\x01%d\x02" % index + "\n" * text.count("\n")
        hidden.append((padded, text))
        return padded

    while at < length:
        char = source[at]
        if char == "/" and source.startswith("//", at):
            end = source.find("\n", at)
            if end == -1:
                end = length
            out.append(hide(source[at:end]))
            at = end
            continue
        if char == "/" and source.startswith("/*", at):
            end = source.find("*/", at + 2)
            end = length if end == -1 else end + 2
            out.append(hide(source[at:end]))
            at = end
            continue
        if char in ("'", '"'):
            quote = char
            at += 1
            start = at
            while at < length:
                if source[at] == "\\":
                    at += 2
                    continue
                if source[at] == quote or source[at] == "\n":
                    break
                at += 1
            inner = source[start:at]
            if at < length and source[at] == quote:
                at += 1
            out.append(quote + hide(inner) + quote)
            continue
        if char == "`":
            at += 1
            start = at
            while at < length:
                if source[at] == "\\":
                    at += 2
                    continue
                if source[at] == "`":
                    break
                at += 1
            inner = source[start:at]
            if at < length:
                at += 1
            out.append("`" + hide(inner) + "`")
            continue
        out.append(char)
        at += 1
    return "".join(out), hidden


def strip_types(source, filename="<typescript>"):
    """Drop the annotations TypeScript adds, keeping the program.

    `let x: number = 1` becomes `let x = 1`, `function f(a: string): void`
    becomes `function f(a)`, and `interface`/`type` blocks are removed.
    An `import` or a re-export line is left alone: the `as` in
    `import * as ns from "x"` is a binding, not a cast, and the braces hold
    names, not types.

    A colon is not always an annotation: `{ bgBase: slate[900] }` is an
    entry of an object literal and `a ? b : c` is a choice.  So the colon is
    only taken as a type inside a declaration, inside a parameter list, or
    after the `)` that closes one -- and never inside the braces of a value.
    """
    source, hidden = _mask_literals(source)
    source = _strip_type_imports(source)
    source = _strip_in_parens(source)
    lines = []
    skip_depth = 0
    skipping = False
    in_module_specifiers = False
    specifier_depth = 0
    parens = 0
    braces = 0
    class_at = None
    for line in source.split("\n"):
        stripped = line.strip()
        if skipping:
            skip_depth += line.count("{") - line.count("}")
            tail = stripped.rstrip()
            if skip_depth <= 0 and not tail.endswith(("|", ",", "=", "&",
                                                      "(", "<", "=>")):
                skipping = False
                skip_depth = 0
            lines.append("")
            continue
        if in_module_specifiers:
            specifier_depth += line.count("{") - line.count("}")
            if specifier_depth <= 0:
                in_module_specifiers = False
                specifier_depth = 0
            lines.append(line)
            continue
        if re.match(r"^(export\s+)?(declare\s+)?(interface|type)\s+\w+", stripped):
            skip_depth = line.count("{") - line.count("}")
            tail = stripped.rstrip()
            skipping = skip_depth > 0 or tail.endswith(("|", ",", "=", "&",
                                                        "(", "<", "=>"))
            lines.append("")
            continue
        if re.match(r"^(export\s+)?(const\s+)?enum\s+\w+", stripped):
            raise PortError("an enum is not in the port core", construct="enum",
                            source=filename)
        if (re.match(r"^import\b", stripped)
                or re.match(r"^export\s*\{", stripped)
                or re.match(r"^export\s*\*", stripped)
                or (re.match(r"^export\b", stripped) and " from " in line)):
            depth = line.count("{") - line.count("}")
            if depth > 0:
                in_module_specifiers = True
                specifier_depth = depth
            lines.append(line)
            continue
        text = line
        declaration = DECLARATION.match(text) is not None
        if re.match(r"^(export\s+)?(default\s+)?class\s+\w+", stripped):
            class_at = braces + line.count("{") - line.count("}")
        elif class_at is not None and braces < class_at:
            class_at = None
        field = (class_at is not None and braces >= class_at
                 and re.match(r"^\s*(?:(?:static|readonly|private|public|"
                              r"protected|declare|override|abstract)\s+)*"
                              r"[A-Za-z_$][\w$]*\s*[?:]\s*", text) is not None)
        if declaration or field:
            text = ANNOTATION.sub("", text, count=1)
        text = RETURN_TYPE.sub(")", text)
        text = re.sub(r"\bas\s+[A-Za-z_$][\w$.<>\[\]|&]*", "", text)
        text = re.sub(r"\bsatisfies\s+[A-Za-z_$][\w$.<>\[\]|&]*", "", text)
        text = re.sub(r"<[A-Za-z_$][\w,\s]*>(?=\()", "", text)
        lines.append(text)
        braces += text.count("{") - text.count("}")
        parens += text.count("(") - text.count(")")
    result = "\n".join(lines)
    for placeholder, original in hidden:
        result = result.replace(placeholder, original)
    return result


def _blank_lines(match):
    return "\n" * match.group(0).count("\n")


def _strip_type_imports(source):
    """Remove type-only imports while keeping line numbers aligned.

    `import type { A } from "x"` names nothing at runtime, so the whole
    statement becomes blank lines.  Value imports with inline `type`
    specifiers (`import { type A, B } from "x"`) are handled in
    `Parser.import_statement()` where the token structure is known.
    """
    source = re.sub(r"^[ \t]*import\s+type\b[^;]*?from\s*[\"'][^\"']*[\"']\s*;?",
                    _blank_lines, source, flags=re.MULTILINE)
    source = re.sub(r"^[ \t]*import\s+type\s*\{[^}]*\}\s*;?",
                    _blank_lines, source, flags=re.MULTILINE)
    return source


def _strip_in_parens(source):
    """Remove the annotations of parameter lists, and only those.

    A colon is an annotation only at the top level of the parentheses and
    outside a ternary expression: inside `{ ... }` or `[ ... ]` it is an
    object entry or a computed key, and after `?` it closes a ternary.
    Nested parentheses are stripped recursively so callback types and
    inner calls stay clean.
    """
    out = []
    at = 0
    length = len(source)
    while at < length:
        char = source[at]
        if char == "(":
            inner, end = _strip_paren_body(source, at + 1)
            out.append("(" + inner + ")")
            at = end
            continue
        out.append(char)
        at += 1
    return "".join(out)


def _strip_paren_body(source, at):
    """Scan from right after `(` through the matching `)`."""
    out = []
    depth = 0
    ternary = 0
    length = len(source)
    while at < length:
        char = source[at]
        if char == ")" and depth == 0:
            return "".join(out), at + 1
        if char == "(":
            inner, end = _strip_paren_body(source, at + 1)
            out.append("(" + inner + ")")
            at = end
            continue
        if char in "{[":
            depth += 1
            out.append(char)
            at += 1
            continue
        if char in "}]":
            depth = max(0, depth - 1)
            out.append(char)
            at += 1
            continue
        if char == "?" and depth == 0:
            if ((source.startswith("?.", at)
                 and not (at + 2 < length and source[at + 2].isdigit()))
                    or source.startswith("??", at)):
                out.append(source[at:at + 2])
                at += 2
                continue
            probe = at + 1
            while probe < length and source[probe] in " \t":
                probe += 1
            if probe < length and source[probe] == ":":
                at = probe
                continue
            ternary += 1
            out.append(char)
            at += 1
            continue
        if char == ":" and depth == 0:
            if ternary > 0:
                ternary -= 1
                out.append(char)
                at += 1
                continue
            at += 1
            skip = 0
            while at < length:
                if source.startswith("=>", at):
                    at += 2
                    continue
                current = source[at]
                if current in "<([{":
                    skip += 1
                elif current in ">)]}":
                    if skip == 0:
                        break
                    skip -= 1
                elif current in ",=" and skip == 0:
                    break
                at += 1
            continue
        out.append(char)
        at += 1
    return "".join(out), at


def _strip_import_types(line):
    """`import { type A, B }` keeps only `B`.

    A type-only specifier names nothing at runtime, so it is removed from
    the list rather than leaving the word `type` behind: the module on the
    other side does not export it, and a runtime import of it would fail.
    """
    if "{" not in line or "}" not in line:
        return line
    head, _, rest = line.partition("{")
    body, _, tail = rest.rpartition("}")
    parts = body.split(",")
    kept = [part for part in parts
            if not re.match(r"^\s*type\s+[A-Za-z_$]", part)]
    if not any(part.strip() for part in kept):
        return ""
    return head + "{" + ",".join(kept) + "}" + tail
