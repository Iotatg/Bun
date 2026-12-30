"""What a `pano:kit` import becomes in another language.

A port cannot translate a module it does not have, but it can say what the
module *is*: `pano:kit/json` is Python's `json`, `pano:kit/path` is
`pathlib`.  Where there is an answer it is used and the file is ported;
where there is not, the import becomes a comment and the report names it,
so nobody discovers the gap at runtime.
"""

from __future__ import annotations

# module -> {target: line}, with `{alias}` standing for the local name.
KIT_IMPORTS = {
    "json": {
        "python": "import json as {alias}",
        "javascript": "// JSON is built in: JSON.parse / JSON.stringify",
        "ruby": "require \"json\"",
        "php": "// JSON is built in: json_decode / json_encode",
        "lua": "local {alias} = require(\"dkjson\")",
        "go": 'import "encoding/json"',
        "java": "import com.google.gson.*;",
    },
    "path": {
        "python": "import posixpath as {alias}",
        "javascript": "import path from \"node:path\";",
        "ruby": "require \"pathname\"",
        "php": "// path helpers are string functions in PHP",
        "lua": "// path helpers are string functions in Lua",
        "go": 'import "path"',
        "java": "import java.nio.file.*;",
    },
    "fs": {
        "python": "import pathlib as {alias}",
        "javascript": "import fs from \"node:fs\";",
        "ruby": "require \"fileutils\"",
        "php": "// file functions are built in: file_get_contents",
        "lua": "local {alias} = require(\"lfs\")",
        "go": 'import "os"',
        "java": "import java.nio.file.*;",
    },
    "strings": {
        "python": "// string helpers are built in",
        "javascript": "// string helpers are built in",
        "ruby": "// string helpers are built in",
        "php": "// string helpers are built in",
        "lua": "// string helpers are built in",
        "go": 'import "strings"',
        "java": "// string helpers are built in",
    },
    "time": {
        "python": "import datetime as {alias}",
        "javascript": "// Date is built in",
        "ruby": "require \"time\"",
        "php": "// date functions are built in",
        "lua": "os.time()",
        "go": 'import "time"',
        "java": "import java.time.*;",
    },
    "collections": {
        "python": "import collections as {alias}",
        "javascript": "// Map and Set are built in",
        "ruby": "require \"set\"",
        "php": "// arrays are the collection in PHP",
        "lua": "// tables are the collection in Lua",
        "go": "// slices and maps are the collection in Go",
        "java": "import java.util.*;",
    },
    "hash": {
        "python": "import hashlib as {alias}",
        "javascript": "import crypto from \"node:crypto\";",
        "ruby": "require \"digest\"",
        "php": "// hash() is built in",
        "lua": "// no digest in the standard library",
        "go": 'import "crypto/sha256"',
        "java": "import java.security.MessageDigest;",
    },
    "env": {
        "python": "import os as {alias}",
        "javascript": "// process.env",
        "ruby": "ENV",
        "php": "getenv()",
        "lua": "os.getenv()",
        "go": 'import "os"',
        "java": "System.getenv()",
    },
    "args": {
        "python": "import sys as {alias}",
        "javascript": "// process.argv",
        "ruby": "ARGV",
        "php": "$argv",
        "lua": "arg",
        "go": 'import "os"',
        "java": "// main(String[] args)",
    },
    "semver": {
        "python": "// no standard-library semver",
        "javascript": "// no standard-library semver",
        "ruby": "// no standard-library semver",
        "php": "// no standard-library semver",
        "lua": "// no standard-library semver",
        "go": "// no standard-library semver",
        "java": "// no standard-library semver",
    },
    "core/guard": {
        "python": "# pano:kit/core/guard helpers are defined in the prelude",
        "javascript": "// pano:kit/core/guard helpers are defined in the prelude",
        "ruby": "# pano:kit/core/guard helpers are defined in the prelude",
        "php": "// pano:kit/core/guard helpers are defined in the prelude",
        "lua": "-- pano:kit/core/guard helpers are defined in the prelude",
    },
    "text/words": {
        "python": "# pano:kit/text/words helpers are defined in the prelude",
    },
    "text/pad": {
        "python": "# pano:kit/text/pad helpers are defined in the prelude",
    },
    "time/leap_year": {
        "python": "# pano:kit/time/leap_year helpers are defined in the prelude",
    },
    "time/days_in_month": {
        "python": "# pano:kit/time/days_in_month helpers are defined in the prelude",
    },
}


# Packages a TypeScript project imports that have a Pano compatibility
# runtime in `lib/pano/compat`.  The module keeps the names the source
# imported, so `import { Effect, Schema } from "effect"` becomes
# `import { Effect, Schema } from "pano:compat/effect"`.
COMPAT_PACKAGES = {
    "effect": "pano:compat/effect",
    "vitest": "pano:compat/test",
    "bun:test": "pano:compat/test",
    "node:path": "pano:compat/node_path",
    "path": "pano:compat/node_path",
    "node:fs": "pano:compat/node_fs",
    "fs": "pano:compat/node_fs",
}


MODULE_FUNCTIONS = {
    ("json", "encode"): {
        "python": "json.dumps({0})",
        "javascript": "JSON.stringify({0})",
        "ruby": "JSON.generate({0})",
        "php": "json_encode({0})",
        "lua": "dkjson.encode({0})",
    },
    ("json", "decode"): {
        "python": "json.loads({0})",
        "javascript": "JSON.parse({0})",
        "ruby": "JSON.parse({0})",
        "php": "json_decode({0}, true)",
        "lua": "dkjson.decode({0})",
    },
    ("json", "string"): {
        "python": "json.dumps({0})",
        "javascript": "JSON.stringify({0})",
        "ruby": "JSON.generate({0})",
        "php": "json_encode({0})",
        "lua": "dkjson.encode({0})",
    },
    ("json", "parse"): {
        "python": "json.loads({0})",
        "javascript": "JSON.parse({0})",
        "ruby": "JSON.parse({0})",
        "php": "json_decode({0}, true)",
        "lua": "dkjson.decode({0})",
    },
    ("path", "join"): {
        "python": "posixpath.join({0})",
        "javascript": "path.join({0})",
        "ruby": "File.join({0})",
        "go": "filepath.Join({0})",
        "java": "Paths.get({0}).toString()",
    },
    ("path", "basename"): {
        "python": "posixpath.basename({0})",
        "javascript": "path.basename({0})",
        "ruby": "File.basename({0})",
        "go": "filepath.Base({0})",
    },
    ("path", "dirname"): {
        "python": "posixpath.dirname({0})",
        "javascript": "path.dirname({0})",
        "ruby": "File.dirname({0})",
        "go": "filepath.Dir({0})",
    },
    ("core/guard", "fail"): {
        "python": "_guard_fail({0})", "javascript": "_guard_fail({0})",
        "ruby": "_guard_fail({0})", "php": "_guard_fail({0})",
        "lua": "_guard_fail({0})",
    },
    ("core/guard", "need_string"): {
        "python": "_guard_need_string({0})", "javascript": "_guard_need_string({0})",
        "ruby": "_guard_need_string({0})", "php": "_guard_need_string({0})",
        "lua": "_guard_need_string({0})",
    },
    ("core/guard", "need_int"): {
        "python": "_guard_need_int({0})", "javascript": "_guard_need_int({0})",
        "ruby": "_guard_need_int({0})", "php": "_guard_need_int({0})",
        "lua": "_guard_need_int({0})",
    },
    ("core/guard", "need_number"): {
        "python": "_guard_need_number({0})", "javascript": "_guard_need_number({0})",
        "ruby": "_guard_need_number({0})", "php": "_guard_need_number({0})",
        "lua": "_guard_need_number({0})",
    },
    ("core/guard", "need_list"): {
        "python": "_guard_need_list({0})", "javascript": "_guard_need_list({0})",
        "ruby": "_guard_need_list({0})", "php": "_guard_need_list({0})",
        "lua": "_guard_need_list({0})",
    },
    ("core/guard", "need_dict"): {
        "python": "_guard_need_dict({0})", "javascript": "_guard_need_dict({0})",
        "ruby": "_guard_need_dict({0})", "php": "_guard_need_dict({0})",
        "lua": "_guard_need_dict({0})",
    },
    ("core/guard", "need_fn"): {
        "python": "_guard_need_fn({0})", "javascript": "_guard_need_fn({0})",
        "ruby": "_guard_need_fn({0})", "php": "_guard_need_fn({0})",
        "lua": "_guard_need_fn({0})",
    },
    ("core/guard", "need_index"): {
        "python": "_guard_need_index({0})", "javascript": "_guard_need_index({0})",
        "ruby": "_guard_need_index({0})", "php": "_guard_need_index({0})",
        "lua": "_guard_need_index({0})",
    },
    ("core/guard", "need_same_length"): {
        "python": "_guard_need_same_length({0})", "javascript": "_guard_need_same_length({0})",
        "ruby": "_guard_need_same_length({0})", "php": "_guard_need_same_length({0})",
        "lua": "_guard_need_same_length({0})",
    },
    ("text/words", "is_digit"): {"python": "_words_is_digit({0})"},
    ("text/words", "is_upper"): {"python": "_words_is_upper({0})"},
    ("text/words", "is_lower"): {"python": "_words_is_lower({0})"},
    ("text/words", "is_letter"): {"python": "_words_is_letter({0})"},
    ("text/words", "is_alnum"): {"python": "_words_is_alnum({0})"},
    ("text/words", "is_space"): {"python": "_words_is_space({0})"},
    ("text/words", "chars"): {"python": "_words_chars({0})"},
    ("text/words", "words"): {"python": "_words_words({0})"},
    ("text/words", "lower_words"): {"python": "_words_lower_words({0})"},
    ("text/words", "count"): {"python": "_words_count({0})"},
    ("text/pad", "pad_left"): {"python": "_pad_left({0})"},
    ("text/pad", "pad_right"): {"python": "_pad_right({0})"},
    ("text/pad", "pad_center"): {"python": "_pad_center({0})"},
    ("text/pad", "zero_pad"): {"python": "_pad_zero_pad({0})"},
    ("text/pad", "pad_number"): {"python": "_pad_zero_pad({0})"},
    ("text/pad", "ljust"): {"python": "_pad_right({0})"},
    ("text/pad", "rjust"): {"python": "_pad_left({0})"},
    ("text/pad", "center"): {"python": "_pad_center({0})"},
    ("time/leap_year", "is_leap"): {"python": "_leap_is_leap({0})"},
    ("time/leap_year", "days_in_year"): {"python": "_leap_days_in_year({0})"},
    ("time/days_in_month", "of"): {"python": "_dim_of({0})"},
}


LOCAL_IMPORT = {
    "python": {
        "names": "from {module} import {names}",
        "alias": "import {module} as {alias}",
        "plain": "import {module}",
    },
    "javascript": {
        "names": "import {{ {names} }} from \"./{path}.js\";",
        "alias": "import * as {alias} from \"./{path}.js\";",
        "plain": "import \"./{path}.js\";",
    },
    "typescript": {
        "names": "import {{ {names} }} from \"./{path}.js\";",
        "alias": "import * as {alias} from \"./{path}.js\";",
        "plain": "import \"./{path}.js\";",
    },
    "ruby": {
        "names": "require_relative \"{path}\"",
        "alias": "require_relative \"{path}\"",
        "plain": "require_relative \"{path}\"",
    },
    "php": {
        "names": "require_once __DIR__ . \"/{path}.php\";",
        "alias": "require_once __DIR__ . \"/{path}.php\";",
        "plain": "require_once __DIR__ . \"/{path}.php\";",
    },
    "lua": {
        "alias": "local {alias} = require(\"{module}\")",
        "plain": "require(\"{module}\")",
    },
}


def local_import(path, names, alias, target):
    """A relative `import "./lib/math.pn"` in the target language."""
    table = LOCAL_IMPORT.get(target)
    if not table:
        return None
    relative = path
    for prefix in ("./", "../"):
        while relative.startswith(prefix):
            relative = relative[len(prefix):]
    for extension in (".pn", ".py", ".js", ".ts", ".go"):
        if relative.endswith(extension):
            relative = relative[:-len(extension)]
            break
    module = relative.replace("/", ".")
    if names and "names" in table:
        return table["names"].format(module=module, path=relative,
                                     names=", ".join(names))
    if alias and "alias" in table:
        return table["alias"].format(module=module, path=relative, alias=alias)
    if "plain" in table:
        return table["plain"].format(module=module, path=relative)
    return None


def module_call(module, name, target, args):
    """The call `module.name(args)` in `target`, or None when unmapped."""
    table = MODULE_FUNCTIONS.get((module, name))
    if not table and "/" in module:
        table = MODULE_FUNCTIONS.get((module.split("/")[0], name))
    if not table:
        return None
    template = table.get(target)
    if template is None:
        return None
    return template.format(", ".join(args))


def mapped_import(path, target, alias):
    """The line for `import "pano:kit/x" as y`, or None when unmapped."""
    if not path.startswith("pano:kit/"):
        return None
    subpath = path[len("pano:kit/"):]
    module = subpath.split("/")[0]
    table = KIT_IMPORTS.get(subpath)
    if table is None:
        table = KIT_IMPORTS.get(module)
    if not table:
        return None
    line = table.get(target)
    if line is None:
        return None
    return line.replace("{alias}", alias or subpath.split("/")[-1])


def known_modules():
    return sorted(KIT_IMPORTS)
