"""The IR written as TypeScript.

The same program as the JavaScript backend with the types written down:
`any` at every boundary, because the core is dynamically typed and a port
that guessed `number` where the value is a string would not compile.
"""

from __future__ import annotations

from .javascript import JavaScriptBackend, PRELUDE as JS_PRELUDE

PRELUDE = JS_PRELUDE.replace("(v) =>", "(v: any): any =>") \
                     .replace("(...args) =>", "(...args: any[]): void =>") \
                     .replace("(a, b) =>", "(a: any, b: any): any =>") \
                     .replace("const __range = (a: any, b: any): any =>", "const __range = (a: any, b: any): any[] =>")


class TypeScriptBackend(JavaScriptBackend):
    name = "typescript"
    extension = ".ts"
    label = "TypeScript"
    notes = "ES2020 with `any` at the boundaries; runs through `tsc` or `tsx`"

    def emit(self, program, options=None):
        options = options or {}
        from ..emit import Writer

        writer = Writer("  ")
        if options.get("header", True):
            writer.line("// Ported to TypeScript by `pano port`.")
            writer.line()
        if self.features(program):
            writer.line(PRELUDE.rstrip())
            writer.line()
        for statement in program:
            self.stmt(writer, statement)
        return writer.text()

    def decl(self):
        return "let"

    def param(self, item):
        if item.get("default") is not None:
            return "%s: any = %s" % (item["name"], self.expr(item["default"]))
        return "%s: any" % item["name"]

    def fn(self, writer, node):
        writer.line("function %s(%s): any {" % (node["name"], self.params(node)))
        writer.push()
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        writer.line("}")


BACKEND = TypeScriptBackend()
