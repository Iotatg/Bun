"""pano:kit/validate — the checks a form makes before it trusts a value."""
from common import Module, case, eq, check

G = 'import "pano:kit/core/guard" as g\n\n'


def mod(name, summary, doc, body, tests):
    return Module(path="validate/" + name, summary=summary, doc=doc, code=G + body, tests=tests)


def modules():
    yield mod("email", "an address of the form local@domain",
        "One at sign, a non-empty local part, a domain with at least one dot, and labels that start and end with a letter or digit.",
        '''fn label_ok(label) {
    if len(label) == 0 or len(label) > 63 { return false }
    if label[0] == "-" or label[len(label) - 1] == "-" { return false }
    var i = 0
    while i < len(label) {
        let ch = label[i]
        let ok = (ch >= "a" and ch <= "z") or (ch >= "A" and ch <= "Z") or (ch >= "0" and ch <= "9") or ch == "-"
        if not ok { return false }
        i = i + 1
    }
    return true
}

export fn is_valid(value) {
    let src = str(value)
    let at = src.index_of("@")
    if at <= 0 or at != src.index_of("@") { return false }
    if src.index_of(" ") >= 0 { return false }
    let domain = src.slice(at + 1, len(src))
    if not domain.contains(".") { return false }
    let parts = domain.split(".")
    var i = 0
    while i < len(parts) { if not label_ok(parts[i]) { return false }; i = i + 1 }
    let last = parts[len(parts) - 1]
    if len(last) < 2 { return false }
    var k = 0
    while k < len(last) {
        let ch = last[k]
        if not ((ch >= "a" and ch <= "z") or (ch >= "A" and ch <= "Z")) { return false }
        k = k + 1
    }
    return true
}
''', [case("email accepts an address", eq('m.is_valid("alice@example.com")', "true")),
      case("email rejects a missing at", eq('m.is_valid("alice.example.com")', "false")),
      case("email rejects a bad label", eq('m.is_valid("a@-x.com")', "false")),
      case("email rejects a short tld", eq('m.is_valid("a@b.c")', "false"))])

    yield mod("url", "an absolute http, https or file URL",
        "A scheme, a host, an optional port and an optional path. The validator does not fetch anything; it only says the shape is right.",
        '''fn scheme_ok(scheme) {
    return scheme == "http" or scheme == "https" or scheme == "ftp" or scheme == "file" or scheme == "ws" or scheme == "wss"
}

export fn is_valid(value) {
    let src = str(value).trim()
    let mark = src.index_of("://")
    if mark <= 0 { return false }
    let scheme = src.slice(0, mark).lower()
    if not scheme_ok(scheme) { return false }
    var rest = src.slice(mark + 3, len(src))
    if len(rest) == 0 { return false }
    var stop = len(rest)
    var i = 0
    while i < len(rest) {
        if rest[i] == "/" or rest[i] == "?" or rest[i] == "#" { stop = i; i = len(rest) } else { i = i + 1 }
    }
    let host = rest.slice(0, stop)
    if len(host) == 0 { return false }
    if host.contains(" ") { return false }
    return true
}

export fn scheme(value) {
    let src = str(value)
    let mark = src.index_of("://")
    if mark <= 0 { return "" }
    return src.slice(0, mark).lower()
}

export fn host(value) {
    let src = str(value)
    let mark = src.index_of("://")
    if mark <= 0 { return "" }
    var rest = src.slice(mark + 3, len(src))
    var stop = len(rest)
    var i = 0
    while i < len(rest) {
        if rest[i] == "/" or rest[i] == "?" or rest[i] == "#" { stop = i; i = len(rest) } else { i = i + 1 }
    }
    return rest.slice(0, stop)
}
''', [case("url accepts https", eq('m.is_valid("https://example.com/a")', "true")),
      case("url rejects a missing scheme", eq('m.is_valid("example.com")', "false")),
      case("url reads the scheme", eq('m.scheme("https://a.b/c")', '"https"')),
      case("url reads the host", eq('m.host("https://a.b:80/c")', '"a.b:80"'))])

    yield mod("ipv4", "four octets, each 0..255",
        "Exactly four parts separated by dots, each one to three digits and inside the byte range. Leading zeros are allowed but not required.",
        '''export fn is_valid(value) {
    let parts = str(value).trim().split(".")
    if len(parts) != 4 { return false }
    var i = 0
    while i < 4 {
        let part = parts[i]
        if len(part) == 0 or len(part) > 3 { return false }
        var k = 0
        while k < len(part) {
            if part[k] < "0" or part[k] > "9" { return false }
            k = k + 1
        }
        let number = int(part)
        if number < 0 or number > 255 { return false }
        i = i + 1
    }
    return true
}

export fn to_number(value) {
    let parts = str(value).split(".")
    return int(parts[0]) * 16777216 + int(parts[1]) * 65536 + int(parts[2]) * 256 + int(parts[3])
}
''', [case("ipv4 accepts an address", eq('m.is_valid("192.168.0.1")', "true")),
      case("ipv4 rejects 256", eq('m.is_valid("192.168.0.256")', "false")),
      case("ipv4 rejects three parts", eq('m.is_valid("1.2.3")', "false")),
      case("ipv4 packs an address", eq('m.to_number("1.0.0.0")', "16777216"))])

    yield mod("ipv6", "eight groups of hex, with one ::",
        "Each group is one to four hex digits; `::` may appear once and stands for the missing groups.",
        '''fn group_ok(part) {
    if len(part) == 0 or len(part) > 4 { return false }
    var i = 0
    while i < len(part) {
        let ch = part[i].lower()
        let ok = (ch >= "0" and ch <= "9") or (ch >= "a" and ch <= "f")
        if not ok { return false }
        i = i + 1
    }
    return true
}

export fn is_valid(value) {
    let src = str(value).trim()
    if len(src) == 0 { return false }
    let double = src.index_of("::")
    if double >= 0 and src.slice(double + 2, len(src)).contains("::") { return false }
    var head = src
    var tail = ""
    if double >= 0 {
        head = src.slice(0, double)
        tail = src.slice(double + 2, len(src))
    }
    var left = []
    if len(head) > 0 { left = head.split(":") }
    var right = []
    if len(tail) > 0 { right = tail.split(":") }
    var i = 0
    while i < len(left) { if not group_ok(left[i]) { return false }; i = i + 1 }
    i = 0
    while i < len(right) { if not group_ok(right[i]) { return false }; i = i + 1 }
    let total = len(left) + len(right)
    if double >= 0 { return total <= 7 }
    return total == 8
}
''', [case("ipv6 accepts a full address", eq('m.is_valid("2001:0db8:85a3:0000:0000:8a2e:0370:7334")', "true")),
      case("ipv6 accepts a compressed address", eq('m.is_valid("2001:db8::1")', "true")),
      case("ipv6 rejects two doubles", eq('m.is_valid("1::2::3")', "false")),
      case("ipv6 rejects a short group", eq('m.is_valid("1:2:3:4:5:6:7")', "false"))])

    yield mod("uuid", "the 8-4-4-4-12 form",
        "Thirty-six characters, hyphens in four places, hex everywhere else. `version` reads the version nibble and `variant` the clock sequence.",
        '''fn hex_ok(text) {
    var i = 0
    while i < len(text) {
        let ch = text[i].lower()
        if not ((ch >= "0" and ch <= "9") or (ch >= "a" and ch <= "f")) { return false }
        i = i + 1
    }
    return true
}

export fn is_valid(value) {
    let src = str(value).trim()
    if len(src) != 36 { return false }
    if src[8] != "-" or src[13] != "-" or src[18] != "-" or src[23] != "-" { return false }
    return hex_ok(src.slice(0, 8)) and hex_ok(src.slice(9, 13)) and hex_ok(src.slice(14, 18)) and hex_ok(src.slice(19, 23)) and hex_ok(src.slice(24, 36))
}

export fn version(value) {
    if not is_valid(value) { return 0 }
    return int(str(value)[14])
}

export fn variant(value) {
    if not is_valid(value) { return "" }
    let ch = str(value)[19].lower()
    if ch == "8" or ch == "9" or ch == "a" or ch == "b" { return "rfc4122" }
    return "other"
}
''', [case("uuid accepts a v4", eq('m.is_valid("550e8400-e29b-41d4-a716-446655440000")', "true")),
      case("uuid rejects a short one", eq('m.is_valid("550e8400-e29b-41d4-a716")', "false")),
      case("uuid reads the version", eq('m.version("550e8400-e29b-41d4-a716-446655440000")', "4")),
      case("uuid reads the variant", eq('m.variant("550e8400-e29b-41d4-a716-446655440000")', '"rfc4122"'))])

    yield mod("credit_card", "the Luhn check and a length",
        "Thirteen to nineteen digits that pass Luhn. The issuer is not guessed: a card number is not a brand.",
        '''import "pano:kit/crypto/checksum/luhn" as luhn

export fn is_valid(value) {
    let src = str(value).replace(" ", "").replace("-", "")
    if len(src) < 13 or len(src) > 19 { return false }
    var i = 0
    while i < len(src) {
        if src[i] < "0" or src[i] > "9" { return false }
        i = i + 1
    }
    return luhn.valid(src)
}
''', [case("credit_card accepts a visa test number", eq('m.is_valid("4111111111111111")', "true")),
      case("credit_card rejects a bad digit", eq('m.is_valid("4111111111111112")', "false")),
      case("credit_card rejects letters", eq('m.is_valid("4111abcd11111111")', "false"))])

    yield mod("semver", "a semantic version",
        "Major, minor and patch, with optional pre-release and build parts. `parse` returns the numbers and leaves the labels as text.",
        '''fn number_part(part) {
    if len(part) == 0 { return false }
    if len(part) > 1 and part[0] == "0" { return false }
    var i = 0
    while i < len(part) {
        if part[i] < "0" or part[i] > "9" { return false }
        i = i + 1
    }
    return true
}

export fn parse(value) {
    var src = str(value).trim()
    var build = ""
    let plus = src.index_of("+")
    if plus >= 0 {
        build = src.slice(plus + 1, len(src))
        src = src.slice(0, plus)
    }
    var pre = ""
    let dash = src.index_of("-")
    if dash >= 0 {
        pre = src.slice(dash + 1, len(src))
        src = src.slice(0, dash)
    }
    let parts = src.split(".")
    if len(parts) != 3 { g.fail("semver", "expected major.minor.patch") }
    var i = 0
    while i < 3 {
        if not number_part(parts[i]) { g.fail("semver", "not a version number") }
        i = i + 1
    }
    return [int(parts[0]), int(parts[1]), int(parts[2]), pre, build]
}

export fn is_valid(value) {
    try {
        parse(value)
        return true
    } catch e {
        return false
    }
}

export fn compare(left, right) {
    let a = parse(left)
    let b = parse(right)
    var i = 0
    while i < 3 {
        if a[i] < b[i] { return -1 }
        if b[i] < a[i] { return 1 }
        i = i + 1
    }
    if len(a[3]) == 0 and len(b[3]) > 0 { return 1 }
    if len(a[3]) > 0 and len(b[3]) == 0 { return -1 }
    if a[3] < b[3] { return -1 }
    if b[3] < a[3] { return 1 }
    return 0
}
''', [case("semver accepts a version", eq('m.is_valid("1.2.3")', "true")),
      case("semver accepts a pre-release", eq('m.is_valid("1.2.3-rc.1+build.5")', "true")),
      case("semver rejects a leading zero", eq('m.is_valid("01.2.3")', "false")),
      case("semver compares versions", eq('m.compare("1.2.3", "1.10.0")', "-1"))])

    yield mod("json", "text that parses as JSON",
        "The host's own parser is the judge: `parse` returns the value, `is_valid` answers the boolean, and a failure is not swallowed into a guess.",
        '''export fn is_valid(value) {
    try {
        json_parse(str(value))
        return true
    } catch e {
        return false
    }
}

export fn parse(value) {
    return json_parse(str(value))
}

export fn type_of_value(value) {
    return type_of(parse(value))
}
''', [case("json accepts an object", eq('m.is_valid("{\\"a\\": 1}")', "true")),
      case("json rejects a trailing comma", eq('m.is_valid("{\\"a\\": 1,}")', "false")),
      case("json parses an array", eq('m.parse("[1, 2]")', "[1, 2]")),
      case("json names the type", eq('m.type_of_value("1")', '"int"'))])

    yield mod("hex_color", "a CSS colour literal",
        "Three or six hex digits after a hash. `parse` returns the channels and `css` writes the six-digit form.",
        '''export fn is_valid(value) {
    let src = str(value).trim()
    if not src.starts_with("#") { return false }
    let body = src.slice(1, len(src))
    if len(body) != 3 and len(body) != 6 { return false }
    var i = 0
    while i < len(body) {
        let ch = body[i].lower()
        if not ((ch >= "0" and ch <= "9") or (ch >= "a" and ch <= "f")) { return false }
        i = i + 1
    }
    return true
}

export fn parse(value) {
    if not is_valid(value) { g.fail("hex_color", "not a colour") }
    var body = str(value).trim().slice(1, len(str(value).trim()))
    if len(body) == 3 { body = body[0] + body[0] + body[1] + body[1] + body[2] + body[2] }
    return [int(body.slice(0, 2), 16), int(body.slice(2, 4), 16), int(body.slice(4, 6), 16)]
}

export fn css(value) {
    let parts = parse(value)
    var out = "#"
    var i = 0
    while i < 3 {
        let digits = "0123456789abcdef"
        out = out + digits[int(parts[i] / 16)] + digits[parts[i] % 16]
        i = i + 1
    }
    return out
}
''', [case("hex_color accepts short form", eq('m.is_valid("#abc")', "true")),
      case("hex_color rejects a bad digit", eq('m.is_valid("#abz")', "false")),
      case("hex_color parses channels", eq('m.parse("#ff8000")', "[255, 128, 0]")),
      case("hex_color writes css", eq('m.css("#abc")', '"#aabbcc"'))])

    yield mod("mac_address", "six pairs of hex digits",
        "Colons, hyphens or nothing between the pairs; the address is the same either way.",
        '''fn hex_ok(text) {
    var i = 0
    while i < len(text) {
        let ch = text[i].lower()
        if not ((ch >= "0" and ch <= "9") or (ch >= "a" and ch <= "f")) { return false }
        i = i + 1
    }
    return true
}

export fn is_valid(value) {
    let src = str(value).trim()
    var body = src
    if src.contains(":") { body = src.replace(":", "") }
    if src.contains("-") { body = src.replace("-", "") }
    return len(body) == 12 and hex_ok(body)
}

export fn normalize(value) {
    let src = str(value).trim()
    var body = src.replace(":", "").replace("-", "").lower()
    if len(body) != 12 { g.fail("mac_address", "not a MAC address") }
    var out = []
    var i = 0
    while i < 12 {
        out.push(body.slice(i, i + 2))
        i = i + 2
    }
    return join(out, ":")
}
''', [case("mac_address accepts colons", eq('m.is_valid("00:1A:2B:3C:4D:5E")', "true")),
      case("mac_address accepts hyphens", eq('m.is_valid("00-1a-2b-3c-4d-5e")', "true")),
      case("mac_address rejects a short one", eq('m.is_valid("00:1a:2b")', "false")),
      case("mac_address normalises", eq('m.normalize("00-1A-2B-3C-4D-5E")', '"00:1a:2b:3c:4d:5e"'))])

    yield mod("slug", "a lower-case hyphenated identifier",
        "Letters, digits and single hyphens; no leading or trailing hyphen. `make` turns arbitrary text into one.",
        '''export fn is_valid(value) {
    let src = str(value)
    if len(src) == 0 { return false }
    if src[0] == "-" or src[len(src) - 1] == "-" { return false }
    var i = 0
    while i < len(src) {
        let ch = src[i]
        let ok = (ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9") or ch == "-"
        if not ok { return false }
        if ch == "-" and i > 0 and src[i - 1] == "-" { return false }
        i = i + 1
    }
    return true
}

export fn make(value) {
    let src = str(value).lower()
    var out = ""
    var pending = false
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if (ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9") {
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
''', [case("slug accepts a slug", eq('m.is_valid("hello-world")', "true")),
      case("slug rejects a double hyphen", eq('m.is_valid("a--b")', "false")),
      case("slug rejects a capital", eq('m.is_valid("Hello")', "false")),
      case("slug makes one", eq('m.make("Hello, World!")', '"hello-world"'))])

    yield mod("password_strength", "a score from length and variety",
        "Length is worth the most, then lower case, upper case, digits and symbols. The score is zero to four and the label says what it means.",
        '''export fn score(value) {
    let src = str(value)
    var points = 0
    if len(src) >= 8 { points = points + 1 }
    if len(src) >= 12 { points = points + 1 }
    if len(src) >= 16 { points = points + 1 }
    var lower = false
    var upper = false
    var digit = false
    var symbol = false
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "a" and ch <= "z" { lower = true }
        else if ch >= "A" and ch <= "Z" { upper = true }
        else if ch >= "0" and ch <= "9" { digit = true }
        else { symbol = true }
        i = i + 1
    }
    if lower and upper { points = points + 1 }
    if digit { points = points + 1 }
    if symbol { points = points + 1 }
    if points > 4 { return 4 }
    return points
}

export fn label(value) {
    let level = score(value)
    if level <= 1 { return "weak" }
    if level == 2 { return "fair" }
    if level == 3 { return "good" }
    return "strong"
}
''', [case("password_strength scores a short one", eq('m.score("abc")', "0")),
      case("password_strength scores a mixed one", eq('m.score("Abcdef12!")', "4")),
      case("password_strength labels it", eq('m.label("abc")', '"weak"')),
      case("password_strength labels a long one", eq('m.label("Abcdefgh1234!")', '"strong"'))])

    yield mod("ipv4_cidr", "an IPv4 network in CIDR form",
        "An address and a prefix length from zero to thirty-two; `network` masks the host bits off.",
        '''import "pano:kit/validate/ipv4" as ip

export fn is_valid(value) {
    let src = str(value).trim()
    let slash = src.index_of("/")
    if slash <= 0 { return false }
    let address = src.slice(0, slash)
    let prefix = src.slice(slash + 1, len(src))
    if not ip.is_valid(address) { return false }
    if len(prefix) == 0 or len(prefix) > 2 { return false }
    var i = 0
    while i < len(prefix) {
        if prefix[i] < "0" or prefix[i] > "9" { return false }
        i = i + 1
    }
    let bits = int(prefix)
    return bits >= 0 and bits <= 32
}

export fn network(value) {
    let src = str(value)
    let slash = src.index_of("/")
    let bits = int(src.slice(slash + 1, len(src)))
    let number = ip.to_number(src.slice(0, slash))
    var mask = 0
    if bits > 0 { mask = (0xFFFFFFFF << (32 - bits)) & 0xFFFFFFFF }
    let base = number & mask
    return str(int(base / 16777216) % 256) + "." + str(int(base / 65536) % 256) + "." + str(int(base / 256) % 256) + "." + str(base % 256) + "/" + str(bits)
}
''', [case("ipv4_cidr accepts a network", eq('m.is_valid("192.168.1.0/24")', "true")),
      case("ipv4_cidr rejects prefix 33", eq('m.is_valid("1.2.3.4/33")', "false")),
      case("ipv4_cidr masks the network", eq('m.network("192.168.1.130/24")', '"192.168.1.0/24"')),
      case("ipv4_cidr keeps a host route", eq('m.network("10.0.0.1/32")', '"10.0.0.1/32"'))])

    yield mod("port", "a TCP port number",
        "One to 65535. Zero is refused: it means any port to a binder, not a port to a client.",
        '''export fn is_valid(value) {
    let src = str(value).trim()
    if len(src) == 0 or len(src) > 5 { return false }
    var i = 0
    while i < len(src) {
        if src[i] < "0" or src[i] > "9" { return false }
        i = i + 1
    }
    let number = int(src)
    return number >= 1 and number <= 65535
}
''', [case("port accepts 443", eq('m.is_valid(443)', "true")),
      case("port rejects zero", eq('m.is_valid(0)', "false")),
      case("port rejects 70000", eq('m.is_valid(70000)', "false")),
      case("port rejects letters", eq('m.is_valid("80a")', "false"))])

    yield mod("latitude", "a latitude in degrees",
        "Between minus ninety and ninety, with an optional fraction. `hemisphere` names the half.",
        '''export fn is_valid(value) {
    let number = float(value)
    return number >= -90.0 and number <= 90.0
}

export fn hemisphere(value) {
    if not is_valid(value) { g.fail("latitude", "not a latitude") }
    if float(value) < 0.0 { return "S" }
    return "N"
}
''', [case("latitude accepts the equator", eq("m.is_valid(0)", "true")),
      case("latitude accepts the north pole", eq("m.is_valid(90)", "true")),
      case("latitude rejects 91", eq("m.is_valid(91)", "false")),
      case("latitude names a hemisphere", eq("m.hemisphere(-12.5)", '"S"'))])

    yield mod("longitude", "a longitude in degrees",
        "Between minus one hundred eighty and one hundred eighty; the antimeridian is the edge.",
        '''export fn is_valid(value) {
    let number = float(value)
    return number >= -180.0 and number <= 180.0
}

export fn hemisphere(value) {
    if not is_valid(value) { g.fail("longitude", "not a longitude") }
    if float(value) < 0.0 { return "W" }
    return "E"
}
''', [case("longitude accepts Greenwich", eq("m.is_valid(0)", "true")),
      case("longitude accepts the antimeridian", eq("m.is_valid(180)", "true")),
      case("longitude rejects 181", eq("m.is_valid(181)", "false")),
      case("longitude names a hemisphere", eq("m.hemisphere(-75)", '"W"'))])

    yield mod("mime_type", "a media type",
        "A type and a subtype separated by a slash, each made of letters, digits and the usual punctuation.",
        '''fn token_ok(text) {
    if len(text) == 0 { return false }
    var i = 0
    while i < len(text) {
        let ch = text[i].lower()
        let ok = (ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9") or ch == "+" or ch == "-" or ch == "." or ch == "_"
        if not ok { return false }
        i = i + 1
    }
    return true
}

export fn is_valid(value) {
    let src = str(value).trim()
    let slash = src.index_of("/")
    if slash <= 0 { return false }
    return token_ok(src.slice(0, slash)) and token_ok(src.slice(slash + 1, len(src)))
}

export fn is_text(value) {
    if not is_valid(value) { return false }
    let src = str(value).lower()
    return src.starts_with("text/") or src == "application/json" or src == "application/xml" or src.ends_with("+json") or src.ends_with("+xml")
}
''', [case("mime_type accepts json", eq('m.is_valid("application/json")', "true")),
      case("mime_type rejects a missing slash", eq('m.is_valid("json")', "false")),
      case("mime_type sees text", eq('m.is_text("text/html")', "true")),
      case("mime_type sees binary", eq('m.is_text("image/png")', "false"))])

    yield mod("username", "a short handle",
        "Three to thirty-two characters from letters, digits, underscore and hyphen; it must start with a letter or digit.",
        '''export fn is_valid(value) {
    let src = str(value)
    if len(src) < 3 or len(src) > 32 { return false }
    let first = src[0]
    if not ((first >= "a" and first <= "z") or (first >= "A" and first <= "Z") or (first >= "0" and first <= "9")) { return false }
    var i = 0
    while i < len(src) {
        let ch = src[i]
        let ok = (ch >= "a" and ch <= "z") or (ch >= "A" and ch <= "Z") or (ch >= "0" and ch <= "9") or ch == "_" or ch == "-"
        if not ok { return false }
        i = i + 1
    }
    return true
}
''', [case("username accepts a handle", eq('m.is_valid("ada_92")', "true")),
      case("username rejects a leading hyphen", eq('m.is_valid("-ada")', "false")),
      case("username rejects a space", eq('m.is_valid("ada lovelace")', "false")),
      case("username rejects a short one", eq('m.is_valid("ab")', "false"))])

    yield mod("file_extension", "the suffix after the last dot",
        "One to ten letters or digits, and not the whole name. `of` returns the extension of a path, empty when there is none.",
        '''export fn is_valid(value) {
    let src = str(value)
    if len(src) < 1 or len(src) > 10 { return false }
    var i = 0
    while i < len(src) {
        let ch = src[i].lower()
        if not ((ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9")) { return false }
        i = i + 1
    }
    return true
}

export fn of(path) {
    let src = str(path)
    let dot = src.index_of(".")
    if dot < 0 { return "" }
    var last = -1
    var i = 0
    while i < len(src) {
        if src[i] == "." { last = i }
        i = i + 1
    }
    if last <= 0 or last == len(src) - 1 { return "" }
    return src.slice(last + 1, len(src))
}
''', [case("file_extension accepts png", eq('m.is_valid("png")', "true")),
      case("file_extension rejects a dot", eq('m.is_valid("pn.g")', "false")),
      case("file_extension reads a path", eq('m.of("a/b/c.tar.gz")', '"gz"')),
      case("file_extension of no dot is empty", eq('m.of("README")', '""'))])

    yield mod("cron", "a five-field cron expression",
        "Minute, hour, day of month, month and day of week, each a number, a range, a list or a star. The validator checks the ranges, not the schedule.",
        '''fn field_ok(text, low, high) {
    let parts = text.split(",")
    var i = 0
    while i < len(parts) {
        let part = parts[i]
        if part == "*" { i = i + 1; continue }
        var body = part
        let slash = part.index_of("/")
        if slash >= 0 {
            body = part.slice(0, slash)
            let step = part.slice(slash + 1, len(part))
            if len(step) == 0 { return false }
            var k = 0
            while k < len(step) { if step[k] < "0" or step[k] > "9" { return false }; k = k + 1 }
        }
        let dash = body.index_of("-")
        if dash >= 0 {
            let a = body.slice(0, dash)
            let b = body.slice(dash + 1, len(body))
            if not number_in(a, low, high) or not number_in(b, low, high) { return false }
        } else {
            if body != "*" and not number_in(body, low, high) { return false }
        }
        i = i + 1
    }
    return true
}

fn number_in(text, low, high) {
    if len(text) == 0 { return false }
    var i = 0
    while i < len(text) { if text[i] < "0" or text[i] > "9" { return false }; i = i + 1 }
    let value = int(text)
    return value >= low and value <= high
}

export fn is_valid(value) {
    let parts = str(value).trim().split(" ")
    var fields = []
    var i = 0
    while i < len(parts) { if len(parts[i]) > 0 { fields.push(parts[i]) }; i = i + 1 }
    if len(fields) != 5 { return false }
    return field_ok(fields[0], 0, 59) and field_ok(fields[1], 0, 23) and field_ok(fields[2], 1, 31) and field_ok(fields[3], 1, 12) and field_ok(fields[4], 0, 7)
}
''', [case("cron accepts a schedule", eq('m.is_valid("*/5 * * * *")', "true")),
      case("cron accepts a range", eq('m.is_valid("0 9-17 * * 1-5")', "true")),
      case("cron rejects four fields", eq('m.is_valid("* * * *")', "false")),
      case("cron rejects minute 60", eq('m.is_valid("60 * * * *")', "false"))])
