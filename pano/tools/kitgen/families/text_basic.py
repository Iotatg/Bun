"""pano:kit/text — trimming, padding, affixes, searching and replacing."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'
W = 'import "pano:kit/text/words" as w\n\n'


def mod(name, summary, doc, body, tests, imports=G):
    return Module(path="text/" + name, summary=summary, doc=doc, code=imports + body, tests=tests)


def modules():
    # ---- trimming -------------------------------------------------------
    yield mod("trim", "take space off one end or both",
        """Whitespace means the four characters a line can carry: space, tab,
carriage return and newline. Nothing here consults a locale.""",
        '''export fn trim(text) {
    let src = g.need_string("trim", "text", text)
    var start = 0
    var end = len(src)
    while start < end and is_space(src[start]) { start = start + 1 }
    while end > start and is_space(src[end - 1]) { end = end - 1 }
    return src.slice(start, end)
}

fn is_space(ch) {
    return ch == " " or ch == "\\t" or ch == "\\n" or ch == "\\r"
}

export fn trim_start(text) {
    let src = g.need_string("trim", "text", text)
    var start = 0
    while start < len(src) and is_space(src[start]) { start = start + 1 }
    return src.slice(start, len(src))
}

export fn trim_end(text) {
    let src = g.need_string("trim", "text", text)
    var end = len(src)
    while end > 0 and is_space(src[end - 1]) { end = end - 1 }
    return src.slice(0, end)
}

export fn trim_chars(text, chars) {
    let src = g.need_string("trim", "text", text)
    let cut = g.need_string("trim", "chars", chars)
    var start = 0
    var end = len(src)
    while start < end and cut.contains(src[start]) { start = start + 1 }
    while end > start and cut.contains(src[end - 1]) { end = end - 1 }
    return src.slice(start, end)
}

export fn trim_lines(text) {
    let lines = g.need_string("trim", "text", text).split("\\n")
    var out = []
    var i = 0
    while i < len(lines) {
        out.push(trim_end(lines[i]))
        i = i + 1
    }
    return join(out, "\\n")
}

export fn normalize_space(text) {
    let src = g.need_string("normalize_space", "text", text)
    var out = ""
    var pending = false
    var i = 0
    while i < len(src) {
        if is_space(src[i]) {
            pending = true
        } else {
            if pending and len(out) > 0 { out = out + " " }
            out = out + src[i]
            pending = false
        }
        i = i + 1
    }
    return out
}
''',
        [case("trim takes both ends", eq('m.trim("  hi  ")', '"hi"')),
         case("trim_start takes the left", eq('m.trim_start("  hi ")', '"hi "')),
         case("trim_end takes the right", eq('m.trim_end(" hi  ")', '" hi"')),
         case("trim_chars takes a set", eq('m.trim_chars("xxhixx", "x")', '"hi"')),
         case("trim_lines cleans each line", eq('m.trim_lines("a  \\nb  ")', '"a\\nb"')),
         case("normalize_space collapses runs", eq('m.normalize_space(" a   b ")', '"a b"')),
         case("trim refuses a non-string", raises('m.trim(1)'))])

    # ---- padding --------------------------------------------------------
    yield mod("pad", "fill to a width",
        """A width is counted in characters, not bytes, and a pad that is
already wide enough is returned unchanged. The fill is one character.""",
        '''export fn pad_left(text, width, fill = " ") {
    let src = str(text)
    let ch = str(fill)
    if len(ch) != 1 { g.fail("pad", "fill must be one character") }
    var out = src
    while len(out) < width { out = ch + out }
    return out
}

export fn pad_right(text, width, fill = " ") {
    let src = str(text)
    let ch = str(fill)
    if len(ch) != 1 { g.fail("pad", "fill must be one character") }
    var out = src
    while len(out) < width { out = out + ch }
    return out
}

export fn pad_center(text, width, fill = " ") {
    let src = str(text)
    if len(src) >= width { return src }
    let total = width - len(src)
    let left = total / 2
    let right = total - left
    return pad_left("", left, fill) + src + pad_right("", right, fill)
}

export fn zero_pad(value, width) {
    let text = str(value)
    var sign = ""
    var body = text
    if len(text) > 0 and (text[0] == "-" or text[0] == "+") {
        sign = text[0]
        body = text.slice(1, len(text))
    }
    var room = width
    if len(sign) > 0 { room = width - 1 }
    return sign + pad_left(body, room, "0")
}

export fn pad_number(value, width) {
    return zero_pad(value, width)
}

export fn ljust(text, width, fill = " ") {
    return pad_right(text, width, fill)
}

export fn rjust(text, width, fill = " ") {
    return pad_left(text, width, fill)
}

export fn center(text, width, fill = " ") {
    return pad_center(text, width, fill)
}
''',
        [case("pad_left fills the left", eq('m.pad_left("7", 3, "0")', '"007"')),
         case("pad_right fills the right", eq('m.pad_right("ab", 4, ".")', '"ab.."')),
         case("pad_center splits the gap", eq('m.pad_center("ab", 6, "-")', '"--ab--"')),
         case("zero_pad keeps a sign", eq('m.zero_pad(-42, 5)', '"-0042"')),
         case("pad leaves a wide string alone", eq('m.pad_left("abcd", 2)', '"abcd"')),
         case("pad refuses a long fill", raises('m.pad_left("a", 3, "xx")'))])

    # ---- affixes --------------------------------------------------------
    yield mod("affix", "put a prefix or suffix on, or take one off",
        """`ensure_` is idempotent: calling it twice adds one prefix, not two.
`strip_` removes one occurrence from the named end and leaves the text
alone when it is not there.""",
        '''export fn ensure_prefix(text, prefix) {
    let src = str(text)
    let part = str(prefix)
    if src.starts_with(part) { return src }
    return part + src
}

export fn ensure_suffix(text, suffix) {
    let src = str(text)
    let part = str(suffix)
    if src.ends_with(part) { return src }
    return src + part
}

export fn strip_prefix(text, prefix) {
    let src = str(text)
    let part = str(prefix)
    if len(part) > 0 and src.starts_with(part) { return src.slice(len(part), len(src)) }
    return src
}

export fn strip_suffix(text, suffix) {
    let src = str(text)
    let part = str(suffix)
    if len(part) > 0 and src.ends_with(part) { return src.slice(0, len(src) - len(part)) }
    return src
}

export fn wrap(text, left, right) {
    return str(left) + str(text) + str(right)
}

export fn unwrap(text, left, right) {
    let src = str(text)
    var body = src
    if len(str(left)) > 0 and body.starts_with(str(left)) {
        body = body.slice(len(str(left)), len(body))
    }
    if len(str(right)) > 0 and body.ends_with(str(right)) {
        body = body.slice(0, len(body) - len(str(right)))
    }
    return body
}
''',
        [case("ensure_prefix adds once", eq('m.ensure_prefix("b", "a")', '"ab"')),
         case("ensure_prefix is idempotent", eq('m.ensure_prefix("ab", "a")', '"ab"')),
         case("ensure_suffix adds once", eq('m.ensure_suffix("a", "b")', '"ab"')),
         case("strip_prefix removes it", eq('m.strip_prefix("ab", "a")', '"b"')),
         case("strip_prefix leaves a miss alone", eq('m.strip_prefix("ab", "x")', '"ab"')),
         case("strip_suffix removes it", eq('m.strip_suffix("ab", "b")', '"a"')),
         case("wrap adds both ends", eq('m.wrap("x", "[", "]")', '"[x]"')),
         case("unwrap takes both ends", eq('m.unwrap("[x]", "[", "]")', '"x"'))])

    # ---- searching ------------------------------------------------------
    yield mod("search", "where a piece of text is, and how often",
        """Every index is a character index, zero-based, and `-1` means "not
there" — the same answer `index_of` gives. `find_all` returns every
start position, overlapping matches included.""",
        '''export fn index_of(text, needle) {
    return str(text).index_of(str(needle))
}

export fn last_index_of(text, needle) {
    let src = str(text)
    let part = str(needle)
    if len(part) == 0 { return len(src) }
    var at = -1
    var i = 0
    while i + len(part) <= len(src) {
        if src.slice(i, i + len(part)) == part { at = i }
        i = i + 1
    }
    return at
}

export fn count_occurrences(text, needle) {
    let src = str(text)
    let part = str(needle)
    if len(part) == 0 { return 0 }
    var total = 0
    var i = 0
    while i + len(part) <= len(src) {
        if src.slice(i, i + len(part)) == part {
            total = total + 1
            i = i + len(part)
        } else {
            i = i + 1
        }
    }
    return total
}

export fn find_all(text, needle) {
    let src = str(text)
    let part = str(needle)
    var out = []
    if len(part) == 0 { return out }
    var i = 0
    while i + len(part) <= len(src) {
        if src.slice(i, i + len(part)) == part { out.push(i) }
        i = i + 1
    }
    return out
}

export fn contains_all(text, needles) {
    let src = str(text)
    var i = 0
    while i < len(needles) {
        if not src.contains(str(needles[i])) { return false }
        i = i + 1
    }
    return true
}

export fn contains_any(text, needles) {
    let src = str(text)
    var i = 0
    while i < len(needles) {
        if src.contains(str(needles[i])) { return true }
        i = i + 1
    }
    return false
}

export fn starts_with_any(text, prefixes) {
    let src = str(text)
    var i = 0
    while i < len(prefixes) {
        if src.starts_with(str(prefixes[i])) { return true }
        i = i + 1
    }
    return false
}

export fn ends_with_any(text, suffixes) {
    let src = str(text)
    var i = 0
    while i < len(suffixes) {
        if src.ends_with(str(suffixes[i])) { return true }
        i = i + 1
    }
    return false
}

export fn word_count(text) {
    return len(w.words(text))
}

export fn line_count(text) {
    let src = str(text)
    if len(src) == 0 { return 0 }
    return len(src.split("\\n"))
}
''',
        [case("index_of finds a position", eq('m.index_of("banana", "na")', '2')),
         case("last_index_of finds the last", eq('m.last_index_of("banana", "na")', '4')),
         case("count_occurrences counts without overlap", eq('m.count_occurrences("aaaa", "aa")', '2')),
         case("find_all lists every start", eq('m.find_all("aaaa", "aa")', '[0, 1, 2]')),
         case("contains_all needs every needle", eq('m.contains_all("abc", ["a", "c"])', 'true')),
         case("contains_any needs one", eq('m.contains_any("abc", ["z", "c"])', 'true')),
         case("starts_with_any", eq('m.starts_with_any("abc", ["x", "ab"])', 'true')),
         case("ends_with_any", eq('m.ends_with_any("abc", ["x", "bc"])', 'true')),
         case("word_count counts words", eq('m.word_count("one two three")', '3')),
         case("line_count counts lines", eq('m.line_count("a\\nb")', '2'))], imports=G + W)

    # ---- replacing ------------------------------------------------------
    yield mod("replace", "change the first, the last, or every occurrence",
        """A replacement is literal text, not a pattern: the toolkit has no
regular expressions of its own, and a function that quietly interpreted
`$` would be a different function. `replace_all` scans left to right and
does not re-examine what it just wrote.""",
        '''export fn replace_first(text, needle, replacement) {
    let src = str(text)
    let part = str(needle)
    if len(part) == 0 { return src }
    let at = src.index_of(part)
    if at < 0 { return src }
    return src.slice(0, at) + str(replacement) + src.slice(at + len(part), len(src))
}

export fn replace_last(text, needle, replacement) {
    let src = str(text)
    let part = str(needle)
    if len(part) == 0 { return src }
    var at = -1
    var i = 0
    while i + len(part) <= len(src) {
        if src.slice(i, i + len(part)) == part { at = i }
        i = i + 1
    }
    if at < 0 { return src }
    return src.slice(0, at) + str(replacement) + src.slice(at + len(part), len(src))
}

export fn replace_all(text, needle, replacement) {
    let src = str(text)
    let part = str(needle)
    if len(part) == 0 { return src }
    var out = ""
    var i = 0
    while i < len(src) {
        if i + len(part) <= len(src) and src.slice(i, i + len(part)) == part {
            out = out + str(replacement)
            i = i + len(part)
        } else {
            out = out + src[i]
            i = i + 1
        }
    }
    return out
}

export fn remove(text, needle) {
    return replace_all(text, needle, "")
}

export fn remove_all(text, needles) {
    var out = str(text)
    var i = 0
    while i < len(needles) {
        out = replace_all(out, str(needles[i]), "")
        i = i + 1
    }
    return out
}

export fn translate(text, before, after) {
    let src = str(text)
    let a = str(before)
    let b = str(after)
    if len(a) != len(b) { g.fail("translate", "the two alphabets must be the same length") }
    var out = ""
    var i = 0
    while i < len(src) {
        let at = a.index_of(src[i])
        if at >= 0 { out = out + b[at] } else { out = out + src[i] }
        i = i + 1
    }
    return out
}

export fn expand_tabs(text, width = 4) {
    let src = str(text)
    var out = ""
    var column = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch == "\\t" {
            let spaces = width - (column % width)
            var k = 0
            while k < spaces { out = out + " "; k = k + 1 }
            column = column + spaces
        } else if ch == "\\n" {
            out = out + ch
            column = 0
        } else {
            out = out + ch
            column = column + 1
        }
        i = i + 1
    }
    return out
}

export fn squeeze(text, ch) {
    let src = str(text)
    let target = str(ch)
    var out = ""
    var i = 0
    while i < len(src) {
        if src[i] == target and len(out) > 0 and out[len(out) - 1] == target {
            i = i + 1
            continue
        }
        out = out + src[i]
        i = i + 1
    }
    return out
}
''',
        [case("replace_first changes one", eq('m.replace_first("a-a", "a", "b")', '"b-a"')),
         case("replace_last changes the last", eq('m.replace_last("a-a", "a", "b")', '"a-b"')),
         case("replace_all changes every one", eq('m.replace_all("a-a", "a", "b")', '"b-b"')),
         case("replace_all does not rescan", eq('m.replace_all("aa", "a", "aa")', '"aaaa"')),
         case("remove deletes", eq('m.remove("a-b", "-")', '"ab"')),
         case("translate maps letters", eq('m.translate("abc", "abc", "bcd")', '"bcd"')),
         case("translate refuses unequal alphabets", raises('m.translate("a", "ab", "c")')),
         case("expand_tabs reaches the stop", eq('m.expand_tabs("a\\tb", 4)', '"a   b"')),
         case("squeeze folds runs", eq('m.squeeze("aaab", "a")', '"ab"'))])
