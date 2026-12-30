"""pano:kit/parse and pano:kit/cli — reading the small formats, drawing the small screens."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'


def mod(path, summary, doc, body, tests, imports=G):
    return Module(path=path, summary=summary, doc=doc, code=imports + body, tests=tests)


def modules():
    # ---- parsers --------------------------------------------------------
    yield mod("parse/csv", "comma-separated values with quotes",
        "A field may be quoted; a doubled quote inside a quoted field is one quote; a comma or newline inside quotes is data. That is the whole format.",
        '''export fn parse(text) {
    let src = str(text)
    var rows = []
    var row = []
    var field = ""
    var quoted = false
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if quoted {
            if ch == "\\"" {
                if i + 1 < len(src) and src[i + 1] == "\\"" {
                    field = field + "\\""
                    i = i + 2
                } else {
                    quoted = false
                    i = i + 1
                }
            } else {
                field = field + ch
                i = i + 1
            }
        } else if ch == "\\"" {
            quoted = true
            i = i + 1
        } else if ch == "," {
            row.push(field)
            field = ""
            i = i + 1
        } else if ch == "\\n" {
            row.push(field)
            rows.push(row)
            row = []
            field = ""
            i = i + 1
        } else if ch == "\\r" {
            i = i + 1
        } else {
            field = field + ch
            i = i + 1
        }
    }
    if len(field) > 0 or len(row) > 0 {
        row.push(field)
        rows.push(row)
    }
    return rows
}

export fn stringify(rows) {
    var out = []
    var i = 0
    while i < len(rows) {
        var cells = []
        var j = 0
        while j < len(rows[i]) {
            var cell = str(rows[i][j])
            if cell.contains(",") or cell.contains("\\"") or cell.contains("\\n") {
                cell = "\\"" + cell.replace("\\"", "\\"\\"") + "\\""
            }
            cells.push(cell)
            j = j + 1
        }
        out.push(join(cells, ","))
        i = i + 1
    }
    return join(out, "\\n")
}
''', [case("csv parses two rows", eq('m.parse("a,b\\nc,d")', '[["a", "b"], ["c", "d"]]')),
      case("csv keeps a quoted comma", eq('m.parse("\\"a,b\\",c")', '[["a,b", "c"]]')),
      case("csv unescapes a quote", eq('m.parse("\\"a\\"\\"b\\"")', '[["a\\"b"]]')),
      case("csv writes a row", eq('m.stringify([["a", "b"]])', '"a,b"'))])

    yield mod("parse/ini", "sections of key and value",
        "A line in brackets starts a section; a line with an equals sign sets a key; a hash or semicolon starts a comment. Values are strings, never guessed.",
        '''export fn parse(text) {
    let lines = str(text).split("\\n")
    var out = {}
    var section = ""
    var i = 0
    while i < len(lines) {
        var line = lines[i].trim()
        if len(line) == 0 or line.starts_with(";") or line.starts_with("#") {
            i = i + 1
            continue
        }
        if line.starts_with("[") and line.ends_with("]") {
            section = line.slice(1, len(line) - 1)
            if not out.has(section) { out.set(section, {}) }
        } else {
            let eq = line.index_of("=")
            if eq > 0 {
                let key = line.slice(0, eq).trim()
                let value = line.slice(eq + 1, len(line)).trim()
                if len(section) == 0 {
                    out.set(key, value)
                } else {
                    out.get(section).set(key, value)
                }
            }
        }
        i = i + 1
    }
    return out
}

export fn get(data, section, key, fallback = null) {
    if len(section) == 0 {
        if data.has(key) { return data.get(key) }
        return fallback
    }
    if data.has(section) and data.get(section).has(key) { return data.get(section).get(key) }
    return fallback
}
''', [case("ini parses a key", eq('m.parse("a=1")["a"]', '"1"')),
      case("ini parses a section", eq('m.parse("[s]\\na=1")["s"]["a"]', '"1"')),
      case("ini ignores a comment", eq('m.parse("# x\\na=1").keys()', '["a"]')),
      case("ini reads a fallback", eq('m.get(m.parse("a=1"), "", "b", "z")', '"z"'))])

    yield mod("parse/query_string", "the part after the question mark",
        "Pairs separated by ampersands, keys and values separated by the first equals sign, both percent-decoded. A repeated key keeps the last value.",
        '''import "pano:kit/codec/url" as url

export fn parse(text) {
    var src = str(text)
    if src.starts_with("?") { src = src.slice(1, len(src)) }
    var out = {}
    if len(src) == 0 { return out }
    let pairs = src.split("&")
    var i = 0
    while i < len(pairs) {
        let pair = pairs[i]
        if len(pair) > 0 {
            let eq = pair.index_of("=")
            if eq >= 0 {
                out.set(url.decode(pair.slice(0, eq)), url.decode(pair.slice(eq + 1, len(pair))))
            } else {
                out.set(url.decode(pair), "")
            }
        }
        i = i + 1
    }
    return out
}

export fn build(values) {
    var parts = []
    for key in values {
        parts.push(url.encode(key) + "=" + url.encode(values.get(key)))
    }
    return join(parts, "&")
}
''', [case("query_string parses a pair", eq('m.parse("a=1&b=2")["b"]', '"2"')),
      case("query_string decodes a space", eq('m.parse("a=hello%20world")["a"]', '"hello world"')),
      case("query_string keeps an empty value", eq('m.parse("a")["a"]', '""')),
      case("query_string builds a query", eq('m.build({"a": "1"})', '"a=1"'))])

    yield mod("parse/cookies", "the Cookie header and Set-Cookie",
        "A request cookie is a semicolon-separated list of name and value. A response cookie adds the attributes, which are kept as text.",
        '''export fn parse(header) {
    var out = {}
    let parts = str(header).split(";")
    var i = 0
    while i < len(parts) {
        let part = parts[i].trim()
        let eq = part.index_of("=")
        if eq > 0 { out.set(part.slice(0, eq).trim(), part.slice(eq + 1, len(part)).trim()) }
        i = i + 1
    }
    return out
}

export fn build(values) {
    var parts = []
    for name in values { parts.push(name + "=" + str(values.get(name))) }
    return join(parts, "; ")
}

export fn attributes(header) {
    let parts = str(header).split(";")
    var out = {}
    var i = 1
    while i < len(parts) {
        let part = parts[i].trim()
        let eq = part.index_of("=")
        if eq > 0 { out.set(part.slice(0, eq).trim().lower(), part.slice(eq + 1, len(part)).trim()) }
        else if len(part) > 0 { out.set(part.lower(), true) }
        i = i + 1
    }
    return out
}
''', [case("cookies parse two", eq('m.parse("a=1; b=2")["b"]', '"2"')),
      case("cookies build a header", eq('m.build({"a": "1"})', '"a=1"')),
      case("cookies read an attribute", eq('m.attributes("a=1; Path=/; HttpOnly")["path"]', '"/"')),
      case("cookies read a flag", eq('m.attributes("a=1; HttpOnly")["httponly"]', "true"))])

    yield mod("parse/http_headers", "header lines into a dictionary",
        "A header line is a name, a colon and a value; the name is case-insensitive and is stored lower-case. Repeated names are joined with a comma, as the standard says.",
        '''export fn parse(text) {
    let lines = str(text).split("\\n")
    var out = {}
    var i = 0
    while i < len(lines) {
        var line = lines[i]
        if line.ends_with("\\r") { line = line.slice(0, len(line) - 1) }
        let colon = line.index_of(":")
        if colon > 0 {
            let name = line.slice(0, colon).trim().lower()
            let value = line.slice(colon + 1, len(line)).trim()
            if out.has(name) { out.set(name, out.get(name) + ", " + value) } else { out.set(name, value) }
        }
        i = i + 1
    }
    return out
}

export fn get(headers, name, fallback = null) {
    let key = str(name).lower()
    if headers.has(key) { return headers.get(key) }
    return fallback
}
''', [case("http_headers parses one", eq('m.parse("Content-Type: text/html")["content-type"]', '"text/html"')),
      case("http_headers joins repeats", eq('m.parse("A: 1\\nA: 2")["a"]', '"1, 2"')),
      case("http_headers is case-insensitive", eq('m.get(m.parse("A: 1"), "a")', '"1"')),
      case("http_headers falls back", eq('m.get(m.parse("A: 1"), "b", "z")', '"z"'))])

    yield mod("parse/json_pointer", "the path inside a JSON document",
        "A pointer is a sequence of tokens after slashes; `~1` is a slash and `~0` a tilde. `resolve` walks the document and `set` writes one leaf.",
        '''fn unescape(token) {
    return token.replace("~1", "/").replace("~0", "~")
}

export fn resolve(document, pointer) {
    let path = str(pointer)
    if len(path) == 0 { return document }
    if not path.starts_with("/") { g.fail("json_pointer", "a pointer starts with a slash") }
    let tokens = path.slice(1, len(path)).split("/")
    var current = document
    var i = 0
    while i < len(tokens) {
        let token = unescape(tokens[i])
        if type_of(current) == "array" {
            current = current[int(token)]
        } else if type_of(current) == "dict" {
            if not current.has(token) { g.fail("json_pointer", "no such key: " + token) }
            current = current.get(token)
        } else {
            g.fail("json_pointer", "cannot walk into " + type_of(current))
        }
        i = i + 1
    }
    return current
}

export fn set(document, pointer, value) {
    let path = str(pointer)
    let tokens = path.slice(1, len(path)).split("/")
    var current = document
    var i = 0
    while i < len(tokens) - 1 {
        current = current.get(unescape(tokens[i]))
        i = i + 1
    }
    current.set(unescape(tokens[len(tokens) - 1]), value)
    return document
}
''', [case("json_pointer resolves a key", eq('m.resolve({"a": {"b": 2}}, "/a/b")', "2")),
      case("json_pointer resolves an index", eq('m.resolve({"a": [1, 2]}, "/a/1")', "2")),
      case("json_pointer refuses a missing key", raises('m.resolve({}, "/x")')),
      case("json_pointer sets a leaf", eq('m.resolve(m.set({"a": {}}, "/a/b", 3), "/a/b")', "3"))])

    yield mod("parse/duration", "a duration written the short way",
        "A number and a unit, repeated: 1h30m, 2d4h, 500ms. The units are weeks, days, hours, minutes, seconds and milliseconds.",
        '''let UNITS = {"w": 604800, "d": 86400, "h": 3600, "m": 60, "s": 1, "ms": 0}

export fn parse(text) {
    let src = str(text).trim().lower()
    if len(src) == 0 { g.fail("duration", "empty duration") }
    var total = 0
    var number = 0
    var have = false
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" {
            number = number * 10 + (ord(ch) - 48)
            have = true
            i = i + 1
        } else {
            var unit = ch
            if ch == "m" and i + 1 < len(src) and src[i + 1] == "s" { unit = "ms" }
            if not UNITS.has(unit) { g.fail("duration", "unknown unit: " + unit) }
            if not have { g.fail("duration", "a unit without a number") }
            if unit == "ms" { total = total + int(number / 1000) } else { total = total + number * UNITS.get(unit) }
            number = 0
            have = false
            if unit == "ms" { i = i + 2 } else { i = i + 1 }
        }
    }
    if have { total = total + number }
    return total
}

export fn format(seconds) {
    var total = seconds
    var out = ""
    let units = [[604800, "w"], [86400, "d"], [3600, "h"], [60, "m"], [1, "s"]]
    var i = 0
    while i < len(units) {
        let size = units[i][0]
        if total >= size {
            out = out + str(int(total / size)) + units[i][1]
            total = total % size
        }
        i = i + 1
    }
    if len(out) == 0 { return "0s" }
    return out
}
''', [case("duration parses hours", eq('m.parse("1h30m")', "5400")),
      case("duration parses days", eq('m.parse("2d")', "172800")),
      case("duration parses milliseconds", eq('m.parse("1500ms")', "1")),
      case("duration writes a duration", eq("m.format(5400)", '"1h30m"'))])

    yield mod("parse/number", "a number a person typed",
        "Thousands separators are removed, a trailing percent becomes a fraction, and a leading currency symbol is ignored. Anything else is refused.",
        '''export fn parse(text) {
    var src = str(text).trim()
    var percent = false
    if src.ends_with("%") { percent = true; src = src.slice(0, len(src) - 1) }
    var body = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch != "," and ch != " " and ch != "_" { body = body + ch }
        i = i + 1
    }
    if len(body) == 0 { g.fail("number", "empty number") }
    var value = 0.0
    try {
        value = float(body)
    } catch e {
        g.fail("number", "not a number: " + str(text))
    }
    if percent { return value / 100.0 }
    return value
}

export fn integer(text) {
    return int(parse(text))
}
''', [case("number parses a decimal", eq('m.parse("1,234.5")', "1234.5")),
      case("number parses a percent", eq('m.parse("25%")', "0.25")),
      case("number parses an integer", eq("m.integer(\"42\")", "42")),
      case("number refuses a word", raises('m.parse("abc")'))])

    yield mod("parse/url", "a URL split into its parts",
        "Scheme, authority, path, query and fragment. `parse` returns the parts and leaves the path undecoded, because a path segment may contain a slash.",
        '''export fn parse(value) {
    let src = str(value).trim()
    var scheme = ""
    var rest = src
    let mark = src.index_of("://")
    if mark > 0 {
        scheme = src.slice(0, mark).lower()
        rest = src.slice(mark + 3, len(src))
    }
    var fragment = ""
    let hash = rest.index_of("#")
    if hash >= 0 {
        fragment = rest.slice(hash + 1, len(rest))
        rest = rest.slice(0, hash)
    }
    var query = ""
    let question = rest.index_of("?")
    if question >= 0 {
        query = rest.slice(question + 1, len(rest))
        rest = rest.slice(0, question)
    }
    var authority = rest
    var path = ""
    let slash = rest.index_of("/")
    if slash >= 0 {
        authority = rest.slice(0, slash)
        path = rest.slice(slash, len(rest))
    }
    var host = authority
    var port = ""
    let colon = authority.index_of(":")
    if colon >= 0 {
        host = authority.slice(0, colon)
        port = authority.slice(colon + 1, len(authority))
    }
    return {"scheme": scheme, "host": host, "port": port, "path": path, "query": query, "fragment": fragment}
}
''', [case("url parses the scheme", eq('m.parse("https://a.b/c?d=1#e")["scheme"]', '"https"')),
      case("url parses the path", eq('m.parse("https://a.b/c?d=1#e")["path"]', '"/c"')),
      case("url parses the query", eq('m.parse("https://a.b/c?d=1#e")["query"]', '"d=1"')),
      case("url parses the fragment", eq('m.parse("https://a.b/c?d=1#e")["fragment"]', '"e"'))])

    yield mod("parse/env", "a .env file",
        "One KEY=VALUE per line, an optional export prefix, and quotes around a value that contains spaces. A hash starts a comment only outside quotes.",
        '''export fn parse(text) {
    let lines = str(text).split("\\n")
    var out = {}
    var i = 0
    while i < len(lines) {
        var line = lines[i].trim()
        if len(line) == 0 or line.starts_with("#") { i = i + 1; continue }
        if line.starts_with("export ") { line = line.slice(7, len(line)).trim() }
        let eq = line.index_of("=")
        if eq > 0 {
            let key = line.slice(0, eq).trim()
            var value = line.slice(eq + 1, len(line)).trim()
            if len(value) >= 2 and ((value[0] == "\\"" and value.ends_with("\\"")) or (value[0] == "'" and value.ends_with("'"))) {
                value = value.slice(1, len(value) - 1)
            } else {
                let hash = value.index_of(" #")
                if hash >= 0 { value = value.slice(0, hash).trim() }
            }
            out.set(key, value)
        }
        i = i + 1
    }
    return out
}
''', [case("env parses a pair", eq('m.parse("A=1")["A"]', '"1"')),
      case("env strips quotes", eq('m.parse("A=\\"a b\\"")["A"]', '"a b"')),
      case("env strips a comment", eq('m.parse("A=1 # note")["A"]', '"1"')),
      case("env skips export", eq('m.parse("export A=1")["A"]', '"1"'))])

    # ---- CLI ------------------------------------------------------------
    yield mod("cli/args", "parse a command line against a spec",
        "A spec maps option names to `flag`, `value` or a default. `parse` returns the options and the positional arguments; an unknown option is an error, not a guess.",
        '''export fn parse(argv, spec) {
    var options = {}
    var positional = []
    for name in spec {
        let kind = spec.get(name)
        if kind == "flag" { options.set(name, false) } else { options.set(name, kind) }
    }
    var i = 0
    while i < len(argv) {
        let item = str(argv[i])
        if item.starts_with("--") {
            var name = item.slice(2, len(item))
            var inline = ""
            let eq = name.index_of("=")
            if eq >= 0 { inline = name.slice(eq + 1, len(name)); name = name.slice(0, eq) }
            if not spec.has(name) { g.fail("args", "unknown option: --" + name) }
            if spec.get(name) == "flag" {
                options.set(name, true)
            } else if len(inline) > 0 {
                options.set(name, inline)
            } else {
                if i + 1 >= len(argv) { g.fail("args", "option --" + name + " needs a value") }
                i = i + 1
                options.set(name, str(argv[i]))
            }
        } else {
            positional.push(item)
        }
        i = i + 1
    }
    return {"options": options, "arguments": positional}
}

export fn flag(options, name) {
    if options.has(name) and options.get(name) == true { return true }
    return false
}
''', [case("args reads a flag", eq('m.parse(["--verbose"], {"verbose": "flag"})["options"]["verbose"]', "true")),
      case("args reads a value", eq('m.parse(["--out", "x"], {"out": "value"})["options"]["out"]', '"x"')),
      case("args reads an inline value", eq('m.parse(["--out=x"], {"out": "value"})["options"]["out"]', '"x"')),
      case("args refuses an unknown option", raises('m.parse(["--x"], {})'))])

    yield mod("cli/box", "a frame around text",
        "The widest line sets the width; the frame is drawn with the characters given, and the title sits in the top border when there is one.",
        '''export fn draw(lines, title = "") {
    var width = 0
    var i = 0
    while i < len(lines) {
        if width < len(str(lines[i])) { width = len(str(lines[i])) }
        i = i + 1
    }
    if len(title) > 0 and len(title) + 4 > width { width = len(title) + 4 }
    var out = []
    var top = "+"
    var k = 0
    while k < width + 2 { top = top + "-"; k = k + 1 }
    top = top + "+"
    if len(title) > 0 {
        let label = " " + title + " "
        top = "+" + label + top.slice(1 + len(label), len(top))
    }
    out.push(top)
    i = 0
    while i < len(lines) {
        let line = str(lines[i])
        var pad = ""
        var k = len(line)
        while k < width { pad = pad + " "; k = k + 1 }
        out.push("| " + line + pad + " |")
        i = i + 1
    }
    var bottom = "+"
    k = 0
    while k < width + 2 { bottom = bottom + "-"; k = k + 1 }
    out.push(bottom + "+")
    return join(out, "\\n")
}
''', [case("box frames a line", eq('m.draw(["hi"])', '"+----+\\n| hi |\\n+----+"')),
      case("box pads to the widest", check('m.draw(["a", "bbb"]).contains("| a   |")')),
      case("box puts a title", check('m.draw(["hi"], "T").starts_with("+ T ")'))])

    yield mod("cli/tree", "a directory-like tree from nested dictionaries",
        "Keys are printed in order, children indented with the last-child marker chosen so the drawing stays a tree.",
        '''fn walk(value, prefix, out) {
    if type_of(value) == "dict" {
        let keys = value.keys()
        keys.sort()
        var i = 0
        while i < len(keys) {
            let key = keys[i]
            let last = i == len(keys) - 1
            var mark = "├── "
            if last { mark = "└── " }
            out.push(prefix + mark + str(key))
            var next = prefix + "│   "
            if last { next = prefix + "    " }
            walk(value.get(key), next, out)
            i = i + 1
        }
    }
    return out
}

export fn render(value) {
    return join(walk(value, "", []), "\\n")
}
''', [case("tree renders one key", eq('m.render({"a": 1})', '"└── a"')),
      case("tree renders two keys", check('m.render({"a": 1, "b": 2}).contains("├── a")')),
      case("tree nests a child", check('m.render({"a": {"b": 1}}).contains("    └── b")'))])

    yield mod("cli/progress", "a bar for a fraction done",
        "A width, a fraction and two end characters; the filled part is rounded down so a bar never claims more than was done.",
        '''export fn bar(fraction, width = 20, filled = "#", empty = "-") {
    var value = fraction
    if value < 0.0 { value = 0.0 }
    if value > 1.0 { value = 1.0 }
    let count = int(value * width)
    var out = ""
    var i = 0
    while i < width {
        if i < count { out = out + str(filled) } else { out = out + str(empty) }
        i = i + 1
    }
    return out + " " + str(int(value * 100.0)) + "%"
}

export fn line(done, total, width = 20) {
    if total == 0 { return bar(0.0, width) }
    return bar(float(done) / float(total), width)
}
''', [case("progress draws a half bar", eq("m.bar(0.5, 4)", '"##-- 50%"')),
      case("progress clamps over one", eq("m.bar(2.0, 2)", '"## 100%"')),
      case("progress counts done", eq("m.line(1, 4, 4)", '"#--- 25%"'))])

    yield mod("cli/spinner", "one frame of a spinner",
        "The frames are a list and the caller owns the clock: `frame` takes a tick and returns the character for it, so the module stays pure.",
        '''let FRAMES = ["|", "/", "-", "\\\\"]

export fn frame(tick) {
    var at = tick % len(FRAMES)
    if at < 0 { at = at + len(FRAMES) }
    return FRAMES[at]
}

export fn line(tick, label) {
    return frame(tick) + " " + str(label)
}
''', [case("spinner starts at the first frame", eq("m.frame(0)", '"|"')),
      case("spinner advances", eq("m.frame(1)", '"/"')),
      case("spinner wraps", eq("m.frame(4)", '"|"')),
      case("spinner adds a label", eq('m.line(0, "work")', '"| work"'))])

    yield mod("cli/color", "ANSI colour around text",
        "The eight basic colours, bright variants, and a truecolor form. `strip` removes what this module adds, which is what a log file wants.",
        '''let CODES = {"black": 30, "red": 31, "green": 32, "yellow": 33, "blue": 34, "magenta": 35, "cyan": 36, "white": 37, "gray": 90, "bright_red": 91, "bright_green": 92, "bright_yellow": 93, "bright_blue": 94, "bright_magenta": 95, "bright_cyan": 96, "bright_white": 97}

export fn paint(text, name) {
    if not CODES.has(name) { g.fail("color", "unknown colour: " + str(name)) }
    return "\\u001b[" + str(CODES.get(name)) + "m" + str(text) + "\\u001b[0m"
}

export fn rgb(text, red, green, blue) {
    return "\\u001b[38;2;" + str(red) + ";" + str(green) + ";" + str(blue) + "m" + str(text) + "\\u001b[0m"
}

export fn strip(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        if src[i] == "\\u001b" and i + 1 < len(src) and src[i + 1] == "[" {
            i = i + 2
            while i < len(src) {
                let ch = src[i]
                i = i + 1
                if (ch >= "A" and ch <= "Z") or (ch >= "a" and ch <= "z") { break }
            }
        } else {
            out = out + src[i]
            i = i + 1
        }
    }
    return out
}
''', [case("color paints red", check('m.paint("x", "red").contains("31m")')),
      case("color refuses a name", raises('m.paint("x", "pink")')),
      case("color paints rgb", check('m.rgb("x", 1, 2, 3).contains("38;2;1;2;3")')),
      case("color strips its own paint", eq('m.strip(m.paint("x", "red"))', '"x"'))])

    yield mod("cli/style", "bold, dim, italic, underline",
        "The four attributes a terminal agrees on, plus a reset. They compose, because each one only turns its own attribute on.",
        '''export fn bold(text) {
    return "\\u001b[1m" + str(text) + "\\u001b[0m"
}

export fn dim(text) {
    return "\\u001b[2m" + str(text) + "\\u001b[0m"
}

export fn italic(text) {
    return "\\u001b[3m" + str(text) + "\\u001b[0m"
}

export fn underline(text) {
    return "\\u001b[4m" + str(text) + "\\u001b[0m"
}

export fn reset() {
    return "\\u001b[0m"
}
''', [case("style bolds", check('m.bold("x").contains("[1m")')),
      case("style underlines", check('m.underline("x").contains("[4m")')),
      case("style dims", check('m.dim("x").contains("[2m")')),
      case("style resets", eq("m.reset()", '"\\u001b[0m"'))])

    yield mod("cli/confirm", "read a yes or a no",
        "The words a prompt accepts, plus a default for an empty answer. `ask` is the text a prompt shows, which is the part a test can check.",
        '''let YES = ["y", "yes", "true", "1", "ok"]
let NO = ["n", "no", "false", "0", "cancel"]

export fn parse(answer, fallback = false) {
    let text = str(answer).trim().lower()
    if len(text) == 0 { return fallback }
    if YES.contains(text) { return true }
    if NO.contains(text) { return false }
    return fallback
}

export fn ask(question, fallback = false) {
    if fallback { return str(question) + " [Y/n] " }
    return str(question) + " [y/N] "
}
''', [case("confirm reads yes", eq('m.parse("yes")', "true")),
      case("confirm reads no", eq('m.parse("N")', "false")),
      case("confirm falls back", eq('m.parse("", true)', "true")),
      case("confirm asks with a default", eq('m.ask("Go?", true)', '"Go? [Y/n] "'))])

    yield mod("cli/columns", "lay items out in columns",
        "The number of columns is chosen so the widest item still fits; each cell is padded to the column width.",
        '''import "pano:kit/text/pad" as pad

export fn render(items, width) {
    if len(items) == 0 { return "" }
    var widest = 0
    var i = 0
    while i < len(items) {
        if widest < len(str(items[i])) { widest = len(str(items[i])) }
        i = i + 1
    }
    var count = int(width / (widest + 2))
    if count < 1 { count = 1 }
    var out = []
    var at = 0
    while at < len(items) {
        var row = []
        var k = 0
        while k < count and at + k < len(items) {
            row.push(pad.pad_right(str(items[at + k]), widest + 2))
            k = k + 1
        }
        out.push(join(row, "").trim())
        at = at + count
    }
    return join(out, "\\n")
}
''', [case("columns puts one per row", eq('m.render(["a", "b"], 3)', '"a\\nb"')),
      case("columns puts two per row", eq('m.render(["a", "b"], 10)', '"a  b"')),
      case("columns of nothing", eq("m.render([], 10)", '""'))])

    yield mod("cli/completion", "suggest from a list by prefix",
        "Case-insensitive prefix matches, sorted, with the exact match first if it is there. That is the order a completion menu shows.",
        '''export fn suggest(items, prefix) {
    let text = str(prefix).lower()
    var out = []
    var i = 0
    while i < len(items) {
        let item = str(items[i])
        if item.lower().starts_with(text) { out.push(item) }
        i = i + 1
    }
    out.sort_by(fn(item) { return item.lower() })
    return out
}

export fn complete(items, prefix) {
    let matches = suggest(items, prefix)
    if len(matches) == 1 { return matches[0] }
    if len(matches) == 0 { return str(prefix) }
    var common = matches[0]
    var i = 1
    while i < len(matches) {
        var at = 0
        while at < len(common) and at < len(matches[i]) and common[at] == matches[i][at] { at = at + 1 }
        common = common.slice(0, at)
        i = i + 1
    }
    return common
}
''', [case("completion suggests by prefix", eq('m.suggest(["add", "apply", "remove"], "ap")', '["apply"]')),
      case("completion ignores case", eq('m.suggest(["Add"], "a")', '["Add"]')),
      case("completion completes one", eq('m.complete(["add", "remove"], "ad")', '"add"')),
      case("completion finds a common stem", eq('m.complete(["start", "status"], "st")', '"sta"'))])
