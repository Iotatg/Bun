"""Port a whole tree, not one file: the repository case.

`bun port repo ./project --to python` walks the project, translates every
source file, maps the `bun:kit` imports it can and writes a report that
names every file it could not translate and why.  The report is the point:
a port that silently drops a statement is worse than a port that refuses
it, so a refusal is data, counted and printed.
"""

from __future__ import annotations

import os

from . import backends, frontends, ir
from .ir import PortError

SOURCE_EXTENSIONS = {
    "bun": (".bun",),
    "python": (".py",),
    "javascript": (".js", ".mjs", ".cjs"),
    "typescript": (".ts", ".tsx"),
    "go": (".go",),
}

SKIP_DIRECTORIES = {".git", "node_modules", "__pycache__", ".venv", "venv",
                    "target", "build", "dist", ".codebuddy"}


class FileResult:
    def __init__(self, path, status, statements=0, nodes=0, refusal=None,
                 output=None):
        self.path = path
        self.status = status
        self.statements = statements
        self.nodes = nodes
        self.refusal = refusal
        self.output = output

    def as_dict(self):
        return {"path": self.path, "status": self.status,
                "statements": self.statements, "nodes": self.nodes,
                "refusal": self.refusal.as_dict() if self.refusal else None}


class Report:
    def __init__(self, source, target, root):
        self.source = source
        self.target = target
        self.root = root
        self.files = []

    def add(self, result):
        self.files.append(result)

    def count(self, status):
        return sum(1 for item in self.files if item.status == status)

    def text(self):
        width = max([len(item.path) for item in self.files] + [len("file")])
        lines = []
        lines.append("port: %s -> %s" % (self.source, self.target))
        lines.append("root: %s" % self.root)
        lines.append("")
        lines.append("%-*s  %-8s  %10s  %7s  %s"
                     % (width, "file", "status", "statements", "nodes", "why not"))
        lines.append("%s  %s  %s  %s  %s" % ("-" * width, "-" * 8, "-" * 10,
                                             "-" * 7, "-" * 20))
        for item in self.files:
            reason = ""
            if item.refusal is not None:
                reason = item.refusal.message
                if item.refusal.line:
                    reason = "line %d: %s" % (item.refusal.line, reason)
            lines.append("%-*s  %-8s  %10s  %7s  %s"
                         % (width, item.path, item.status,
                            item.statements if item.status == "ported" else "-",
                            item.nodes if item.status == "ported" else "-",
                            reason))
        lines.append("")
        ported = self.count("ported")
        lines.append("%d files: %d ported, %d refused, %d skipped"
                     % (len(self.files), ported, self.count("refused"),
                        self.count("skipped")))
        if ported:
            total = sum(item.nodes for item in self.files)
            lines.append("%d statements, %d nodes in the files that ported"
                         % (sum(item.statements for item in self.files), total))
        return "\n".join(lines) + "\n"

    def as_dict(self):
        return {"source": self.source, "target": self.target, "root": self.root,
                "files": [item.as_dict() for item in self.files],
                "ported": self.count("ported"),
                "refused": self.count("refused"),
                "skipped": self.count("skipped")}


def port_tree(root, target, out=None, source="bun", dry_run=False,
              only=None, keep_going=True):
    """Translate every source file below `root`, and say what happened."""
    backends.get(target)
    frontends.get(source)
    setup = getattr(frontends.get(source), "use_workspace", None)
    if setup is not None:
        setup(root)
    extensions = SOURCE_EXTENSIONS.get(source, (".bun",))
    report = Report(source, target, root)
    entries = []
    by_relative = {}
    for path in _walk(root, extensions, only):
        relative = os.path.relpath(path, root)
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except UnicodeDecodeError:
            entries.append((relative, "skipped", None, None))
            continue
        try:
            program = frontends.get(source).read(text, path)
        except PortError as error:
            entries.append((relative, "refused", error, None))
            if not keep_going:
                raise
            continue
        entry = (relative, "ok", None, program)
        entries.append(entry)
        by_relative[relative] = entry

    # The names a file exports, including the ones it re-exports.  A
    # wildcard re-export (`export * from "./x"`) needs the names of the
    # target module, and Bun has no wildcard export of its own, so the
    # tree porter resolves them before the backend writes the file.
    cache = {}

    def exported_names(relative, stack):
        if relative in cache:
            return cache[relative]
        if relative in stack:
            return set()
        entry = by_relative.get(relative)
        if entry is None and relative.endswith(".bun"):
            # The front end writes a module path with the target's
            # extension; the tree is keyed by the source's.
            stem = relative[:-len(".bun")]
            for extension in SOURCE_EXTENSIONS.get(source, ()):
                entry = by_relative.get(stem + extension)
                if entry is not None:
                    relative = stem + extension
                    break
        if entry is None or entry[1] != "ok":
            return set()
        names = set()
        for node in entry[3]:
            if not isinstance(node, dict):
                continue
            if node.get("k") in ("fn", "let", "class") \
                    and node.get("exported"):
                names.add(node["name"])
            elif node.get("k") == "reexport":
                if node.get("names"):
                    names.update(exported for _, exported in node["names"])
                else:
                    target_rel = os.path.normpath(os.path.join(
                        os.path.dirname(relative), node["path"]))
                    names.update(exported_names(target_rel, stack | {relative}))
        cache[relative] = names
        return names

    for relative, status, error, program in entries:
        if status == "skipped":
            report.add(FileResult(relative, "skipped"))
            continue
        if status == "refused":
            report.add(FileResult(relative, "refused", refusal=error))
            continue
        try:
            for node in program:
                if (isinstance(node, dict) and node.get("k") == "reexport"
                        and node.get("names") is None):
                    target_rel = os.path.normpath(os.path.join(
                        os.path.dirname(relative), node["path"]))
                    names = exported_names(target_rel, {relative})
                    if not names:
                        raise PortError(
                            "a wildcard re-export of '%s' cannot be resolved: "
                            "the module did not port or exports nothing"
                            % node["path"], construct="reexport")
                    node["resolved"] = [[item, item]
                                        for item in sorted(names)]
            output = backends.get(target).emit(program, {"header": True})
        except PortError as error:
            report.add(FileResult(relative, "refused", refusal=error))
            if not keep_going:
                raise
            continue
        except ValueError as error:
            # A backend that meets a node it has no branch for says so as a
            # refusal, not as a traceback: the target is the limit, and the
            # report is where a limit belongs.
            report.add(FileResult(relative, "refused",
                                  refusal=PortError(str(error),
                                                    construct="target")))
            if not keep_going:
                raise
            continue
        report.add(FileResult(relative, "ported",
                              statements=len(program), nodes=ir.size(program),
                              output=output))
        if out and not dry_run:
            destination = os.path.join(out, _rename(relative, target))
            os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
            with open(destination, "w", encoding="utf-8") as handle:
                handle.write(output)
    return report


def _walk(root, extensions, only):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(name for name in dirnames
                             if name not in SKIP_DIRECTORIES)
        for name in sorted(filenames):
            if not name.endswith(extensions):
                continue
            path = os.path.join(dirpath, name)
            relative = os.path.relpath(path, root)
            if only and only not in relative:
                continue
            found.append(path)
    return found


def _rename(relative, target):
    extension = backends.get(target).extension
    stem = relative
    for source_extension in (".bun", ".py", ".js", ".ts", ".tsx", ".mjs",
                             ".cjs", ".go"):
        if stem.endswith(source_extension):
            stem = stem[:-len(source_extension)]
            break
    return stem + extension
