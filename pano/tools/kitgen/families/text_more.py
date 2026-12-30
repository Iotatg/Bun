"""pano:kit/text — layout, counting, naming and the small formats."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'
W = 'import "pano:kit/text/words" as w\n\n'


def mod(name, summary, doc, body, tests, imports=G):
    return Module(path="text/" + name, summary=summary, doc=doc, code=imports + body, tests=tests)


def modules():
    yield mod("wrap", "break text into lines at a width",
        "Words are packed greedily; a word longer than the width is split rather than allowed to overflow.",
        '''export fn text(source, width) {
    g.need_int("wrap", "width", width)
    if width < 1 { g.fail("wrap", "width must be positive") }
    let src = str(source)
    var out = []
    var line = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch == "\\n" {
            out.push(line)
            line = ""
        } else if len(line) >= width {
            out.push(line)
            line = ch
        } else {
            line = line + ch
        }
        i = i + 1
    }
    out.push(line)
    return join(out, "\\n")
}

export fn words(source, width) {
    let parts = w.words(source)
    var lines = []
    var line = ""
    var i = 0
    while i < len(parts) {
        let word = parts[i]
        if len(line) == 0 {
            line = word
        } else if len(line) + 1 + len(word) <= width {
            line = line + " " + word
        } else {
            lines.push(line)
            line = word
        }
        i = i + 1
    }
    if len(line) > 0 { lines.push(line) }
    return join(lines, "\\n")
}
''', [case("wrap cuts at the width", eq('m.text("abcdef", 3)', '"abc\\ndef"')),
      case("wrap keeps a newline", eq('m.text("a\\nb", 5)', '"a\\nb"')),
      case("wrap packs words", eq('m.words("one two three", 7)', '"one two\\nthree"')),
      case("wrap refuses a zero width", raises('m.text("a", 0)'))], imports=G + W)

    yield mod("truncate", "shorten text to a width",
        "The suffix is counted inside the width, so the result is never longer than asked. `middle` keeps both ends and drops the centre.",
        '''export fn text(source, width, suffix = "...") {
    let src = str(source)
    let tail = str(suffix)
    if width <= 0 { return "" }
    if len(src) <= width { return src }
    if len(tail) >= width { return src.slice(0, width) }
    return src.slice(0, width - len(tail)) + tail
}

export fn words(source, width, suffix = "...") {
    let src = str(source)
    let tail = str(suffix)
    if len(src) <= width { return src }
    if width <= len(tail) { return text(src, width, tail) }
    let cut = src.slice(0, width - len(tail))
    var at = len(cut)
    while at > 0 and cut[at - 1] != " " { at = at - 1 }
    if at == 0 { return text(src, width, tail) }
    return cut.slice(0, at - 1) + tail
}

export fn middle(source, width, marker = "...") {
    let src = str(source)
    let mark = str(marker)
    if len(src) <= width { return src }
    if width <= len(mark) { return src.slice(0, width) }
    let keep = width - len(mark)
    let left = int(keep / 2)
    let right = keep - left
    return src.slice(0, left) + mark + src.slice(len(src) - right, len(src))
}
''', [case("truncate cuts and marks", eq('m.text("abcdef", 4)', '"a..."')),
      case("truncate leaves short text alone", eq('m.text("abc", 5)', '"abc"')),
      case("truncate cuts at a word", eq('m.words("one two three", 8)', '"one..."')),
      case("truncate keeps both ends", eq('m.middle("abcdefgh", 5)', '"a...h"'))])

    yield mod("indent", "add or remove leading space",
        "`by` adds a prefix to every non-empty line, `dedent` removes the longest common indentation, and `hanging` indents all but the first line.",
        '''fn lines_of(source) {
    return str(source).split("\\n")
}

export fn by(source, prefix) {
    let lines = lines_of(source)
    var out = []
    var i = 0
    while i < len(lines) {
        if len(lines[i]) == 0 { out.push(lines[i]) } else { out.push(str(prefix) + lines[i]) }
        i = i + 1
    }
    return join(out, "\\n")
}

export fn dedent(source) {
    let lines = lines_of(source)
    var common = -1
    var i = 0
    while i < len(lines) {
        let line = lines[i]
        if len(line) > 0 {
            var at = 0
            while at < len(line) and (line[at] == " " or line[at] == "\\t") { at = at + 1 }
            if common < 0 or at < common { common = at }
        }
        i = i + 1
    }
    if common <= 0 { return str(source) }
    var out = []
    i = 0
    while i < len(lines) {
        let line = lines[i]
        if len(line) >= common { out.push(line.slice(common, len(line))) } else { out.push("") }
        i = i + 1
    }
    return join(out, "\\n")
}

export fn hanging(source, prefix) {
    let lines = lines_of(source)
    var out = []
    var i = 0
    while i < len(lines) {
        if i == 0 { out.push(lines[i]) } else if len(lines[i]) == 0 { out.push("") } else { out.push(str(prefix) + lines[i]) }
        i = i + 1
    }
    return join(out, "\\n")
}
''', [case("indent adds a prefix", eq('m.by("a\\nb", "  ")', '"  a\\n  b"')),
      case("indent skips empty lines", eq('m.by("a\\n\\nb", ">")', '">a\\n\\n>b"')),
      case("indent removes common space", eq('m.dedent("  a\\n  b")', '"a\\nb"')),
      case("indent hangs the rest", eq('m.hanging("a\\nb", "  ")', '"a\\n  b"'))])

    yield mod("slugify", "a URL-safe form of a title",
        "Accents are folded, words are lower-cased, everything else becomes one hyphen, and leading and trailing hyphens are removed.",
        '''import "pano:kit/text/ascii_fold" as fold

export fn slug(source) {
    let text = fold.fold(str(source)).lower()
    var out = ""
    var pending = false
    var i = 0
    while i < len(text) {
        let ch = text[i]
        let keep = (ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9")
        if keep {
            if pending and len(out) > 0 { out = out + "-" }
            out = out + ch
            pending = false
        } else {
            pending = true
        }
        i = i + 1
    }
    return out
}

export fn equal(left, right) {
    return slug(left) == slug(right)
}
''', [case("slugify folds a title", eq('m.slug("Hello, World!")', '"hello-world"')),
      case("slugify folds accents", eq('m.slug("Café au lait")', '"cafe-au-lait"')),
      case("slugify drops extra hyphens", eq('m.slug("  a  --  b  ")', '"a-b"')),
      case("slugify compares two titles", eq('m.equal("Hello World", "hello-world")', "true"))])

    yield mod("ascii_fold", "remove the accents from Latin text",
        "A table of the common accented letters, then a pass that copies everything else. It is a fold, not a transliteration: a letter with no entry is left alone.",
        '''let TABLE = {"à": "a", "á": "a", "â": "a", "ã": "a", "ä": "a", "å": "a", "æ": "ae", "ç": "c", "è": "e", "é": "e", "ê": "e", "ë": "e", "ì": "i", "í": "i", "î": "i", "ï": "i", "ñ": "n", "ò": "o", "ó": "o", "ô": "o", "õ": "o", "ö": "o", "ø": "o", "ù": "u", "ú": "u", "û": "u", "ü": "u", "ý": "y", "ÿ": "y", "ß": "ss", "À": "A", "Á": "A", "Â": "A", "Ã": "A", "Ä": "A", "Å": "A", "Æ": "AE", "Ç": "C", "È": "E", "É": "E", "Ê": "E", "Ë": "E", "Ì": "I", "Í": "I", "Î": "I", "Ï": "I", "Ñ": "N", "Ò": "O", "Ó": "O", "Ô": "O", "Õ": "O", "Ö": "O", "Ø": "O", "Ù": "U", "Ú": "U", "Û": "U", "Ü": "U", "Ý": "Y"}

export fn fold(source) {
    let src = str(source)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if TABLE.has(ch) { out = out + TABLE.get(ch) } else { out = out + ch }
        i = i + 1
    }
    return out
}

export fn is_ascii(source) {
    let src = str(source)
    var i = 0
    while i < len(src) {
        if ord(src[i]) > 127 { return false }
        i = i + 1
    }
    return true
}
''', [case("ascii_fold removes an accent", eq('m.fold("café")', '"cafe"')),
      case("ascii_fold expands a ligature", eq('m.fold("Straße")', '"Strasse"')),
      case("ascii_fold keeps ascii", eq('m.fold("plain")', '"plain"')),
      case("ascii_fold recognises ascii", eq('m.is_ascii("plain")', "true"))])

    yield mod("initials", "the first letter of every word",
        "Upper-cased and joined; `of_name` takes at most `limit` letters, which is what an avatar shows.",
        '''import "pano:kit/text/words" as w

export fn of(source) {
    let parts = w.words(source)
    var out = ""
    var i = 0
    while i < len(parts) { out = out + parts[i][0].upper(); i = i + 1 }
    return out
}

export fn of_name(source, limit) {
    let all = of(source)
    if len(all) <= limit { return all }
    return all.slice(0, limit)
}
''', [case("initials takes first letters", eq('m.of("Ada Lovelace")', '"AL"')),
      case("initials ignores punctuation", eq('m.of("Jean-Luc Picard")', '"JLP"')),
      case("initials limits a name", eq('m.of_name("Ada Lovelace", 1)', '"A"'))], imports=G + W)

    yield mod("pangram", "text that uses every letter",
        "A pangram contains all twenty-six letters at least once; `missing` names the ones that are absent.",
        '''export fn is_pangram(source) {
    let src = str(source).lower()
    var seen = {}
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "a" and ch <= "z" { seen.set(ch, true) }
        i = i + 1
    }
    return len(seen) == 26
}

export fn missing(source) {
    let src = str(source).lower()
    var out = ""
    var i = 0
    while i < 26 {
        let ch = chr(ord("a") + i)
        if not src.contains(ch) { out = out + ch }
        i = i + 1
    }
    return out
}
''', [case("pangram accepts the classic sentence", eq('m.is_pangram("The quick brown fox jumps over the lazy dog")', "true")),
      case("pangram rejects a short sentence", eq('m.is_pangram("hello")', "false")),
      case("pangram names the missing letters", eq('m.missing("abc")', '"defghijklmnopqrstuvwxyz"'))])

    yield mod("leet", "the 1337 substitution",
        "A small table of look-alikes, applied in both directions. It is a toy, not a security measure, and the module says so.",
        '''let TABLE = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7", "b": "8", "g": "9"}

export fn encode(source) {
    let src = str(source).lower()
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if TABLE.has(ch) { out = out + TABLE.get(ch) } else { out = out + ch }
        i = i + 1
    }
    return out
}

export fn decode(source) {
    let src = str(source)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        var found = false
        for key in TABLE {
            if TABLE.get(key) == ch { out = out + key; found = true }
        }
        if not found { out = out + ch }
        i = i + 1
    }
    return out
}
''', [case("leet encodes a word", eq('m.encode("elite")', '"3l173"')),
      case("leet decodes a word", eq('m.decode("3l173")', '"elite"')),
      case("leet leaves other letters", eq('m.encode("xyz")', '"xyz"'))])

    yield mod("ngrams", "overlapping runs of characters or words",
        "`chars` slides a window of n over the text, `words` does the same over the words, and `shingles` is the word form under its other name.",
        '''import "pano:kit/text/words" as w

export fn chars(source, size) {
    let src = str(source)
    var out = []
    if size < 1 { return out }
    var i = 0
    while i + size <= len(src) {
        out.push(src.slice(i, i + size))
        i = i + 1
    }
    return out
}

export fn words(source, size) {
    let parts = w.words(source)
    var out = []
    if size < 1 { return out }
    var i = 0
    while i + size <= len(parts) {
        out.push(join(parts.slice(i, i + size), " "))
        i = i + 1
    }
    return out
}

export fn shingles(source, size) {
    return words(source, size)
}
''', [case("ngrams takes character runs", eq('m.chars("abcd", 2)', "[\"ab\", \"bc\", \"cd\"]")),
      case("ngrams takes word runs", eq('m.words("one two three", 2)', "[\"one two\", \"two three\"]")),
      case("ngrams of the wrong size is empty", eq('m.chars("a", 2)', "[]"))], imports=G + W)

    yield mod("word_freq", "how often each word appears",
        "Words are lower-cased and counted; `top` sorts by count and then by the word, so the order is stable.",
        '''import "pano:kit/text/words" as w

export fn counts(source) {
    let parts = w.lower_words(source)
    var out = {}
    var i = 0
    while i < len(parts) {
        let word = parts[i]
        if out.has(word) { out.set(word, out.get(word) + 1) } else { out.set(word, 1) }
        i = i + 1
    }
    return out
}

export fn top(source, limit) {
    let table = counts(source)
    var pairs = []
    for word in table { pairs.push([word, table.get(word)]) }
    pairs.sort_by(fn(pair) { return 0 - pair[1] })
    if limit < len(pairs) { return pairs.slice(0, limit) }
    return pairs
}
''', [case("word_freq counts repeats", eq('m.counts("a b a")["a"]', "2")),
      case("word_freq ignores case", eq('m.counts("A a")["a"]', "2")),
      case("word_freq ranks the top", eq('m.top("b a a", 1)', "[[\"a\", 2]]"))], imports=G + W)

    yield mod("reading_time", "minutes to read a text",
        "Two hundred words a minute is the usual planning number; the answer is rounded up, because a partial minute is still a minute.",
        '''import "pano:kit/text/words" as w

export fn minutes(source) {
    let count = len(w.words(source))
    if count == 0 { return 0 }
    return int((count + 199) / 200)
}

export fn seconds(source, per_minute = 200) {
    let count = len(w.words(source))
    if per_minute < 1 { g.fail("reading_time", "the rate must be positive") }
    return int(count * 60 / per_minute)
}
''', [case("reading_time counts a short text", eq('m.minutes("one two three")', "1")),
      case("reading_time of nothing is zero", eq('m.minutes("")', "0")),
      case("reading_time in seconds", eq('m.seconds("one two three", 60)', "3"))], imports=G + W)

    yield mod("excerpt", "the opening of a text",
        "The first sentences up to a length, cut at a sentence end when one is near, otherwise at a word.",
        '''export fn of(source, width) {
    let src = str(source).trim()
    if len(src) <= width { return src }
    let cut = src.slice(0, width)
    var at = len(cut)
    while at > 0 {
        let ch = cut[at - 1]
        if ch == "." or ch == "!" or ch == "?" { return cut.slice(0, at) }
        at = at - 1
    }
    at = len(cut)
    while at > 0 and cut[at - 1] != " " { at = at - 1 }
    if at == 0 { return cut }
    return cut.slice(0, at - 1) + "..."
}
''', [case("excerpt cuts at a sentence", eq('m.of("One. Two. Three.", 8)', '"One."')),
      case("excerpt cuts at a word", eq('m.of("alpha beta gamma", 10)', '"alpha..."')),
      case("excerpt leaves short text alone", eq('m.of("abc", 10)', '"abc"'))])

    yield mod("highlight", "mark the occurrences of a needle",
        "Every non-overlapping occurrence is wrapped in the opening and closing markers; the scan does not re-examine what it wrote.",
        '''export fn text(source, needle, opening = "[", closing = "]") {
    let src = str(source)
    let part = str(needle)
    if len(part) == 0 { return src }
    var out = ""
    var i = 0
    while i < len(src) {
        if i + len(part) <= len(src) and src.slice(i, i + len(part)) == part {
            out = out + str(opening) + part + str(closing)
            i = i + len(part)
        } else {
            out = out + src[i]
            i = i + 1
        }
    }
    return out
}
''', [case("highlight marks a word", eq('m.text("a cat", "cat")', '"a [cat]"')),
      case("highlight marks every one", eq('m.text("a a", "a")', '"[a] [a]"')),
      case("highlight leaves a miss alone", eq('m.text("abc", "z")', '"abc"'))])

    yield mod("strip_ansi", "remove terminal colour codes",
        "An escape sequence starts with ESC and ends with a letter; `length` counts the visible characters, which is the width a column needs.",
        '''export fn text(source) {
    let src = str(source)
    var out = ""
    var i = 0
    while i < len(src) {
        if src[i] == "\\u001b" and i + 1 < len(src) and src[i + 1] == "[" {
            i = i + 2
            while i < len(src) {
                let ch = src[i]
                i = i + 1
                if ch >= "A" and ch <= "Z" { break }
                if ch >= "a" and ch <= "z" { break }
            }
        } else {
            out = out + src[i]
            i = i + 1
        }
    }
    return out
}

export fn length(source) {
    return len(text(source))
}
''', [case("strip_ansi removes colour", eq('m.text("\\u001b[31mred\\u001b[0m")', '"red"')),
      case("strip_ansi keeps plain text", eq('m.text("plain")', '"plain"')),
      case("strip_ansi counts visible characters", eq('m.length("\\u001b[1mA\\u001b[0m")', "1"))])

    yield mod("char_freq", "how often each character appears",
        "A dictionary from character to count, and `top` for the ones that dominate. Case is kept, because a letter and its capital are different bytes.",
        '''export fn counts(source) {
    let src = str(source)
    var out = {}
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if out.has(ch) { out.set(ch, out.get(ch) + 1) } else { out.set(ch, 1) }
        i = i + 1
    }
    return out
}

export fn top(source, limit) {
    let table = counts(source)
    var pairs = []
    for ch in table { pairs.push([ch, table.get(ch)]) }
    pairs.sort_by(fn(pair) { return 0 - pair[1] })
    if limit < len(pairs) { return pairs.slice(0, limit) }
    return pairs
}
''', [case("char_freq counts a letter", eq('m.counts("aab")["a"]', "2")),
      case("char_freq keeps case apart", eq('m.counts("aA")["a"]', "1")),
      case("char_freq ranks the top", eq('m.top("abb", 1)', "[[\"b\", 2]]"))])

    yield mod("vowels", "count and find the vowels",
        "The five Latin vowels, in either case; `count` is what a syllable estimate and a readability score both start from.",
        '''fn is_vowel(ch) {
    let lower = ch.lower()
    return lower == "a" or lower == "e" or lower == "i" or lower == "o" or lower == "u"
}

export fn count(source) {
    let src = str(source)
    var total = 0
    var i = 0
    while i < len(src) {
        if is_vowel(src[i]) { total = total + 1 }
        i = i + 1
    }
    return total
}

export fn consonants(source) {
    let src = str(source)
    var total = 0
    var i = 0
    while i < len(src) {
        let ch = src[i].lower()
        if ch >= "a" and ch <= "z" and not is_vowel(ch) { total = total + 1 }
        i = i + 1
    }
    return total
}
''', [case("vowels counts them", eq('m.count("hello")', "2")),
      case("vowels ignores case", eq('m.count("AEIOU")', "5")),
      case("vowels counts consonants", eq('m.consonants("hello")', "3"))])

    yield mod("syllables", "an estimate of the spoken syllables",
        "Count a run of vowels as one syllable, drop a silent final e, and make sure a word has at least one. An estimate, and it says so.",
        '''fn is_vowel(ch) {
    return ch == "a" or ch == "e" or ch == "i" or ch == "o" or ch == "u" or ch == "y"
}

export fn count(source) {
    let src = str(source).lower()
    var total = 0
    var in_run = false
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "a" and ch <= "z" {
            if is_vowel(ch) {
                if not in_run { total = total + 1 }
                in_run = true
            } else {
                in_run = false
            }
        } else {
            in_run = false
        }
        i = i + 1
    }
    if len(src) > 1 and src[len(src) - 1] == "e" and not src.ends_with("le") { total = total - 1 }
    if total < 1 { total = 1 }
    return total
}
''', [case("syllables counts a word", eq('m.count("hello")', "2")),
      case("syllables drops a silent e", eq('m.count("make")', "1")),
      case("syllables of a word with none is one", eq('m.count("rhythm")', "1"))])

    yield mod("readability", "the Flesch reading ease",
        "206.835 minus 1.015 words per sentence minus 84.6 syllables per word: a high score is easy, a low one is dense.",
        '''import "pano:kit/text/words" as w
import "pano:kit/text/syllables" as syl

export fn flesch(source) {
    let text = str(source)
    let words = len(w.words(text))
    if words == 0 { return 0.0 }
    var sentences = 0
    var i = 0
    while i < len(text) {
        let ch = text[i]
        if ch == "." or ch == "!" or ch == "?" { sentences = sentences + 1 }
        i = i + 1
    }
    if sentences == 0 { sentences = 1 }
    var syllables = 0
    let parts = w.words(text)
    i = 0
    while i < len(parts) { syllables = syllables + syl.count(parts[i]); i = i + 1 }
    return 206.835 - 1.015 * (float(words) / sentences) - 84.6 * (float(syllables) / words)
}

export fn level(source) {
    let score = flesch(source)
    if score >= 80.0 { return "easy" }
    if score >= 60.0 { return "plain" }
    if score >= 40.0 { return "difficult" }
    return "dense"
}
''', [case("readability scores plain text", check('m.flesch("The cat sat on the mat.") > 90.0')),
      case("readability grades it", eq('m.level("The cat sat on the mat.")', '"easy"')),
      case("readability of nothing is zero", eq('m.flesch("")', "0.0"))], imports=G + W)

    yield mod("pluralize", "one noun or many",
        "English rules in the order they apply: irregulars first, then the sibilant endings, then consonant plus y, then the default s. `singular` runs the other way.",
        '''let IRREGULAR = {"child": "children", "person": "people", "man": "men", "woman": "women", "tooth": "teeth", "foot": "feet", "mouse": "mice", "goose": "geese", "ox": "oxen", "sheep": "sheep", "fish": "fish", "deer": "deer"}
let BACK = {"children": "child", "people": "person", "men": "man", "women": "woman", "teeth": "tooth", "feet": "foot", "mice": "mouse", "geese": "goose", "oxen": "ox"}

export fn plural(word, count = 2) {
    let text = str(word)
    if count == 1 { return text }
    let lower = text.lower()
    if IRREGULAR.has(lower) {
        let out = IRREGULAR.get(lower)
        if text[0] != lower[0] { return out[0].upper() + out.slice(1, len(out)) }
        return out
    }
    if lower.ends_with("s") or lower.ends_with("x") or lower.ends_with("z") or lower.ends_with("ch") or lower.ends_with("sh") {
        return text + "es"
    }
    if len(lower) > 1 and lower.ends_with("y") {
        let before = lower[len(lower) - 2]
        if before != "a" and before != "e" and before != "i" and before != "o" and before != "u" {
            return text.slice(0, len(text) - 1) + "ies"
        }
    }
    return text + "s"
}

export fn singular(word) {
    let text = str(word)
    let lower = text.lower()
    if BACK.has(lower) { return BACK.get(lower) }
    if lower.ends_with("ies") { return text.slice(0, len(text) - 3) + "y" }
    if lower.ends_with("ses") or lower.ends_with("xes") or lower.ends_with("zes") or lower.ends_with("ches") or lower.ends_with("shes") {
        return text.slice(0, len(text) - 2)
    }
    if lower.ends_with("s") and not lower.ends_with("ss") { return text.slice(0, len(text) - 1) }
    return text
}
''', [case("pluralize adds an s", eq('m.plural("cat")', '"cats"')),
      case("pluralize adds es after a sibilant", eq('m.plural("box")', '"boxes"')),
      case("pluralize changes y to ies", eq('m.plural("city")', '"cities"')),
      case("pluralize knows an irregular", eq('m.plural("child")', '"children"')),
      case("pluralize keeps one", eq('m.plural("cat", 1)', '"cat"')),
      case("pluralize undoes ies", eq('m.singular("cities")', '"city"'))])

    yield mod("ordinal", "1st, 2nd, 3rd, 4th",
        "The teens are all th, and the last digit decides the rest. `word` gives the English name of the ordinal.",
        '''let WORDS = ["zeroth", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth"]

export fn suffix(value) {
    let n = value
    if n < 0 { n = 0 - n }
    let last_two = n % 100
    if last_two >= 11 and last_two <= 13 { return "th" }
    let last = n % 10
    if last == 1 { return "st" }
    if last == 2 { return "nd" }
    if last == 3 { return "rd" }
    return "th"
}

export fn text(value) {
    return str(value) + suffix(value)
}

export fn word(value) {
    if value >= 0 and value < len(WORDS) { return WORDS[value] }
    return text(value)
}
''', [case("ordinal marks first", eq('m.text(1)', '"1st"')),
      case("ordinal marks second", eq('m.text(2)', '"2nd"')),
      case("ordinal marks eleventh", eq('m.text(11)', '"11th"')),
      case("ordinal marks twenty first", eq('m.text(21)', '"21st"')),
      case("ordinal names a word", eq('m.word(3)', '"third"'))])

    yield mod("article", "a or an",
        "The choice is by sound, not spelling, so a small table of silent-h and vowel-letter exceptions sits in front of the vowel test.",
        '''let AN = ["hour", "honest", "heir", "honour", "honor", "umbrella"]
let A = ["university", "user", "european", "one", "once", "uniform", "union", "unique", "unit", "united", "universal", "useful", "usual", "utility", "ukulele"]

export fn of(word) {
    let text = str(word).lower()
    if len(text) == 0 { return "a" }
    let first = text[0]
    if AN.contains(text) { return "an" }
    if A.contains(text) { return "a" }
    if first == "a" or first == "e" or first == "i" or first == "o" or first == "u" { return "an" }
    return "a"
}

export fn with_word(word) {
    return of(word) + " " + str(word)
}
''', [case("article before a consonant", eq('m.of("cat")', '"a"')),
      case("article before a vowel", eq('m.of("apple")', '"an"')),
      case("article before a silent h", eq('m.of("hour")', '"an"')),
      case("article before a you sound", eq('m.of("university")', '"a"')),
      case("article joins the word", eq('m.with_word("egg")', '"an egg"'))])

    yield mod("numwords_en", "an integer in English words",
        "Scale words by thousands, then the three-digit groups under them; the teens are irregular and get their own table.",
        '''let ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
let TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
let SCALES = ["", "thousand", "million", "billion", "trillion"]

fn under_thousand(value) {
    var out = []
    var v = value
    if v >= 100 {
        out.push(ONES[int(v / 100)] + " hundred")
        v = v % 100
    }
    if v >= 20 {
        var part = TENS[int(v / 10)]
        if v % 10 != 0 { part = part + "-" + ONES[v % 10] }
        out.push(part)
    } else if v > 0 {
        out.push(ONES[v])
    }
    return join(out, " ")
}

export fn of(value) {
    g.need_int("numwords_en", "value", value)
    if value == 0 { return "zero" }
    var v = value
    var sign = ""
    if v < 0 { sign = "minus "; v = 0 - v }
    var groups = []
    while v > 0 {
        groups.push(v % 1000)
        v = int(v / 1000)
    }
    var out = []
    var i = len(groups) - 1
    while i >= 0 {
        if groups[i] != 0 {
            var part = under_thousand(groups[i])
            if len(SCALES[i]) > 0 { part = part + " " + SCALES[i] }
            out.push(part)
        }
        i = i - 1
    }
    return sign + join(out, " ")
}
''', [case("numwords_en writes zero", eq("m.of(0)", '"zero"')),
      case("numwords_en writes a teen", eq("m.of(13)", '"thirteen"')),
      case("numwords_en writes tens and ones", eq("m.of(42)", '"forty-two"')),
      case("numwords_en writes hundreds", eq("m.of(365)", '"three hundred sixty-five"')),
      case("numwords_en writes thousands", eq("m.of(1200)", '"one thousand two hundred"')),
      case("numwords_en writes a negative", eq("m.of(-5)", '"minus five"'))])

    yield mod("numwords_hi", "an integer in Hindi words",
        "Hindi does not compose its tens the way English does: 21 is इक्कीस, not twenty-one. The table holds the forms up to ninety-nine, and the scale words follow.",
        '''let ONES = ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस", "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस", "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस", "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास", "पचास", "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ", "साठ", "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर", "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी", "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी", "नब्बे", "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पंचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे"]
let SCALES = ["", "हज़ार", "लाख", "करोड़"]

fn under_hundred(value) {
    return ONES[value]
}

export fn of(value) {
    g.need_int("numwords_hi", "value", value)
    if value == 0 { return ONES[0] }
    var v = value
    var sign = ""
    if v < 0 { sign = "ऋण "; v = 0 - v }
    var groups = []
    groups.push(v % 1000)
    v = int(v / 1000)
    while v > 0 {
        groups.push(v % 100)
        v = int(v / 100)
    }
    var out = []
    var i = len(groups) - 1
    while i >= 0 {
        let group = groups[i]
        if group != 0 {
            var part = ""
            if group >= 100 {
                part = ONES[int(group / 100)] + " सौ"
                if group % 100 != 0 { part = part + " " + under_hundred(group % 100) }
            } else {
                part = under_hundred(group)
            }
            if len(SCALES[i]) > 0 { part = part + " " + SCALES[i] }
            out.push(part)
        }
        i = i - 1
    }
    return sign + join(out, " ")
}
''', [case("numwords_hi writes zero", eq("m.of(0)", '"शून्य"')),
      case("numwords_hi writes a teen", eq("m.of(21)", '"इक्कीस"')),
      case("numwords_hi writes hundreds", eq("m.of(250)", '"दो सौ पचास"')),
      case("numwords_hi writes thousands", eq("m.of(1200)", '"एक हज़ार दो सौ"'))])

    yield mod("roman", "Roman numerals",
        "Largest symbol first, with the subtractive pairs (IV, IX, XL, XC, CD, CM) checked before their parts. `from` reads them back and refuses a malformed numeral.",
        '''let PAIRS = [[1000, "M"], [900, "CM"], [500, "D"], [400, "CD"], [100, "C"], [90, "XC"], [50, "L"], [40, "XL"], [10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]]
let VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}

export fn to(value) {
    g.need_int("roman", "value", value)
    if value <= 0 or value >= 4000 { g.fail("roman", "value must be 1..3999") }
    var out = ""
    var v = value
    var i = 0
    while i < len(PAIRS) {
        while v >= PAIRS[i][0] {
            out = out + PAIRS[i][1]
            v = v - PAIRS[i][0]
        }
        i = i + 1
    }
    return out
}

export fn parse(text) {
    let src = str(text).upper()
    var total = 0
    var i = 0
    while i < len(src) {
        if not VALUES.has(src[i]) { g.fail("roman", "not a Roman digit: " + src[i]) }
        let value = VALUES.get(src[i])
        if i + 1 < len(src) and VALUES.has(src[i + 1]) and value < VALUES.get(src[i + 1]) {
            total = total - value
        } else {
            total = total + value
        }
        i = i + 1
    }
    return total
}

export fn is_valid(text) {
    try {
        let value = parse(text)
        return to(value) == str(text).upper()
    } catch e {
        return false
    }
}
''', [case("roman writes 1994", eq("m.to(1994)", '"MCMXCIV"')),
      case("roman writes 9", eq("m.to(9)", '"IX"')),
      case("roman reads 1994", eq("m.parse(\"MCMXCIV\")", "1994")),
      case("roman rejects a bad numeral", eq('m.is_valid("IIII")', "false")),
      case("roman refuses zero", raises("m.to(0)"))])

    yield mod("bytes", "a byte count a person can read",
        "Binary units (KiB, MiB) and decimal units (kB, MB) are both offered, because a disk vendor and an operating system disagree about the word.",
        '''export fn binary(count) {
    let units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]
    var value = float(count)
    var at = 0
    while value >= 1024.0 and at < len(units) - 1 {
        value = value / 1024.0
        at = at + 1
    }
    return fixed(value, 1) + " " + units[at]
}

export fn decimal(count) {
    let units = ["B", "kB", "MB", "GB", "TB", "PB"]
    var value = float(count)
    var at = 0
    while value >= 1000.0 and at < len(units) - 1 {
        value = value / 1000.0
        at = at + 1
    }
    return fixed(value, 1) + " " + units[at]
}

fn fixed(value, digits) {
    var scale = 1
    var i = 0
    while i < digits { scale = scale * 10; i = i + 1 }
    let units = int(value * scale + 0.5)
    let whole = int(units / scale)
    let part = units % scale
    var frac = str(part)
    while len(frac) < digits { frac = "0" + frac }
    return str(whole) + "." + frac
}
''', [case("bytes writes a kilobyte", eq("m.binary(1536)", '"1.5 KiB"')),
      case("bytes writes a decimal megabyte", eq("m.decimal(1500000)", '"1.5 MB"')),
      case("bytes writes a small count", eq("m.binary(512)", '"512.0 B"'))])

    yield mod("duration", "a number of seconds a person can read",
        "Days, hours, minutes and seconds, largest first, with the zero parts left out. `clock` writes the same value as hh:mm:ss.",
        '''export fn text(seconds) {
    g.need_number("duration", "seconds", seconds)
    var total = int(seconds)
    var sign = ""
    if total < 0 { sign = "-"; total = 0 - total }
    let days = int(total / 86400)
    total = total % 86400
    let hours = int(total / 3600)
    total = total % 3600
    let minutes = int(total / 60)
    let rest = total % 60
    var parts = []
    if days > 0 { parts.push(str(days) + "d") }
    if hours > 0 { parts.push(str(hours) + "h") }
    if minutes > 0 { parts.push(str(minutes) + "m") }
    if rest > 0 or len(parts) == 0 { parts.push(str(rest) + "s") }
    return sign + join(parts, " ")
}

export fn clock(seconds) {
    var total = int(seconds)
    var sign = ""
    if total < 0 { sign = "-"; total = 0 - total }
    let hours = int(total / 3600)
    let minutes = int((total % 3600) / 60)
    let rest = total % 60
    return sign + pad(hours) + ":" + pad(minutes) + ":" + pad(rest)
}

fn pad(value) {
    if value < 10 { return "0" + str(value) }
    return str(value)
}
''', [case("duration writes hours and minutes", eq("m.text(3725)", '"1h 2m 5s"')),
      case("duration writes seconds", eq("m.text(45)", '"45s"')),
      case("duration writes a clock", eq("m.clock(3725)", '"01:02:05"')),
      case("duration writes zero", eq("m.text(0)", '"0s"'))])

    yield mod("comma_format", "thousands separators",
        "Groups of three from the right, with an optional separator and an optional decimal part. The digits are grouped, never the sign.",
        '''export fn of(value, separator = ",") {
    let text = str(value)
    var sign = ""
    var body = text
    if len(body) > 0 and (body[0] == "-" or body[0] == "+") { sign = body[0]; body = body.slice(1, len(body)) }
    var whole = body
    var frac = ""
    let dot = body.index_of(".")
    if dot >= 0 {
        whole = body.slice(0, dot)
        frac = body.slice(dot, len(body))
    }
    var out = ""
    var count = 0
    var i = len(whole) - 1
    while i >= 0 {
        if count > 0 and count % 3 == 0 { out = str(separator) + out }
        out = whole[i] + out
        count = count + 1
        i = i - 1
    }
    return sign + out + frac
}
''', [case("comma_format groups thousands", eq("m.of(1234567)", '"1,234,567"')),
      case("comma_format keeps a decimal", eq("m.of(1234.5)", '"1,234.5"')),
      case("comma_format keeps a sign", eq("m.of(-1234)", '"-1,234"')),
      case("comma_format takes a separator", eq('m.of(1234, " ")', '"1 234"'))])

    yield mod("similarity", "how alike two strings are, three ways",
        "Dice and Jaccard compare character bigrams as sets; cosine compares the same counts as vectors. Each answers a slightly different question.",
        '''fn bigrams(source) {
    let src = str(source).lower()
    var out = []
    var i = 0
    while i + 2 <= len(src) {
        out.push(src.slice(i, i + 2))
        i = i + 1
    }
    return out
}

export fn dice(left, right) {
    let a = bigrams(left)
    let b = bigrams(right)
    if len(a) == 0 and len(b) == 0 { return 1.0 }
    var hits = 0
    var used = []
    var i = 0
    while i < len(b) { used.push(false); i = i + 1 }
    i = 0
    while i < len(a) {
        var j = 0
        while j < len(b) {
            if not used[j] and a[i] == b[j] {
                used[j] = true
                hits = hits + 1
                j = len(b)
            } else {
                j = j + 1
            }
        }
        i = i + 1
    }
    return 2.0 * hits / (len(a) + len(b))
}

export fn jaccard(left, right) {
    let a = bigrams(left)
    let b = bigrams(right)
    var union = []
    var i = 0
    while i < len(a) { if not union.contains(a[i]) { union.push(a[i]) }; i = i + 1 }
    i = 0
    while i < len(b) { if not union.contains(b[i]) { union.push(b[i]) }; i = i + 1 }
    if len(union) == 0 { return 1.0 }
    var both = 0
    i = 0
    while i < len(union) {
        if a.contains(union[i]) and b.contains(union[i]) { both = both + 1 }
        i = i + 1
    }
    return float(both) / len(union)
}

export fn cosine(left, right) {
    let a = bigrams(left)
    let b = bigrams(right)
    var words = []
    var i = 0
    while i < len(a) { if not words.contains(a[i]) { words.push(a[i]) }; i = i + 1 }
    i = 0
    while i < len(b) { if not words.contains(b[i]) { words.push(b[i]) }; i = i + 1 }
    var dot = 0.0
    var na = 0.0
    var nb = 0.0
    i = 0
    while i < len(words) {
        let word = words[i]
        var ca = 0
        var cb = 0
        var k = 0
        while k < len(a) { if a[k] == word { ca = ca + 1 }; k = k + 1 }
        k = 0
        while k < len(b) { if b[k] == word { cb = cb + 1 }; k = k + 1 }
        dot = dot + ca * cb
        na = na + ca * ca
        nb = nb + cb * cb
        i = i + 1
    }
    if na == 0.0 or nb == 0.0 { return 0.0 }
    return dot / (sqrt(na) * sqrt(nb))
}

fn sqrt(value) {
    if value <= 0.0 { return 0.0 }
    var guess = value
    var i = 0
    while i < 40 {
        guess = (guess + value / guess) / 2.0
        i = i + 1
    }
    return guess
}
''', [case("similarity of equal strings is one", "t.near(m.dice(\"abc\", \"abc\"), 1.0, 1e-9)"),
      case("similarity of strangers is low", check('m.dice("abc", "xyz") < 0.2')),
      case("similarity jaccard", "t.near(m.jaccard(\"abc\", \"abc\"), 1.0, 1e-9)"),
      case("similarity cosine", "t.near(m.cosine(\"abc\", \"abc\"), 1.0, 1e-9)")])

    yield mod("strip_html", "remove tags and decode the five entities",
        "A tag runs from `<` to `>`; everything else is text. The entities are decoded after the tags are gone, so `&lt;` stays a character.",
        '''import "pano:kit/codec/html_entities" as html

export fn text(source) {
    let src = str(source)
    var out = ""
    var i = 0
    while i < len(src) {
        if src[i] == "<" {
            while i < len(src) and src[i] != ">" { i = i + 1 }
            i = i + 1
        } else {
            out = out + src[i]
            i = i + 1
        }
    }
    return html.decode(out)
}
''', [case("strip_html removes a tag", eq('m.text("<b>hi</b>")', '"hi"')),
      case("strip_html decodes an entity", eq('m.text("a &amp; b")', '"a & b"')),
      case("strip_html keeps plain text", eq('m.text("plain")', '"plain"'))])

    yield mod("table", "align rows into columns",
        "Every column is as wide as its widest cell, and each cell is padded to that width. `render` joins the rows with a newline and a separator.",
        '''import "pano:kit/text/pad" as pad

export fn widths(rows) {
    var out = []
    var i = 0
    while i < len(rows) {
        var j = 0
        while j < len(rows[i]) {
            if j >= len(out) { out.push(0) }
            if out[j] < len(str(rows[i][j])) { out[j] = len(str(rows[i][j])) }
            j = j + 1
        }
        i = i + 1
    }
    return out
}

export fn render(rows, separator = "  ") {
    let sizes = widths(rows)
    var out = []
    var i = 0
    while i < len(rows) {
        var cells = []
        var j = 0
        while j < len(rows[i]) {
            cells.push(pad.pad_right(str(rows[i][j]), sizes[j]))
            j = j + 1
        }
        out.push(join(cells, str(separator)))
        i = i + 1
    }
    return join(out, "\\n")
}
''', [case("table measures a column", eq("m.widths([[\"a\", \"bbb\"], [\"cc\", \"d\"]])", "[2, 3]")),
      case("table renders a row", eq('m.render([["a", "b"]])', '"a  b"')),
      case("table pads a short cell", eq('m.render([["a"], ["bbb"]])', '"a  \\nbbb"'))])

    yield mod("shell_quote", "one argument, safe to paste into a shell",
        "Single quotes around the whole value, with an embedded single quote closed, escaped and reopened: the POSIX-safe form.",
        '''export fn quote(value) {
    let text = str(value)
    if len(text) == 0 { return "''" }
    var safe = true
    var i = 0
    while i < len(text) {
        let ch = text[i]
        let ok = (ch >= "a" and ch <= "z") or (ch >= "A" and ch <= "Z") or (ch >= "0" and ch <= "9") or ch == "_" or ch == "-" or ch == "." or ch == "/" or ch == ":" or ch == "@" or ch == "%" or ch == "+" or ch == "="
        if not ok { safe = false }
        i = i + 1
    }
    if safe { return text }
    var out = "'"
    i = 0
    while i < len(text) {
        if text[i] == "'" { out = out + "'\\\\''" } else { out = out + text[i] }
        i = i + 1
    }
    return out + "'"
}

export fn join_all(values) {
    var out = []
    var i = 0
    while i < len(values) { out.push(quote(values[i])); i = i + 1 }
    return join(out, " ")
}
''', [case("shell_quote leaves a simple word", eq('m.quote("abc")', '"abc"')),
      case("shell_quote wraps a space", eq('m.quote("a b")', '"\'a b\'"')),
      case("shell_quote escapes a quote", eq('m.quote("a\'b")', '"\'a\'\\\\\'\'b\'"')),
      case("shell_quote joins arguments", eq('m.join_all(["a", "b c"])', '"a \'b c\'"'))])

    yield mod("parse_bool", "read a yes or a no",
        "The words a configuration file uses, in either case: yes, true, on, one and their negatives. Anything else is refused, not guessed.",
        '''let TRUE = ["1", "true", "yes", "y", "on", "t"]
let FALSE = ["0", "false", "no", "n", "off", "f"]

export fn parse(value) {
    let text = str(value).trim().lower()
    if TRUE.contains(text) { return true }
    if FALSE.contains(text) { return false }
    g.fail("parse_bool", "not a boolean: " + str(value))
}

export fn try_parse(value, fallback) {
    try {
        return parse(value)
    } catch e {
        return fallback
    }
}

export fn text(value) {
    if value { return "true" }
    return "false"
}
''', [case("parse_bool reads yes", eq('m.parse("yes")', "true")),
      case("parse_bool reads off", eq('m.parse("OFF")', "false")),
      case("parse_bool refuses a word", raises('m.parse("maybe")')),
      case("parse_bool falls back", eq('m.try_parse("maybe", true)', "true"))])

    yield mod("mask", "hide the middle of a secret",
        "The first and last `keep` characters stay, the rest becomes the mask character. A value shorter than twice the keep is masked whole.",
        '''export fn text(value, keep = 4, mask = "*") {
    let src = str(value)
    let ch = str(mask)
    if len(src) <= keep * 2 {
        var out = ""
        var i = 0
        while i < len(src) { out = out + ch; i = i + 1 }
        return out
    }
    var hidden = ""
    var i = 0
    while i < len(src) - keep * 2 { hidden = hidden + ch; i = i + 1 }
    return src.slice(0, keep) + hidden + src.slice(len(src) - keep, len(src))
}

export fn email(value) {
    let src = str(value)
    let at = src.index_of("@")
    if at <= 0 { return text(src) }
    var hidden = ""
    var i = 1
    while i < at { hidden = hidden + "*"; i = i + 1 }
    return src[0] + hidden + src.slice(at, len(src))
}
''', [case("mask hides the middle", eq('m.text("1234567890", 2)', '"12******90"')),
      case("mask hides a short value", eq('m.text("abc", 2)', '"***"')),
      case("mask keeps an email domain", eq('m.email("alice@example.com")', '"a****@example.com"'))])

    yield mod("reverse_words", "the words in the other order",
        "The separators are normalised to single spaces; `lines` reverses the order of lines instead.",
        '''import "pano:kit/text/words" as w

export fn of(source) {
    let parts = w.words(source)
    var out = []
    var i = len(parts) - 1
    while i >= 0 {
        out.push(parts[i])
        i = i - 1
    }
    return join(out, " ")
}

export fn lines(source) {
    let parts = str(source).split("\\n")
    var out = []
    var i = len(parts) - 1
    while i >= 0 {
        out.push(parts[i])
        i = i - 1
    }
    return join(out, "\\n")
}
''', [case("reverse_words flips the order", eq('m.of("one two three")', '"three two one"')),
      case("reverse_words normalises space", eq('m.of("  a   b ")', '"b a"')),
      case("reverse_words flips lines", eq('m.lines("a\\nb")', '"b\\na"'))], imports=G + W)

    yield mod("sort_words", "the words in order",
        "`sorted` is case-insensitive and stable; `unique` removes duplicates after sorting, which is the shape a tag list wants.",
        '''import "pano:kit/text/words" as w

export fn sorted(source) {
    let parts = w.words(source)
    parts.sort_by(fn(word) { return word.lower() })
    return join(parts, " ")
}

export fn unique(source) {
    let parts = w.words(source)
    parts.sort_by(fn(word) { return word.lower() })
    var out = []
    var i = 0
    while i < len(parts) {
        if i == 0 or parts[i].lower() != parts[i - 1].lower() { out.push(parts[i]) }
        i = i + 1
    }
    return join(out, " ")
}
''', [case("sort_words orders them", eq('m.sorted("b a c")', '"a b c"')),
      case("sort_words ignores case", eq('m.sorted("B a")', '"a B"')),
      case("sort_words removes repeats", eq('m.unique("b a b")', '"a b"'))], imports=G + W)

    yield mod("longest_word", "the longest and shortest word",
        "Ties go to the first word in reading order, so the answer is deterministic.",
        '''import "pano:kit/text/words" as w

export fn longest(source) {
    let parts = w.words(source)
    if len(parts) == 0 { return "" }
    var best = parts[0]
    var i = 1
    while i < len(parts) {
        if len(best) < len(parts[i]) { best = parts[i] }
        i = i + 1
    }
    return best
}

export fn shortest(source) {
    let parts = w.words(source)
    if len(parts) == 0 { return "" }
    var best = parts[0]
    var i = 1
    while i < len(parts) {
        if len(parts[i]) < len(best) { best = parts[i] }
        i = i + 1
    }
    return best
}

export fn lengths(source) {
    let parts = w.words(source)
    var out = []
    var i = 0
    while i < len(parts) { out.push(len(parts[i])); i = i + 1 }
    return out
}
''', [case("longest_word finds it", eq('m.longest("a abc ab")', '"abc"')),
      case("longest_word finds the shortest", eq('m.shortest("ab a abc")', '"a"')),
      case("longest_word lists lengths", eq('m.lengths("a bb")', "[1, 2]"))], imports=G + W)

    yield mod("strip_punctuation", "remove the marks between words",
        "A punctuation character is anything that is not a letter, a digit or whitespace; `keep_space` collapses the gaps it leaves.",
        '''export fn text(source) {
    let src = str(source)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        let keep = (ch >= "a" and ch <= "z") or (ch >= "A" and ch <= "Z") or (ch >= "0" and ch <= "9") or ch == " " or ch == "\\t" or ch == "\\n"
        if keep { out = out + ch }
        i = i + 1
    }
    return out
}

export fn keep_space(source) {
    let raw = text(source)
    var out = ""
    var pending = false
    var i = 0
    while i < len(raw) {
        if raw[i] == " " or raw[i] == "\\t" or raw[i] == "\\n" {
            pending = true
        } else {
            if pending and len(out) > 0 { out = out + " " }
            out = out + raw[i]
            pending = false
        }
        i = i + 1
    }
    return out
}
''', [case("strip_punctuation removes a comma", eq('m.text("a,b")', '"ab"')),
      case("strip_punctuation keeps spaces", eq('m.text("a, b")', '"a b"')),
      case("strip_punctuation collapses gaps", eq('m.keep_space("a,  b")', '"a b"'))])

    yield mod("split_lines", "lines without the line ending",
        "A trailing newline does not produce an empty last line; `join` puts one back between lines, never after the last.",
        '''export fn of(source) {
    let src = str(source)
    if len(src) == 0 { return [] }
    var parts = src.split("\\n")
    if len(parts) > 0 and parts[len(parts) - 1] == "" { parts.pop() }
    var out = []
    var i = 0
    while i < len(parts) {
        var line = parts[i]
        if line.ends_with("\\r") { line = line.slice(0, len(line) - 1) }
        out.push(line)
        i = i + 1
    }
    return out
}

export fn join_lines(lines) {
    return join(lines, "\\n")
}

export fn count(source) {
    return len(of(source))
}
''', [case("split_lines splits", eq('m.of("a\\nb")', "[\"a\", \"b\"]")),
      case("split_lines drops a final newline", eq('m.of("a\\n")', "[\"a\"]")),
      case("split_lines joins", eq('m.join_lines(["a", "b"])', '"a\\nb"')),
      case("split_lines counts", eq('m.count("a\\nb")', "2"))])
