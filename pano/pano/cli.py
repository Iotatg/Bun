import contextlib
import io
import json
import os
import sys

from .lexer import Lexer
from .parser import Parser
from .checker import Checker
from .interpreter import Interpreter
from .compiler import Compiler
from .vm import VM
from .selfhost import run_front_end
from .values import stringify, ReturnSignal, canonical_dump
from .errors import PanoError, PanoRuntimeError, format_error
from . import ast
from . import docs
from . import types

USAGE = """Pano programming language

Usage:
  pano <file.pn>                  run a Pano program
  pano run [--sandbox <m.json>] [--cache] <file.pn>  run a program (sandboxed/cached)
  pano -                           run a Pano program from the standard input
  pano --no-check <file.pn>       run without type checking
  pano --sandbox <manifest.json> <file.pn>  enforce capability manifest at runtime
  pano --cache <file.pn>          reuse cached VM bytecode
  pano --engine tree|vm|register|c|wasm|jit|antar <file.pn> choose the execution
                                  engine (default: vm)
  pano build <file.pn> [-o out] [--release]  compile to one native binary
  pano kit [family|module|test|demo]          the toolkit: list, browse, test, demo
  pano port [list]                            the languages a program can be ported between
  pano port to <lang> <file> [-o out]         Pano -> Python, Go, Java, Rust, ...
  pano port from <lang> <file> [-o out]       Python, JavaScript, Go, ... -> Pano
  pano port repo <dir> --to <lang> [--out d]  a whole project, with a report
  pano port check <file> [--run]              translate to every target, optionally run it
  pano --engine register --tier <file.pn> run with the superinstructions
  pano antar <file.pn> [--json|--dot|--verify|--stats]  show the control-flow graph
  pano raksha <file.pn> [--json|--dot|--verify|--stats|--explain]  static safety analysis
  pano check --raksha <file.pn>   type check plus the Raksha safety pass
  pano check --samanvay <file.pn> type check plus the Samanvay concurrency pass
  pano check --palan <file.pn>    type check plus the Palan resilience pass
  pano samanvay <file.pn> [--json|--dot|--verify|--stats|--explain]  concurrency report
  pano samanvay --run [--seed=N] <file.pn>   run under the deterministic scheduler
  pano samanvay --seeds=A:B <file.pn>        sweep seeds, report the first finding
  pano palan <file.pn> [--json|--dot|--verify|--stats|--explain]  resilience report
  pano palan --run [--seed=N] <file.pn>      run under the virtual clock
  pano palan --chaos=A:B <file.pn>           sweep seeds, one line per world
  pano --front-end python|pano <file.pn> choose the front end (default: python)
  pano --lang <code>|auto <file.pn>  write Pano in another language (see: pano langs)
  pano langs [--json]              list the language packs of the keywords
  pano reverse <binary> [procedure] reverse engineer any binary (via REA)
  pano repl [--json]               a session; with --json it speaks JSON-RPC
  pano api [--json]                list the builtin signatures
  pano doc [<symbol>] [--json]     show the documentation
  pano test [--json] [--engine <eng>] run the golden corpus
  pano test --doc [<symbol>]       run the documentation examples
  pano check [--json] <file.pn>   type check a file without running it
  pano explain [--json] [--raksha|--samanvay|--palan] <file.pn>  unified AI/human report
  pano verify [--json] <file.pn>  run syntax, type, safety, concurrency & resilience checks
  pano oracle [--json] <file.pn>  compare output across tree, vm, register, tier & c engines
  pano syntax                      one-screen reference of Pano's own syntax
  pano mcp                         run native MCP stdio server over JSON-RPC 2.0
  pano lsp                         run native LSP stdio server (Content-Length framed)
  pano compile [--profile] <file>  show the bytecode, or profile the run
  pano version [--short]           print the semantic version
  pano fmt [--check] <file.pn>    format a file, or check its formatting
  pano lint [--json] <file.pn>    report unused bindings
  pano pkg init|list|lock|verify|search|install   local package manager
  pano doc --html <out.html>       write a browsable API page
  pano doc <module> --exports      list the exports of a module
  pano compile --cache <file>      cache compiled bytecode
  pano check --cycles <file>       find cyclic imports
  pano startup | engines | parallel   measure the runtime
  pano changelog | ci | release | coverage | fuzz | bench | audit | doctor
  pano maturity [--run]            the 100-capability maturity probe
  pano originality [--json]        the lexical overlap and Pano's own forms
  pano                             start the interactive REPL
  pano -h | --help                 show this help
"""


def run_source(source, filename="<stdin>", check=True, engine="vm",
               program_args=None, tier=False, lang=None,
               sandbox_policy=None, cache=False):
    if lang == "auto":
        from . import langpacks
        lang = langpacks.detect_auto(source)
    tokens = Lexer(source, lang=lang).tokenize()
    program = Parser(tokens).parse()
    base_dir = os.path.dirname(os.path.abspath(filename))
    if check:
        Checker().check(program, base_dir=base_dir)
    if sandbox_policy is not None:
        from . import sandbox
        sandbox.enter(sandbox_policy)
    try:
        if engine == "register":
            from .regcompile import registerize
            from .regfuse import fuse
            from .regverify import verify_program
            from .regvm import RegisterVM
            vm = RegisterVM(program_args)
            code = Compiler(filename, source).compile_program(program)
            code = registerize(code)
            verify_program(code)
            if tier:
                code = fuse(code)
                verify_program(code)
            vm.run(code, base_dir=base_dir)
            return vm.globals
        if engine == "c":
            return _run_with_c_backend(source, filename, program, program_args,
                                       base_dir)
        if engine == "wasm":
            from . import wasm, wasmvm
            data = wasm.compile_program(program, filename)
            wasmvm.run_module(wasmvm.decode(data), "main")
            return {}
        if engine == "jit":
            from .jit import run_program
            run_program(program, filename)
            return {}
        if engine == "antar":
            from .antar import run_program as run_antar
            run_antar(program, filename, program_args, base_dir=base_dir)
            return {}
        if engine == "vm":
            vm = VM(program_args)
            code = None
            use_cache = cache and filename != "<stdin>"
            if use_cache:
                from . import toolchain
                code = toolchain.load_cached_bytecode(filename, source)
            if code is None:
                code = Compiler(filename, source).compile_program(program)
                if use_cache:
                    from . import toolchain
                    toolchain.save_cached_bytecode(filename, source, code)
            vm.run(code, base_dir=base_dir)
            return vm.globals
        interpreter = Interpreter(program_args)
        interpreter.run(program, base_dir=base_dir)
        return interpreter.globals
    finally:
        if sandbox_policy is not None:
            from . import sandbox
            sandbox.leave()


class NativeExit(Exception):
    """A program of the native backend ended with a status.

    The program of the backend has already printed its own error, so the
    command line must not print a second one.
    """

    def __init__(self, status):
        super().__init__(status)
        self.status = status


def _run_with_c_backend(source, filename, program, program_args, base_dir):
    """Run a program with the native backend."""
    from .cbackend import (build_binary, check_builtins, cleanup, is_cached,
                            run_binary)
    from .regcompile import registerize
    from .regverify import verify_program

    check_builtins(program)
    code = Compiler(filename, source).compile_program(program)
    code = registerize(code)
    verify_program(code)
    binary, directory = build_binary(code, filename, source=source)
    try:
        result = run_binary(binary, program_args or [], filename)
    finally:
        if not is_cached(directory):
            cleanup(directory)
    if result.returncode != 0:
        raise NativeExit(result.returncode)
    return {}


def run_file(path, check=True, engine="vm", front_end="python",
             program_args=None, tier=False, lang=None,
             sandbox_policy=None, cache=False):
    if path == "-":
        source = sys.stdin.read()
        try:
            run_source(source, filename="<stdin>", check=check, engine=engine,
                       program_args=program_args, tier=tier, lang=lang,
                       sandbox_policy=sandbox_policy, cache=False)
            return 0
        except PanoError as error:
            print(format_error(error, source, "<stdin>"), file=sys.stderr)
            return 1
    try:
        with open(path, "r") as handle:
            source = handle.read()
    except OSError as error:
        print("error: cannot open file '%s': %s" % (path, error), file=sys.stderr)
        return 1
    try:
        if front_end == "pano":
            if sandbox_policy is not None:
                from . import sandbox
                sandbox.enter(sandbox_policy)
            try:
                run_front_end(path, "run", check=check, lang=lang)
            finally:
                if sandbox_policy is not None:
                    from . import sandbox
                    sandbox.leave()
        else:
            run_source(source, filename=path, check=check, engine=engine,
                       program_args=program_args, tier=tier, lang=lang,
                       sandbox_policy=sandbox_policy, cache=cache)
        return 0
    except NativeExit as exit:
        return exit.status
    except PanoError as error:
        print(format_error(error, source, path), file=sys.stderr)
        return 1


def cmd_build(argv):
    """`pano build <file.pn> [-o out] [--release]` — one native binary.

    The program is compiled by the C backend into a single executable
    that needs no Pano, no Python and no source file at run time. This is
    the deployment path: the build pays for the C compiler once, and the
    binary starts in milliseconds afterwards.
    """
    import shutil
    import tempfile
    from .cbackend import (CBackendError, build_binary, check_builtins)
    from .regcompile import registerize
    from .regverify import verify_program

    source_path = None
    output = None
    release = False
    check = True
    index = 0
    while index < len(argv):
        item = argv[index]
        if item in ("-o", "--output"):
            if index + 1 >= len(argv):
                print("error: %s expects a path" % item, file=sys.stderr)
                return 2
            output = argv[index + 1]
            index += 2
            continue
        if item == "--release":
            release = True
            index += 1
            continue
        if item == "--no-check":
            check = False
            index += 1
            continue
        if item in ("-h", "--help"):
            print("usage: pano build <file.pn> [-o out] [--release]")
            return 0
        if item.startswith("-"):
            print("error: unknown option '%s'" % item, file=sys.stderr)
            return 2
        if source_path is not None:
            print("error: build takes one source file", file=sys.stderr)
            return 2
        source_path = item
        index += 1
    if source_path is None:
        print("error: build expects a file", file=sys.stderr)
        return 2
    try:
        with open(source_path, "r") as handle:
            source = handle.read()
    except OSError as error:
        print("error: cannot open file '%s': %s" % (source_path, error),
              file=sys.stderr)
        return 1
    if output is None:
        stem = os.path.basename(source_path)
        if stem.endswith(".pn"):
            stem = stem[:-3]
        output = stem
    try:
        tokens = Lexer(source).tokenize()
        program = Parser(tokens).parse()
        base_dir = os.path.dirname(os.path.abspath(source_path))
        if check:
            Checker().check(program, base_dir=base_dir)
        check_builtins(program)
        code = Compiler(source_path, source).compile_program(program)
        code = registerize(code)
        verify_program(code)
        directory = tempfile.mkdtemp(prefix="pano-build-")
        binary, _ = build_binary(code, source_path, workdir=directory,
                                 cache=False, source=source)
        target = os.path.abspath(output)
        parent = os.path.dirname(target)
        if parent:
            os.makedirs(parent, exist_ok=True)
        shutil.copy2(binary, target)
        os.chmod(target, 0o755)
        shutil.rmtree(directory, ignore_errors=True)
        if release:
            strip = shutil.which("strip")
            if strip is not None:
                with contextlib.suppress(OSError):
                    import subprocess
                    subprocess.run([strip, target], check=False)
    except PanoError as error:
        print(format_error(error, source, source_path), file=sys.stderr)
        return 1
    except CBackendError as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    size = os.path.getsize(target)
    print("built %s (%.1f KB) from %s" % (output, size / 1024.0, source_path))
    print("run it with: %s" % output)
    return 0


def _kit_headline(text):
    """The one sentence a module opens with, after the em dash."""
    first = text.split("\n", 1)[0]
    if "\u2014" not in first:
        return ""
    return first.split("\u2014", 1)[1].strip().rstrip(".")


def _kit_measure(path):
    """Exports, lines and headline of one module file."""
    import re

    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    exports = len(re.findall(r"^export fn ", text, re.M))
    return exports, text.count("\n"), _kit_headline(text)


def _kit_walk(directory):
    """Every module below a family, as relative paths without `.pn`."""
    found = []
    for dirpath, _dirnames, filenames in os.walk(directory):
        for name in filenames:
            if name.endswith(".pn"):
                full = os.path.join(dirpath, name)
                found.append(os.path.relpath(full, directory)[:-3])
    return sorted(found)


def _kit_families(root):
    """The families, read from the index module that declares them.

    `lib/pano/kit.pn` is the one place the toolkit describes itself: a Pano
    program can import it and a test can compare it with the files. The
    command line reads the same table instead of keeping a second copy.
    """
    import re

    path = os.path.join(root, "lib", "pano", "kit.pn")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    pattern = re.compile(
        r'\{"name": "([a-z_0-9]+)", "summary": "([^"]*)", "modules": (\d+)\}')
    return [(name, summary, int(count))
            for name, summary, count in pattern.findall(text)]


def _kit_table(rows, label):
    width = max([len(row[0]) for row in rows] + [len(label)])
    print("%-*s  %7s  %6s  %s" % (width, label, "exports", "lines", "what it is for"))
    print("%s  %7s  %6s  %s" % ("-" * width, "-" * 7, "-" * 6, "-" * 20))
    exports_total = 0
    lines_total = 0
    for name, exports, lines, summary in rows:
        exports_total += exports
        lines_total += lines
        print("%-*s  %7d  %6d  %s" % (width, name, exports, lines, summary))
    return exports_total, lines_total


def cmd_kit(argv):
    """`pano kit` — the toolkit that ships with the language.

    With no argument it lists the toolkit in two tables: the eighteen
    modules a program imports by hand, and the twenty-four families of the
    reference layer below them. `pano kit <family>` lists one family's
    modules, `pano kit <family>/<module>` and `pano kit <name>` show one
    module's path and exports, `pano kit test [filter]` runs the suite on
    the virtual machine, and `pano kit demo` runs the example program.
    """
    import subprocess

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    directory = os.path.join(root, "lib", "pano", "kit")
    if not os.path.isdir(directory):
        print("error: the toolkit directory is missing", file=sys.stderr)
        return 1
    names = sorted(name[:-3] for name in os.listdir(directory)
                   if name.endswith(".pn"))
    families = sorted(name for name in os.listdir(directory)
                      if os.path.isdir(os.path.join(directory, name)))
    if not argv or argv[0] in ("list", "ls"):
        rows = []
        for name in names:
            path = os.path.join(directory, name + ".pn")
            exports, lines, summary = _kit_measure(path)
            rows.append((name, exports, lines, summary))
        exports_total, lines_total = _kit_table(rows, "module")
        print()
        print("%d modules, %d exports, %d lines" % (len(rows), exports_total, lines_total))
        print()
        family_rows = []
        family_modules = 0
        family_exports = 0
        family_lines = 0
        for family, summary, _listed in _kit_families(root):
            path = os.path.join(directory, family)
            modules = _kit_walk(path)
            exports = 0
            lines = 0
            for module in modules:
                one_exports, one_lines, _headline = _kit_measure(
                    os.path.join(path, module + ".pn"))
                exports += one_exports
                lines += one_lines
            family_modules += len(modules)
            family_exports += exports
            family_lines += lines
            family_rows.append((family, len(modules), exports, lines, summary))
        width = max([len(row[0]) for row in family_rows] + [len("family")])
        print("%-*s  %7s  %7s  %6s  %s"
              % (width, "family", "modules", "exports", "lines", "what it is for"))
        print("%s  %7s  %7s  %6s  %s"
              % ("-" * width, "-" * 7, "-" * 7, "-" * 6, "-" * 20))
        for family, modules, exports, lines, summary in family_rows:
            print("%-*s  %7d  %7d  %6d  %s"
                  % (width, family, modules, exports, lines, summary))
        print()
        print("%d families, %d modules, %d exports, %d lines"
              % (len(family_rows), family_modules, family_exports, family_lines))
        print()
        print("the toolkit: %d modules. `pano kit <family>` lists one family,"
              % (len(rows) + family_modules))
        print("`pano kit <family>/<module>` shows one module.")
        return 0
    command = argv[0]
    if command == "test":
        target = os.path.join(root, "tests", "kit", "all.pn")
        if not os.path.exists(target):
            print("error: the toolkit test file is missing", file=sys.stderr)
            return 1
        return subprocess.call([sys.executable, "-m", "pano", target] + argv[1:],
                               cwd=root)
    if command == "demo":
        target = os.path.join(root, "examples", "kit.pn")
        if not os.path.exists(target):
            print("error: the toolkit demo is missing", file=sys.stderr)
            return 1
        return subprocess.call([sys.executable, "-m", "pano", target], cwd=root)
    if "/" in command:
        head = command.split("/", 1)[0]
        if head not in families:
            print("error: no toolkit family '%s'" % head, file=sys.stderr)
            print("families: " + ", ".join(families), file=sys.stderr)
            return 2
    elif command not in families:
        path = os.path.join(directory, command + ".pn")
        if not os.path.exists(path):
            print("error: no toolkit module '%s'" % command, file=sys.stderr)
            print("modules: " + ", ".join(names), file=sys.stderr)
            print("families: " + ", ".join(families), file=sys.stderr)
            return 2
        return _kit_show(directory, command, path)
    # a family, or one module inside a family
    family_dir = os.path.join(directory, command.split("/", 1)[0])
    if command in families:
        modules = _kit_walk(family_dir)
        rows = []
        for module in modules:
            exports, lines, summary = _kit_measure(
                os.path.join(family_dir, module + ".pn"))
            rows.append((command + "/" + module, exports, lines, summary))
        _kit_table(rows, "module")
        print()
        print("%d modules in %s" % (len(rows), command))
        return 0
    path = os.path.join(directory, command + ".pn")
    if not os.path.exists(path):
        print("error: no toolkit module '%s'" % command, file=sys.stderr)
        return 2
    return _kit_show(directory, command, path)


def _kit_show(directory, command, path):
    """One module: where it is, what it says it is, what it exports."""
    import re

    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    exports = re.findall(r"^export fn ([a-z_0-9]+)", text, re.M)
    print("pano:kit/" + command)
    print(path)
    print()
    for line in text.split("\n")[:6]:
        if line.startswith("//"):
            print(line)
    print()
    print("%d exports:" % len(exports))
    print("  " + ", ".join(exports))
    return 0


def cmd_langs(args):
    """`pano langs [--json]` — the language packs of the keywords."""
    from . import langpacks
    as_json = "--json" in args
    args = [arg for arg in args if arg != "--json"]
    if args:
        print("error: langs takes no arguments", file=sys.stderr)
        return 2
    rows = langpacks.list_packs()
    if as_json:
        print(canonical_dump({
            "count": len(rows),
            "languages": [{"code": code, "name": name, "keywords": count}
                          for code, name, count in rows],
        }))
        return 0
    print("%d language packs; use one with --lang <code> or a first line"
          " `#!lang <code>`" % len(rows))
    for code, name, count in rows:
        print("  %-10s %-38s %2d keywords" % (code, name, count))
    return 0


def cmd_reverse(args):
    """`pano reverse <binary> [procedure]` — reverse engineer any binary
    with the REA toolkit behind the scenes."""
    from . import reatool
    return reatool.cmd_reverse(args)


def cmd_repl(args):
    """`pano repl [--json]` — the session of the language.

    With `--json` the session speaks JSON-RPC 2.0 on the standard input
    and the standard output, one object per line.
    """
    if "--json" in args:
        from .rpc import Server
        return Server().serve()
    return repl()


def repl(check=True, engine="vm"):
    interpreter = Interpreter()
    vm = VM()
    checker = Checker()
    scope = {}
    while True:
        try:
            line = input("pano> ")
        except EOFError:
            print()
            break
        if line.strip() == "":
            continue
        try:
            program = Parser(Lexer(line).tokenize()).parse()
            if check:
                scope = checker.check(program, base_dir=os.getcwd(), scope=scope)
            if engine == "vm":
                _repl_run_vm(vm, program, line)
            else:
                _repl_run_tree(interpreter, program, line)
        except PanoError as error:
            print(format_error(error, line, "<repl>"))
    return 0


def _repl_run_vm(vm, program, line):
    statements = program.statements
    if len(statements) == 1 and isinstance(statements[0], ast.ExprStmt):
        value = vm.eval_expression(
            statements[0].expr, vm.globals, os.getcwd())
        if value is not None:
            print(stringify(value))
        return
    code = Compiler("<repl>", line).compile_program(program)
    vm.run(code, env=vm.globals, base_dir=os.getcwd())


def _repl_run_tree(interpreter, program, line):
    for statement in program.statements:
        if isinstance(statement, ast.ExprStmt):
            value = interpreter.evaluate(statement.expr, interpreter.globals)
            if value is not None:
                print(stringify(value))
        else:
            try:
                interpreter.execute(statement, interpreter.globals)
            except ReturnSignal:
                raise PanoRuntimeError(
                    "'return' outside of a function",
                    statement.line, statement.col)


def api_data():
    """Return the builtin signature table and docs as plain data."""
    return {
        "builtins": {
            name: [[list(params), return_type]
                   for params, return_type in signatures]
            for name, signatures in types.BUILTIN_SIGNATURES.items()
        },
        "docs": {
            name: dict(docs.DOCS[name])
            for name in sorted(types.BUILTIN_SIGNATURES)
            if name in docs.DOCS
        },
    }


def cmd_api(args):
    """`pano api [--json]` — list the builtin signatures."""
    if "--json" in args:
        print(canonical_dump(api_data()))
        return 0
    for name in sorted(types.BUILTIN_SIGNATURES):
        for params, return_type in types.BUILTIN_SIGNATURES[name]:
            if params == (types.VARARGS,):
                rendered = "args: any..."
            else:
                rendered = ", ".join("arg%d: %s" % (index, item)
                                     for index, item in enumerate(params))
            print("%s(%s) -> %s" % (name, rendered, return_type))
    return 0


def cmd_doc(args):
    """`pano doc [<symbol>] [--json]` — show the documentation."""
    wanted = [arg for arg in args if not arg.startswith("--")]
    as_json = "--json" in args
    if as_json:
        print(canonical_dump(docs.docs_data()))
        return 0
    if not wanted:
        for name in docs.doc_names():
            print(name)
        return 0
    name = wanted[0]
    text = docs.render_doc(name)
    if text is None:
        print("error: no documentation for '%s'" % name, file=sys.stderr)
        return 1
    print(text)
    return 0


def cmd_test_doc(args):
    """`pano test --doc [<symbol>]` — run the documentation examples."""
    wanted = [arg for arg in args if not arg.startswith("--")]
    if wanted:
        names = wanted
    else:
        names = docs.doc_names()
    failures = 0
    ran = 0
    for name in names:
        entry = docs.DOCS.get(name)
        if entry is None:
            print("error: no documentation for '%s'" % name, file=sys.stderr)
            failures += 1
            continue
        example = entry.get("example")
        if not example:
            continue
        ran += 1
        captured = io.StringIO()
        try:
            with contextlib.redirect_stdout(captured):
                run_source(example, filename="<doc:%s>" % name, check=True,
                           engine="vm")
        except PanoError as error:
            print("error: the example for '%s' failed: %s"
                  % (name, error.msg), file=sys.stderr)
            failures += 1
    if failures:
        print("%d of %d documentation example(s) failed" % (failures, ran),
              file=sys.stderr)
        return 1
    print("%d documentation example(s) passed" % ran)
    return 0


def cmd_test(args):
    """`pano test [--json] [--doc]` — run the tests of the language.

    Without a flag the golden corpus runs: every program of
    `tests/golden/` against the bytes it must print.  With `--doc` the
    examples of the documentation run instead.  With `--json` the report
    is a JSON document.
    """
    if "--doc" in args:
        return cmd_test_doc(args)
    return cmd_test_golden(args)


def cmd_test_golden(args):
    """`pano test [--json]` — run the golden corpus."""
    as_json = "--json" in args
    engine = "vm"
    if "--engine" in args:
        index = args.index("--engine")
        if index + 1 < len(args):
            engine = args[index + 1]
    directory = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "tests", "golden")
    cases = []
    failures = 0
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".pn"):
            continue
        path = os.path.join(directory, name)
        out_path = path[:-3] + ".out"
        if not os.path.exists(out_path):
            continue
        with open(path, "r") as handle:
            source = handle.read()
        with open(out_path, "r") as handle:
            wanted = handle.read()
        input_path = path[:-3] + ".in"
        if os.path.exists(input_path):
            with open(input_path, "r") as handle:
                source = source.replace("__INPUT__", handle.read().strip())
        captured = io.StringIO()
        error = None
        try:
            with contextlib.redirect_stdout(captured):
                run_source(source, filename=path, check=True, engine=engine)
            got = captured.getvalue()
        except PanoError as failure:
            got = captured.getvalue()
            error = failure.msg
        passed = got == wanted and error is None
        if not passed:
            failures += 1
        cases.append({
            "name": name[:-3],
            "engine": engine,
            "passed": passed,
            "expected": wanted,
            "got": got,
            "error": error,
        })
    if as_json:
        print(canonical_dump({
            "cases": cases,
            "total": len(cases),
            "failed": failures,
            "passed": len(cases) - failures,
        }))
        return 1 if failures else 0
    for case in cases:
        if not case["passed"]:
            print("FAIL %s" % case["name"], file=sys.stderr)
            if case["error"]:
                print("  %s" % case["error"], file=sys.stderr)
            else:
                print("  expected: %r" % case["expected"][:200], file=sys.stderr)
                print("  got:      %r" % case["got"][:200], file=sys.stderr)
    if failures:
        print("%d of %d golden case(s) failed" % (failures, len(cases)),
              file=sys.stderr)
        return 1
    print("%d golden case(s) passed" % len(cases))
    return 0


def cmd_compile(args):
    """`pano compile [--profile] <file.pn>` — show the bytecode of a file.

    With `--profile` the program is run with the instruction profiler and
    the hot instructions of the workload are reported.  The counts are the
    measurement the register VM design needs.
    """
    profile = "--profile" in args
    paths = [arg for arg in args if not arg.startswith("--")]
    if not paths:
        print("error: pano compile expects a file", file=sys.stderr)
        return 2
    path = paths[0]
    try:
        with open(path, "r") as handle:
            source = handle.read()
    except OSError as error:
        print("error: cannot open file '%s': %s" % (path, error),
              file=sys.stderr)
        return 1
    try:
        program = Parser(Lexer(source).tokenize()).parse()
        Checker().check(program,
                       base_dir=os.path.dirname(os.path.abspath(path)))
        code = Compiler(path, source).compile_program(program)
    except PanoError as error:
        print(format_error(error, source, path), file=sys.stderr)
        return 1
    if not profile:
        for index, instruction in enumerate(code["code"]):
            print("%4d  %-14s %-20s line %d col %d"
                  % (index, instruction[0], repr(instruction[1]),
                     instruction[2], instruction[3]))
        return 0
    vm = VM(profile=True)
    try:
        vm.run(code, base_dir=os.path.dirname(os.path.abspath(path)))
    except PanoError as error:
        print(format_error(error, source, path), file=sys.stderr)
        return 1
    counts = vm.instruction_counts
    total = sum(counts.values())
    print("instruction profile: %d instructions" % total)
    for op, count in sorted(counts.items(), key=lambda item: -item[1]):
        share = (100.0 * count / total) if total else 0.0
        print("%6.2f%%  %9d  %s" % (share, count, op))
    return 0


def _raksha_diagnostics(program, path):
    """Run the static Raksha pass and return `pano check` diagnostics.

    `pano/raksha.py` is imported lazily: the default `pano check` must not
    depend on the safety pass at all.  A nidan becomes the same six-field
    diagnostic shape `_error_kind` feeds, plus its code and hint.
    """
    from . import raksha as raksha_module

    analysis = raksha_module.analyze_program(program, path)
    out = []
    for nidan in analysis.diagnostics:
        sthan = nidan.primary
        out.append({
            "file": path,
            "severity": "error",
            "kind": "raksha",
            "code": nidan.code,
            "hint": nidan.hint,
            "message": "raksha[%s]: %s" % (nidan.code, nidan.message),
            "line": getattr(sthan, "line", 0) or 0,
            "col": getattr(sthan, "col", 0) or 0,
        })
    return out


def _palan_diagnostics(program, path):
    """Run the static Palan pass and return `pano check` diagnostics."""
    from . import palan as palan_module

    analysis = palan_module.analyze_program(program, path)
    out = []
    for nidan in analysis.nidan:
        sthan = nidan.primary
        out.append({
            "file": path,
            "severity": "error",
            "kind": "palan",
            "code": nidan.code,
            "hint": nidan.hint,
            "message": "palan[%s]: %s" % (nidan.code, nidan.message),
            "line": getattr(sthan, "line", 0) or 0,
            "col": getattr(sthan, "col", 0) or 0,
        })
    return out


def _samanvay_diagnostics(program, path):
    """Run the static Samanvay pass and return `pano check` diagnostics."""
    from . import samanvay as samanvay_module

    analysis = samanvay_module.analyze_program(program, path)
    out = []
    for nidan in analysis.diagnostics:
        sthan = nidan.primary
        out.append({
            "file": path,
            "severity": "error",
            "kind": "samanvay",
            "code": nidan.code,
            "hint": nidan.hint,
            "message": "samanvay[%s]: %s" % (nidan.code, nidan.message),
            "line": getattr(sthan, "line", 0) or 0,
            "col": getattr(sthan, "col", 0) or 0,
        })
    return out


SYNTAX_CARD = """Pano syntax quick reference (Pano's own voice, zero copied syntax):

  Bindings     let x = 1   (immutable)     var y = 2   (mutable)
  Types        int  float  string  bool  null  list  dict  set  bytes  error  fn
               list of int   dict of string to int   fn(int) -> int
  Functions    fn add(a: int, b: int = 1) -> int { return a + b }
               fn(x) { return x * 2 }       // anonymous closure
  Control      if cond { ... } else { ... }
               while cond { ... }
               for x in xs as outer { break outer }
  Patterns     let label = match n { 1 => "one", _ => "many" }
  Modules      import "./math.pn" as m     // Pano canonical form
               export fn f() { ... }        export let PI = 3.14
  Errors       Ok(v) / Err(e) / some(v) / none() / x?
               try { ... } catch err { ... } finally { ... }
  Resources    with owner as r { ... }      on leave { cleanup() }
  Concurrency  scope { let t = spawn { ... } }
  Arithmetic   / (floor int or float div)   div (floor)   %   **   ??
  Comments     // line comment              # line comment
  Human langs  #lang: hi                    (118 packs; see: pano langs)
  AI surface   pano explain --json   pano verify --json   pano oracle   pano mcp
"""


def cmd_syntax():
    print(SYNTAX_CARD.rstrip("\n"))
    return 0


def cmd_verify(args, lang=None):
    """Run all static checks (syntax, type, Raksha, Samanvay, Palan) atomically."""
    return cmd_explain(
        ["--raksha", "--samanvay", "--palan"] + list(args),
        lang=lang,
    )


def cmd_oracle(args):
    """Run one Pano program across engines and report byte-level parity."""
    import contextlib
    import io

    as_json = "--json" in args
    include_c = "--c" in args
    paths = [arg for arg in args if not arg.startswith("--")]
    if len(paths) != 1:
        print("error: pano oracle expects one file", file=sys.stderr)
        return 2
    path = paths[0]
    try:
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
    except OSError as error:
        print("error: cannot open file '%s': %s" % (path, error),
              file=sys.stderr)
        return 1
    engines = [
        ("tree", False),
        ("vm", False),
        ("register", False),
        ("register", True),
    ]
    if include_c:
        engines.append(("c", False))
    results = []
    reference = None
    for eng, tier in engines:
        label = "%s+tier" % eng if tier else eng
        if eng == "c":
            import subprocess
            proc = subprocess.run(
                [sys.executable, "-m", "pano", "--engine", "c", path],
                capture_output=True, text=True,
            )
            if proc.returncode != 0:
                results.append({
                    "engine": label,
                    "ok": False,
                    "matches": False,
                    "error": (proc.stderr or proc.stdout).strip(),
                })
                continue
            output = proc.stdout
            if reference is None:
                reference = output
            results.append({
                "engine": label,
                "ok": True,
                "matches": output == reference,
                "output": output,
            })
            continue
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                run_source(source, filename=path, engine=eng, tier=tier)
            output = buf.getvalue()
            if reference is None:
                reference = output
            results.append({
                "engine": label,
                "ok": True,
                "matches": output == reference,
                "output": output,
            })
        except Exception as error:                           # noqa: BLE001
            results.append({
                "engine": label,
                "ok": False,
                "matches": False,
                "error": str(error),
            })
    all_match = all(item["ok"] and item["matches"] for item in results)
    report = {"ok": all_match, "file": path, "engines": results}
    if as_json:
        print(canonical_dump(report))
    else:
        for item in results:
            if item["ok"]:
                tag = "match" if item["matches"] else "MISMATCH"
                print("%-15s %s" % (item["engine"], tag))
            else:
                print("%-15s error: %s" % (item["engine"], item["error"]))
        print("oracle: %s" % ("ALL MATCH" if all_match else "DIVERGENCE"))
    return 0 if all_match else 1


def cmd_explain(args, lang=None):
    """`pano explain [--json] [--raksha|--samanvay|--palan] <file.pn>`."""
    from .rpc import explain_source

    as_json = "--json" in args
    raksha = "--raksha" in args
    samanvay = "--samanvay" in args
    palan = "--palan" in args
    paths = [arg for arg in args if not arg.startswith("--")]
    if len(paths) != 1:
        print("error: pano explain expects one file", file=sys.stderr)
        return 2
    path = paths[0]
    try:
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
    except OSError as error:
        print("error: cannot open file '%s': %s" % (path, error),
              file=sys.stderr)
        return 1
    report = explain_source(
        source,
        filename=path,
        base_dir=os.path.dirname(os.path.abspath(path)),
        lang=None if lang == "auto" else lang,
        raksha=raksha,
        samanvay=samanvay,
        palan=palan,
    )
    if as_json:
        print(canonical_dump(report))
    else:
        status = "ok" if report["ok"] else "failed"
        print("explain: %s (%s)" % (path, status))
        print("imports: %d  exports: %d  diagnostics: %d"
              % (len(report["imports"]), len(report["exports"]),
                 len(report["diagnostics"])))
        for diag in report["diagnostics"]:
            print("  error[%s]: %s (%s:%s:%s)"
                  % (diag["kind"], diag["message"], diag["file"],
                     diag["line"], diag["col"]))
            if diag.get("hint"):
                print("    hint: %s" % diag["hint"])
    return 0 if report["ok"] else 1


def cmd_check(args, raksha=False):
    """`pano check [--json] [--cycles] [--raksha|--samanvay|--palan] <file.pn>...`.

    With a pass flag the type check is followed by that static pass; its
    nidan are appended to the same diagnostics list, so `--json` consumers
    see one stream.  Without a flag, nothing changes.

    With `raksha=True` (or an explicit `--raksha` flag) the type check is
    followed by the static safety pass; its nidan are appended to the same
    diagnostics list.  Without it, nothing changes.
    """
    as_json = "--json" in args
    cycles = "--cycles" in args
    raksha = raksha or "--raksha" in args
    palan = "--palan" in args
    samanvay = "--samanvay" in args
    paths = [arg for arg in args if not arg.startswith("--")]
    if not paths:
        print("error: pano check expects at least one file", file=sys.stderr)
        return 2
    if cycles and not (as_json or raksha or palan or samanvay):
        from . import toolchain
        return toolchain.cmd_check(paths)
    files = []
    for path in paths:
        files.extend(_check_targets(path))
    diagnostics = []
    for path in files:
        try:
            with open(path, "r") as handle:
                source = handle.read()
        except OSError as error:
            print("error: cannot open file '%s': %s" % (path, error),
                  file=sys.stderr)
            return 1
        program = None
        checked = False
        try:
            program = Parser(Lexer(source).tokenize()).parse()
            Checker().check(program,
                           base_dir=os.path.dirname(os.path.abspath(path)))
            checked = True
        except PanoError as error:
            diagnostics.append({
                "file": path,
                "severity": "error",
                "kind": _error_kind(error),
                "message": error.msg,
                "line": error.line,
                "col": error.col,
            })
        if raksha and checked and program is not None:
            try:
                diagnostics.extend(_raksha_diagnostics(program, path))
            except Exception as error:                       # noqa: BLE001
                diagnostics.append({
                    "file": path,
                    "severity": "error",
                    "kind": "raksha",
                    "message": "raksha analysis failed: %s" % error,
                    "line": 0,
                    "col": 0,
                })
        if samanvay and checked and program is not None:
            try:
                diagnostics.extend(_samanvay_diagnostics(program, path))
            except Exception as error:                       # noqa: BLE001
                diagnostics.append({
                    "file": path,
                    "severity": "error",
                    "kind": "samanvay",
                    "message": "samanvay analysis failed: %s" % error,
                    "line": 0,
                    "col": 0,
                })
        if palan and checked and program is not None:
            try:
                diagnostics.extend(_palan_diagnostics(program, path))
            except Exception as error:                       # noqa: BLE001
                diagnostics.append({
                    "file": path,
                    "severity": "error",
                    "kind": "palan",
                    "message": "palan analysis failed: %s" % error,
                    "line": 0,
                    "col": 0,
                })
    if cycles:
        from . import toolchain
        found = toolchain.find_import_cycles(paths[0])
        for cycle in found:
            diagnostics.append({
                "file": paths[0],
                "severity": "error",
                "kind": "cycle",
                "message": "import cycle: %s" % " -> ".join(cycle),
                "line": 0,
                "col": 0,
            })
    if as_json:
        print(canonical_dump({
            "ok": not diagnostics,
            "diagnostics": diagnostics,
        }))
    else:
        for diagnostic in diagnostics:
            print("error: %s" % diagnostic["message"], file=sys.stderr)
            print("  --> %s:%s:%s" % (diagnostic["file"],
                                      diagnostic["line"],
                                      diagnostic["col"]), file=sys.stderr)
    return 1 if diagnostics else 0


def _check_targets(path):
    """Expand a path into the list of the Pano files it names."""
    if os.path.isdir(path):
        found = []
        for root, dirs, names in os.walk(path):
            dirs[:] = [name for name in dirs
                       if name not in ("scratch", "__pycache__")]
            for name in sorted(names):
                if name.endswith(".pn"):
                    found.append(os.path.join(root, name))
        return found
    return [path]


def _error_kind(error):
    """Name the kind of an error for the structured output."""
    name = type(error).__name__
    if name == "PanoTypeError":
        return "type"
    if name == "ParseError":
        return "syntax"
    if name == "LexError":
        return "lex"
    return "runtime"


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    check = True
    engine = "vm"
    if "--no-check" in args:
        args = [arg for arg in args if arg != "--no-check"]
        check = False
    if "--engine" in args:
        index = args.index("--engine")
        if index + 1 >= len(args) or args[index + 1] not in (
                "tree", "vm", "register", "c", "wasm", "jit", "antar"):
            print("error: --engine expects 'tree', 'vm', 'register', 'c',"
                  " 'wasm', 'jit' or 'antar'", file=sys.stderr)
            return 2
        engine = args[index + 1]
        del args[index:index + 2]
    front_end = "python"
    if "--front-end" in args:
        index = args.index("--front-end")
        if index + 1 >= len(args) or args[index + 1] not in ("python", "pano"):
            print("error: --front-end expects 'python' or 'pano'", file=sys.stderr)
            return 2
        front_end = args[index + 1]
        del args[index:index + 2]
    tier = False
    if "--tier" in args:
        args = [arg for arg in args if arg != "--tier"]
        tier = True
        if engine != "register":
            print("error: --tier requires --engine register", file=sys.stderr)
            return 2
    lang = None
    if "--lang" in args:
        index = args.index("--lang")
        if index + 1 >= len(args):
            print("error: --lang expects a language code (see: pano langs)",
                  file=sys.stderr)
            return 2
        lang = args[index + 1]
        del args[index:index + 2]
        if lang != "auto":
            from . import langpacks
            if not langpacks.has_pack(lang):
                print("error: unknown language pack '%s' (see: pano langs)"
                      % lang, file=sys.stderr)
                return 2
    sandbox_policy = None
    if "--sandbox" in args:
        index = args.index("--sandbox")
        if index + 1 >= len(args):
            print("error: --sandbox expects a manifest JSON file",
                  file=sys.stderr)
            return 2
        manifest_path = args[index + 1]
        del args[index:index + 2]
        try:
            with open(manifest_path, "r", encoding="utf-8") as handle:
                sandbox_policy = json.load(handle)
        except (OSError, ValueError) as error:
            print("error: cannot load sandbox manifest '%s': %s"
                  % (manifest_path, error), file=sys.stderr)
            return 1
        if not isinstance(sandbox_policy, dict):
            print("error: sandbox manifest '%s' must be a JSON object"
                  % manifest_path, file=sys.stderr)
            return 1
    use_cache = False
    if args and args[0] != "compile" and "--cache" in args:
        args = [arg for arg in args if arg != "--cache"]
        use_cache = True
    if front_end == "pano" and engine == "tree":
        print("error: --front-end pano requires --engine vm", file=sys.stderr)
        return 2
    if not args:
        if front_end == "pano":
            print("error: --front-end pano requires a file", file=sys.stderr)
            return 2
        return repl(check, engine)
    if args[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    from . import toolchain
    if toolchain.wants_toolchain(args[0], args[1:]):
        return toolchain.dispatch(args[0], args[1:])
    if args[0] == "repl":
        return cmd_repl(args[1:])
    if args[0] == "explain":
        return cmd_explain(args[1:], lang=lang)
    if args[0] == "verify":
        return cmd_verify(args[1:], lang=lang)
    if args[0] == "oracle":
        return cmd_oracle(args[1:])
    if args[0] == "syntax":
        return cmd_syntax()
    if args[0] == "mcp":
        from . import mcp
        return mcp.serve()
    if args[0] == "lsp":
        from . import lsp
        return lsp.serve()
    if args[0] == "langs":
        return cmd_langs(args[1:])
    if args[0] == "reverse":
        return cmd_reverse(args[1:])
    if args[0] == "api":
        return cmd_api(args[1:])
    if args[0] == "doc":
        return cmd_doc(args[1:])
    if args[0] == "check":
        return cmd_check(args[1:])
    if args[0] == "compile":
        return cmd_compile(args[1:])
    if args[0] == "build":
        return cmd_build(args[1:])
    if args[0] == "kit":
        return cmd_kit(args[1:])
    if args[0] == "port":
        from .port.cli import main as port_main
        return port_main(args[1:])
    if args[0] == "test":
        return cmd_test(args[1:])
    if args[0] == "run":
        if len(args) < 2:
            print("error: pano run expects a file", file=sys.stderr)
            return 2
        return run_file(args[1], check=check, engine=engine,
                        front_end=front_end, program_args=args[2:], tier=tier,
                        lang=lang, sandbox_policy=sandbox_policy,
                        cache=use_cache)
    return run_file(args[0], check=check, engine=engine, front_end=front_end,
                    program_args=args[1:], tier=tier, lang=lang,
                    sandbox_policy=sandbox_policy, cache=use_cache)
