"""pano:kit/text/case — one idea per file: the shape of a word."""
from common import Module, case, eq

IMPORT = 'import "pano:kit/text/words" as w\n\n'

def cap_expr(var="part"):
    return '%s[0].upper() + %s.slice(1, len(%s))' % (var, var, var)

def simple(path, summary, doc, body, tests):
    return Module(path="text/case/" + path, summary=summary, doc=doc,
                  code=IMPORT + body, tests=tests)

def modules():
    yield simple("camel", "camelCase from any spelling",
        """The first word keeps its lower-case form, every later word starts
with a capital, and the separators disappear: `hello world`,
`HelloWorld` and `hello_world` all become `helloWorld`.""",
        '''export fn camel(text) {
    let parts = w.lower_words(text)
    if len(parts) == 0 { return "" }
    var out = parts[0]
    var i = 1
    while i < len(parts) {
        let part = parts[i]
        out = out + part[0].upper() + part.slice(1, len(part))
        i = i + 1
    }
    return out
}
''',
        [case("camel joins two words", eq('m.camel("hello world")', '"helloWorld"')),
         case("camel reads a snake name", eq('m.camel("hello_world")', '"helloWorld"')),
         case("camel keeps an acronym whole", eq('m.camel("HTTPServer")', '"httpServer"')),
         case("camel of empty text", eq('m.camel("")', '""'))])

    yield simple("pascal", "PascalCase from any spelling",
        """Every word starts with a capital, including the first, and the
separators disappear: `hello world` becomes `HelloWorld`. This is the
shape of a type name.""",
        '''export fn pascal(text) {
    let parts = w.lower_words(text)
    var out = ""
    var i = 0
    while i < len(parts) {
        let part = parts[i]
        out = out + part[0].upper() + part.slice(1, len(part))
        i = i + 1
    }
    return out
}
''',
        [case("pascal capitalizes the first word too", eq('m.pascal("hello world")', '"HelloWorld"')),
         case("pascal reads a kebab name", eq('m.pascal("hello-world")', '"HelloWorld"')),
         case("pascal of one word", eq('m.pascal("hello")', '"Hello"'))])

    yield simple("snake", "snake_case from any spelling",
        """Words in lower case, joined by one underscore. Digits stay with
the word they were written in.""",
        '''export fn snake(text) {
    return join(w.lower_words(text), "_")
}
''',
        [case("snake joins two words", eq('m.snake("hello world")', '"hello_world"')),
         case("snake splits camel", eq('m.snake("helloWorld")', '"hello_world"')),
         case("snake keeps digits", eq('m.snake("v2 beta")', '"v2_beta"')),
         case("snake of empty text", eq('m.snake("")', '""'))])

    yield simple("kebab", "kebab-case from any spelling",
        """Words in lower case, joined by one hyphen. The shape a URL slug
wants before it is escaped.""",
        '''export fn kebab(text) {
    return join(w.lower_words(text), "-")
}
''',
        [case("kebab joins two words", eq('m.kebab("hello world")', '"hello-world"')),
         case("kebab splits pascal", eq('m.kebab("HelloWorld")', '"hello-world"')),
         case("kebab of one word", eq('m.kebab("Hello")', '"hello"'))])

    yield simple("constant", "CONSTANT_CASE from any spelling",
        """Words in upper case, joined by one underscore: the shape of a
constant in most languages that have one.""",
        '''export fn constant(text) {
    return join(w.lower_words(text), "_").upper()
}
''',
        [case("constant upper-cases and joins", eq('m.constant("hello world")', '"HELLO_WORLD"')),
         case("constant of camel", eq('m.constant("maxRetries")', '"MAX_RETRIES"'))])

    yield simple("dot", "dot.case from any spelling",
        """Words in lower case, joined by a dot: the shape of a configuration
key or a package name.""",
        '''export fn dot(text) {
    return join(w.lower_words(text), ".")
}
''',
        [case("dot joins two words", eq('m.dot("hello world")', '"hello.world"')),
         case("dot of pascal", eq('m.dot("HelloWorld")', '"hello.world"'))])

    yield simple("path", "path/case from any spelling",
        """Words in lower case, joined by a slash: the shape of a route or a
directory below a root.""",
        '''export fn path(text) {
    return join(w.lower_words(text), "/")
}
''',
        [case("path joins two words", eq('m.path("hello world")', '"hello/world"')),
         case("path of kebab", eq('m.path("hello-world")', '"hello/world"'))])

    yield simple("title", "Title Case from any spelling",
        """Every word starts with a capital, the rest is lower case, and the
words are joined by one space. Small connector words are capitalized too:
this is a title, not a headline style guide.""",
        '''export fn title(text) {
    let parts = w.lower_words(text)
    var out = []
    var i = 0
    while i < len(parts) {
        let part = parts[i]
        out.push(part[0].upper() + part.slice(1, len(part)))
        i = i + 1
    }
    return join(out, " ")
}
''',
        [case("title capitalizes each word", eq('m.title("hello world")', '"Hello World"')),
         case("title lowers the rest", eq('m.title("HELLO WORLD")', '"Hello World"'))])

    yield simple("sentence", "Sentence case from any spelling",
        """The first word starts with a capital, every other word is lower
case, and the words are joined by one space.""",
        '''export fn sentence(text) {
    let parts = w.lower_words(text)
    if len(parts) == 0 { return "" }
    var out = parts[0]
    out = out[0].upper() + out.slice(1, len(out))
    var i = 1
    while i < len(parts) {
        out = out + " " + parts[i]
        i = i + 1
    }
    return out
}
''',
        [case("sentence capitalizes only the first word", eq('m.sentence("HELLO WORLD")', '"Hello world"')),
         case("sentence of empty text", eq('m.sentence("")', '""'))])

    yield simple("train", "Train-Case from any spelling",
        """Every word starts with a capital, joined by one hyphen: the shape
of an HTTP header name written the way people read it.""",
        '''export fn train(text) {
    let parts = w.lower_words(text)
    var out = []
    var i = 0
    while i < len(parts) {
        let part = parts[i]
        out.push(part[0].upper() + part.slice(1, len(part)))
        i = i + 1
    }
    return join(out, "-")
}
''',
        [case("train capitalizes and joins", eq('m.train("hello world")', '"Hello-World"')),
         case("train of snake", eq('m.train("hello_world")', '"Hello-World"'))])

    yield simple("alternating", "aLtErNaTiNg case",
        """Letters alternate between lower and upper case, starting lower.
Anything that is not a letter is copied and does not take a turn, so the
pattern survives punctuation and spaces.""",
        '''export fn alternating(text) {
    let src = str(text)
    var out = ""
    var upper = false
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if w.is_letter(ch) {
            if upper { out = out + ch.upper() } else { out = out + ch.lower() }
            upper = not upper
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}
''',
        [case("alternating starts lower", eq('m.alternating("hello")', '"hElLo"')),
         case("alternating skips punctuation", eq('m.alternating("ab cd")', '"aB cD"'))])

    yield simple("inverse", "the other case of every letter",
        """Every upper-case letter becomes lower case and every lower-case
letter becomes upper case; everything else is copied.""",
        '''export fn inverse(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if w.is_upper(ch) {
            out = out + ch.lower()
        } else if w.is_lower(ch) {
            out = out + ch.upper()
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}
''',
        [case("inverse swaps both cases", eq('m.inverse("Hello World")', '"hELLO wORLD"')),
         case("inverse leaves digits alone", eq('m.inverse("a1B2")', '"A1b2"'))])

    yield simple("capital", "the first letter, and only it",
        """The first character is upper-cased and the rest is left exactly as
it was. This is the operation a name wants, not the one a title wants.""",
        '''export fn capital(text) {
    let src = str(text)
    if len(src) == 0 { return "" }
    return src[0].upper() + src.slice(1, len(src))
}
''',
        [case("capital raises the first letter", eq('m.capital("hello world")', '"Hello world"')),
         case("capital keeps the rest", eq('m.capital("hELLO")', '"HELLO"')),
         case("capital of empty text", eq('m.capital("")', '""'))])

    yield simple("lower", "lower case without a locale",
        """A thin name for `lower`, kept so a converter chain reads the same
in every direction: lower, upper, capital, inverse.""",
        '''export fn lower(text) {
    return str(text).lower()
}
''',
        [case("lower lowers", eq('m.lower("HeLLo")', '"hello"'))])

    yield simple("upper", "upper case without a locale",
        """A thin name for `upper`, kept so a converter chain reads the same
in every direction.""",
        '''export fn upper(text) {
    return str(text).upper()
}
''',
        [case("upper raises", eq('m.upper("HeLLo")', '"HELLO"'))])

    yield simple("humanize", "a label a person can read",
        """The identifier is split into words, the first is capitalized, and
the rest are lower case and joined by spaces. `max_retries` becomes
`Max retries`, which is what a settings page shows.""",
        '''export fn humanize(text) {
    let parts = w.lower_words(text)
    if len(parts) == 0 { return "" }
    var out = parts[0]
    out = out[0].upper() + out.slice(1, len(out))
    var i = 1
    while i < len(parts) {
        out = out + " " + parts[i]
        i = i + 1
    }
    return out
}
''',
        [case("humanize reads a snake name", eq('m.humanize("max_retries")', '"Max retries"')),
         case("humanize reads a camel name", eq('m.humanize("maxRetries")', '"Max retries"'))])
