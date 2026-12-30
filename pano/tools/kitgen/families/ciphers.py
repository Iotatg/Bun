"""pano:kit/crypto/cipher and pano:kit/codec — classical ciphers and encodings."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'

CIPHERS = {
"caesar": ("the Caesar shift", "Every letter moves a fixed number of places through the alphabet, wrapping around; case is kept and everything else is copied.", '''
fn shift_of(ch, amount) {
    let lower = ch.lower()
    if lower < "a" or lower > "z" { return ch }
    let base = ord("a")
    let at = (ord(lower) - base + amount) % 26
    if at < 0 { at = at + 26 }
    let out = chr(base + at)
    if ch != lower { return out.upper() }
    return out
}

export fn encode(text, amount) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) { out = out + shift_of(src[i], amount); i = i + 1 }
    return out
}

export fn decode(text, amount) {
    return encode(text, 0 - amount)
}
''', [case("caesar shifts forward", eq('m.encode("abc", 3)', '"def"')),
      case("caesar wraps around", eq('m.encode("xyz", 3)', '"abc"')),
      case("caesar keeps case", eq('m.encode("AbC", 1)', '"BcD"')),
      case("caesar decodes", eq('m.decode("def", 3)', '"abc"'))]),

"rot13": ("ROT13", "The Caesar shift by thirteen, which is its own inverse: encoding twice returns the text.", '''
export fn encode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        let lower = ch.lower()
        if lower >= "a" and lower <= "z" {
            let at = (ord(lower) - ord("a") + 13) % 26
            let next = chr(ord("a") + at)
            if ch != lower { out = out + next.upper() } else { out = out + next }
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}

export fn decode(text) {
    return encode(text)
}
''', [case("rot13 shifts letters", eq('m.encode("hello")', '"uryyb"')),
      case("rot13 is its own inverse", eq('m.decode(m.encode("hello"))', '"hello"')),
      case("rot13 keeps digits", eq('m.encode("a1")', '"n1"'))]),

"atbash": ("the Atbash substitution", "The alphabet is mirrored: a becomes z, b becomes y, and the operation is its own inverse.", '''
fn swap(ch) {
    let lower = ch.lower()
    if lower < "a" or lower > "z" { return ch }
    let at = 25 - (ord(lower) - ord("a"))
    let out = chr(ord("a") + at)
    if ch != lower { return out.upper() }
    return out
}

export fn encode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) { out = out + swap(src[i]); i = i + 1 }
    return out
}

export fn decode(text) {
    return encode(text)
}
''', [case("atbash mirrors the alphabet", eq('m.encode("abc")', '"zyx"')),
      case("atbash is its own inverse", eq('m.decode(m.encode("hello"))', '"hello"')),
      case("atbash keeps case", eq('m.encode("Az")', '"Za"'))]),

"vigenere": ("the Vigenere cipher", "A key repeats under the text and each letter shifts by the key letter's position; the key letter is the shift, so the same plaintext letter encodes differently in different places.", '''
fn shift_of(ch, amount) {
    let lower = ch.lower()
    if lower < "a" or lower > "z" { return ch }
    let at = (ord(lower) - ord("a") + amount) % 26
    let out = chr(ord("a") + at)
    if ch != lower { return out.upper() }
    return out
}

export fn encode(text, key) {
    let src = str(text)
    let secret = str(key).lower()
    if len(secret) == 0 { g.fail("vigenere", "the key must not be empty") }
    var out = ""
    var at = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch.lower() >= "a" and ch.lower() <= "z" {
            out = out + shift_of(ch, ord(secret[at % len(secret)]) - ord("a"))
            at = at + 1
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}

export fn decode(text, key) {
    let src = str(text)
    let secret = str(key).lower()
    if len(secret) == 0 { g.fail("vigenere", "the key must not be empty") }
    var out = ""
    var at = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch.lower() >= "a" and ch.lower() <= "z" {
            out = out + shift_of(ch, 0 - (ord(secret[at % len(secret)]) - ord("a")))
            at = at + 1
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}
''', [case("vigenere encodes with a key", eq('m.encode("ATTACK", "LEMON")', '"LXFOPV"')),
      case("vigenere decodes with the key", eq('m.decode("LXFOPV", "LEMON")', '"ATTACK"')),
      case("vigenere refuses an empty key", raises('m.encode("a", "")'))]),

"beaufort": ("the Beaufort cipher", "Like Vigenere with the subtraction reversed: the key letter minus the text letter. It is a reciprocal cipher.", '''
fn shift_of(ch, amount) {
    let lower = ch.lower()
    if lower < "a" or lower > "z" { return ch }
    let at = (amount - (ord(lower) - ord("a"))) % 26
    if at < 0 { at = at + 26 }
    let out = chr(ord("a") + at)
    if ch != lower { return out.upper() }
    return out
}

export fn encode(text, key) {
    let src = str(text)
    let secret = str(key).lower()
    if len(secret) == 0 { g.fail("beaufort", "the key must not be empty") }
    var out = ""
    var at = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch.lower() >= "a" and ch.lower() <= "z" {
            out = out + shift_of(ch, ord(secret[at % len(secret)]) - ord("a"))
            at = at + 1
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}

export fn decode(text, key) {
    return encode(text, key)
}
''', [case("beaufort encodes", eq('m.encode("HELLO", "KEY")', '"DANZQ"')),
      case("beaufort is reciprocal", eq('m.decode(m.encode("HELLO", "KEY"), "KEY")', '"HELLO"'))]),

"autokey": ("the autokey cipher", "The key starts with a primer and then continues with the plaintext itself, so the key stream does not repeat.", '''
fn shift_of(ch, amount) {
    let lower = ch.lower()
    if lower < "a" or lower > "z" { return ch }
    let at = (ord(lower) - ord("a") + amount) % 26
    let out = chr(ord("a") + at)
    if ch != lower { return out.upper() }
    return out
}

export fn encode(text, primer) {
    let src = str(text)
    let key = str(primer).lower()
    if len(key) == 0 { g.fail("autokey", "the primer must not be empty") }
    var stream = key
    var out = ""
    var at = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch.lower() >= "a" and ch.lower() <= "z" {
            out = out + shift_of(ch, ord(stream[at]) - ord("a"))
            stream = stream + ch.lower()
            at = at + 1
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}

export fn decode(text, primer) {
    let src = str(text)
    let key = str(primer).lower()
    if len(key) == 0 { g.fail("autokey", "the primer must not be empty") }
    var stream = key
    var out = ""
    var at = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch.lower() >= "a" and ch.lower() <= "z" {
            let plain = shift_of(ch, 0 - (ord(stream[at]) - ord("a")))
            out = out + plain
            stream = stream + plain.lower()
            at = at + 1
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}
''', [case("autokey encodes", eq('m.encode("ATTACKATDAWN", "QUEENLY")', '"QNXEPVYTWTWP"')),
      case("autokey decodes", eq('m.decode("QNXEPVYTWTWP", "QUEENLY")', '"ATTACKATDAWN"'))]),

"rail_fence": ("the rail fence cipher", "The text is written in a zigzag over a number of rails and read rail by rail; the shape is the key.", '''
export fn encode(text, rails) {
    let src = str(text)
    if rails < 2 { return src }
    var rows = []
    var r = 0
    while r < rails { rows.push(""); r = r + 1 }
    var row = 0
    var step = 1
    var i = 0
    while i < len(src) {
        rows[row] = rows[row] + src[i]
        if row == 0 { step = 1 }
        if row == rails - 1 { step = -1 }
        row = row + step
        i = i + 1
    }
    return join(rows, "")
}

export fn decode(text, rails) {
    let src = str(text)
    if rails < 2 { return src }
    var pattern = []
    var row = 0
    var step = 1
    var i = 0
    while i < len(src) {
        pattern.push(row)
        if row == 0 { step = 1 }
        if row == rails - 1 { step = -1 }
        row = row + step
        i = i + 1
    }
    var counts = []
    var r = 0
    while r < rails { counts.push(0); r = r + 1 }
    i = 0
    while i < len(pattern) { counts[pattern[i]] = counts[pattern[i]] + 1; i = i + 1 }
    var rows = []
    var at = 0
    r = 0
    while r < rails {
        rows.push(src.slice(at, at + counts[r]))
        at = at + counts[r]
        r = r + 1
    }
    var used = []
    r = 0
    while r < rails { used.push(0); r = r + 1 }
    var out = ""
    i = 0
    while i < len(pattern) {
        let which = pattern[i]
        out = out + rows[which][used[which]]
        used[which] = used[which] + 1
        i = i + 1
    }
    return out
}
''', [case("rail fence encodes", eq('m.encode("WEAREDISCOVEREDFLEEATONCE", 3)', '"WECRLTEERDSOEEFEAOCAIVDEN"')),
      case("rail fence decodes", eq('m.decode("WECRLTEERDSOEEFEAOCAIVDEN", 3)', '"WEAREDISCOVEREDFLEEATONCE"')),
      case("rail fence of one rail is itself", eq('m.encode("abc", 1)', '"abc"'))]),

"columnar": ("the columnar transposition", "Write the text in rows under a keyword, then read the columns in the order the keyword's letters sort.", '''
fn order_of(key) {
    let text = str(key).upper()
    var order = []
    var i = 0
    while i < len(text) { order.push(i); i = i + 1 }
    order.sort_by(fn(at) { return text[at] })
    return order
}

export fn encode(text, key) {
    let src = str(text)
    let word = str(key)
    let order = order_of(word)
    let width = len(word)
    var out = ""
    var k = 0
    while k < width {
        let column = order[k]
        var i = column
        while i < len(src) {
            out = out + src[i]
            i = i + width
        }
        k = k + 1
    }
    return out
}

export fn decode(text, key) {
    let src = str(text)
    let word = str(key)
    let order = order_of(word)
    let width = len(word)
    var out = ""
    var i = 0
    while i < len(src) { out = out + " "; i = i + 1 }
    var at = 0
    var k = 0
    while k < width {
        let column = order[k]
        var i = column
        while i < len(src) {
            out = out.slice(0, i) + src[at] + out.slice(i + 1, len(out))
            at = at + 1
            i = i + width
        }
        k = k + 1
    }
    return out
}
''', [case("columnar encodes", eq('m.encode("HELLOWORLD", "KEY")', '"EORHLODLWL"')),
      case("columnar decodes", eq('m.decode(m.encode("HELLOWORLD", "KEY"), "KEY")', '"HELLOWORLD"'))]),

"substitution": ("a keyword substitution alphabet", "A keyword fills the start of the cipher alphabet, the remaining letters follow in order, and the mapping is applied letter by letter.", '''
fn alphabet_for(key) {
    let word = str(key).lower()
    var out = ""
    var seen = {}
    var i = 0
    while i < len(word) {
        let ch = word[i]
        if ch >= "a" and ch <= "z" and not seen.has(ch) {
            seen.set(ch, true)
            out = out + ch
        }
        i = i + 1
    }
    i = 0
    while i < 26 {
        let ch = chr(ord("a") + i)
        if not seen.has(ch) {
            seen.set(ch, true)
            out = out + ch
        }
        i = i + 1
    }
    return out
}

export fn encode(text, key) {
    let src = str(text)
    let map = alphabet_for(key)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        let lower = ch.lower()
        if lower >= "a" and lower <= "z" {
            let at = ord(lower) - ord("a")
            let next = map[at]
            if ch != lower { out = out + next.upper() } else { out = out + next }
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}

export fn decode(text, key) {
    let src = str(text)
    let map = alphabet_for(key)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        let lower = ch.lower()
        if lower >= "a" and lower <= "z" {
            let at = map.index_of(lower)
            let next = chr(ord("a") + at)
            if ch != lower { out = out + next.upper() } else { out = out + next }
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}
''', [case("substitution encodes with a keyword", eq('m.encode("abc", "zyx")', '"zyx"')),
      case("substitution round-trips", eq('m.decode(m.encode("hello world", "qwerty"), "qwerty")', '"hello world"'))]),

"affine": ("the affine cipher", "Each letter is multiplied by a and shifted by b modulo 26; a must be coprime with 26 for the mapping to be invertible.", '''
fn inverse_of(a) {
    var x = 1
    while x < 26 {
        if (a * x) % 26 == 1 { return x }
        x = x + 1
    }
    g.fail("affine", "a must be coprime with 26")
}

export fn encode(text, a, b) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        let lower = ch.lower()
        if lower >= "a" and lower <= "z" {
            let at = ((ord(lower) - ord("a")) * a + b) % 26
            let next = chr(ord("a") + at)
            if ch != lower { out = out + next.upper() } else { out = out + next }
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}

export fn decode(text, a, b) {
    let src = str(text)
    let inv = inverse_of(a)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        let lower = ch.lower()
        if lower >= "a" and lower <= "z" {
            var at = ((ord(lower) - ord("a") - b) * inv) % 26
            if at < 0 { at = at + 26 }
            let next = chr(ord("a") + at)
            if ch != lower { out = out + next.upper() } else { out = out + next }
        } else {
            out = out + ch
        }
        i = i + 1
    }
    return out
}
''', [case("affine encodes", eq('m.encode("AFFINE", 5, 8)', '"IHHWVC"')),
      case("affine decodes", eq('m.decode("IHHWVC", 5, 8)', '"AFFINE"')),
      case("affine refuses a bad multiplier", raises('m.decode("a", 13, 0)'))]),

"bacon": ("Bacon's bilateral cipher", "Each letter becomes five bits, written as a or b; the bits can ride on any two-symbol alphabet.", '''
let CODES = ["aaaaa", "aaaab", "aaaba", "aaabb", "aabaa", "aabab", "aabba", "aabbb", "abaaa", "abaab", "ababa", "ababb", "abbaa", "abbab", "abbba", "abbbb", "baaaa", "baaab", "baaba", "baabb", "babaa", "babab", "babba", "babbb", "bbaaa", "bbaab"]

export fn encode(text) {
    let src = str(text).lower()
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "a" and ch <= "z" { out = out + CODES[ord(ch) - ord("a")] + " " }
        i = i + 1
    }
    return out.trim()
}

export fn decode(text) {
    let src = str(text).lower()
    var out = ""
    var chunk = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch == "a" or ch == "b" {
            chunk = chunk + ch
            if len(chunk) == 5 {
                var at = 0
                while at < len(CODES) and CODES[at] != chunk { at = at + 1 }
                out = out + chr(ord("a") + at)
                chunk = ""
            }
        }
        i = i + 1
    }
    return out
}
''', [case("bacon encodes a letter", eq('m.encode("a")', '"aaaaa"')),
      case("bacon decodes a letter", eq('m.decode("aaaaa")', '"a"')),
      case("bacon round-trips", eq('m.decode(m.encode("hello"))', '"hello"'))]),

"morse": ("Morse code", "Dots and dashes with one space between letters and three between words; the table is the international one.", '''
let TABLE = {"a": ".-", "b": "-...", "c": "-.-.", "d": "-..", "e": ".", "f": "..-.", "g": "--.", "h": "....", "i": "..", "j": ".---", "k": "-.-", "l": ".-..", "m": "--", "n": "-.", "o": "---", "p": ".--.", "q": "--.-", "r": ".-.", "s": "...", "t": "-", "u": "..-", "v": "...-", "w": ".--", "x": "-..-", "y": "-.--", "z": "--..", "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-", "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----."}

export fn encode(text) {
    let src = str(text).lower()
    var words = src.split(" ")
    var out = []
    var w = 0
    while w < len(words) {
        var letters = []
        var i = 0
        while i < len(words[w]) {
            let ch = words[w][i]
            if TABLE.has(ch) { letters.push(TABLE.get(ch)) }
            i = i + 1
        }
        out.push(join(letters, " "))
        w = w + 1
    }
    return join(out, " / ")
}

export fn decode(text) {
    let src = str(text)
    var words = src.split("/")
    var out = []
    var w = 0
    while w < len(words) {
        var letters = words[w].trim().split(" ")
        var word = ""
        var i = 0
        while i < len(letters) {
            let code = letters[i]
            if len(code) > 0 {
                for ch in TABLE {
                    if TABLE.get(ch) == code { word = word + ch }
                }
            }
            i = i + 1
        }
        out.push(word)
        w = w + 1
    }
    return join(out, " ").trim()
}
''', [case("morse encodes SOS", eq('m.encode("sos")', '"... --- ..."')),
      case("morse decodes SOS", eq('m.decode("... --- ...")', '"sos"')),
      case("morse separates words", eq('m.encode("a b")', '".- / -..."'))]),

"xor": ("XOR with a repeating key", "Each character is XORed with the next byte of the key; the operation is its own inverse, so decode is encode.", '''
export fn encode(text, key) {
    let src = str(text)
    let secret = str(key)
    if len(secret) == 0 { g.fail("xor", "the key must not be empty") }
    var out = ""
    var i = 0
    while i < len(src) {
        out = out + chr(ord(src[i]) ^ ord(secret[i % len(secret)]))
        i = i + 1
    }
    return out
}

export fn decode(text, key) {
    return encode(text, key)
}
''', [case("xor round-trips", eq('m.decode(m.encode("hello", "k"), "k")', '"hello"')),
      case("xor changes the text", check('m.encode("hello", "k") != "hello"')),
      case("xor refuses an empty key", raises('m.encode("a", "")'))]),

"otp": ("a one-time pad over a byte alphabet", "Each plaintext byte is shifted by the pad byte modulo 256; with a pad as long as the message and never reused, the cipher is unbreakable.", '''
export fn encode(text, pad) {
    let src = str(text)
    let key = str(pad)
    if len(key) < len(src) { g.fail("otp", "the pad must be at least as long as the text") }
    var out = ""
    var i = 0
    while i < len(src) {
        out = out + chr((ord(src[i]) + ord(key[i])) % 256)
        i = i + 1
    }
    return out
}

export fn decode(text, pad) {
    let src = str(text)
    let key = str(pad)
    if len(key) < len(src) { g.fail("otp", "the pad must be at least as long as the text") }
    var out = ""
    var i = 0
    while i < len(src) {
        var value = (ord(src[i]) - ord(key[i])) % 256
        if value < 0 { value = value + 256 }
        out = out + chr(value)
        i = i + 1
    }
    return out
}
''', [case("otp round-trips", eq('m.decode(m.encode("abc", "xyz"), "xyz")', '"abc"')),
      case("otp refuses a short pad", raises('m.encode("abc", "x")'))]),
}


def cipher_module(name, title, doc, body, tests):
    return Module(path="crypto/cipher/" + name, summary=title, doc=doc, code=G + body, tests=tests)


ENCODINGS = {
"base16": ("base16 (hex)", "Two characters per byte from `0-9a-f`; decode accepts either case.", '''
export fn encode(text) {
    let src = str(text)
    let digits = "0123456789abcdef"
    var out = ""
    var i = 0
    while i < len(src) {
        let value = ord(src[i])
        out = out + digits[int(value / 16)] + digits[value % 16]
        i = i + 1
    }
    return out
}

export fn decode(text) {
    let src = str(text).lower()
    if len(src) % 2 != 0 { g.fail("base16", "odd number of digits") }
    var out = ""
    var i = 0
    while i < len(src) {
        let high = "0123456789abcdef".index_of(src[i])
        let low = "0123456789abcdef".index_of(src[i + 1])
        if high < 0 or low < 0 { g.fail("base16", "not a hex digit") }
        out = out + chr(high * 16 + low)
        i = i + 2
    }
    return out
}
''', [case("base16 encodes bytes", eq('m.encode("Hi")', '"4869"')),
      case("base16 decodes bytes", eq('m.decode("4869")', '"Hi"')),
      case("base16 round-trips", eq('m.decode(m.encode("hello"))', '"hello"'))]),

"base32": ("base32 (RFC 4648)", "Five bits per character from `A-Z2-7`, padded with `=` to a multiple of eight characters.", '''
let ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"

export fn encode(text) {
    let src = str(text)
    var out = ""
    var buffer = 0
    var bits = 0
    var i = 0
    while i < len(src) {
        buffer = (buffer << 8) | ord(src[i])
        bits = bits + 8
        while bits >= 5 {
            bits = bits - 5
            out = out + ALPHABET[(buffer >> bits) & 31]
        }
        i = i + 1
    }
    if bits > 0 { out = out + ALPHABET[(buffer << (5 - bits)) & 31] }
    while len(out) % 8 != 0 { out = out + "=" }
    return out
}

export fn decode(text) {
    let src = str(text).upper()
    var out = ""
    var buffer = 0
    var bits = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch == "=" { i = i + 1; continue }
        let at = ALPHABET.index_of(ch)
        if at < 0 { g.fail("base32", "not a base32 digit") }
        buffer = (buffer << 5) | at
        bits = bits + 5
        if bits >= 8 {
            bits = bits - 8
            out = out + chr((buffer >> bits) & 255)
            buffer = buffer & ((1 << bits) - 1)
        }
        i = i + 1
    }
    return out
}
''', [case("base32 encodes", eq('m.encode("hi")', '"NBUQ===="')),
      case("base32 decodes", eq('m.decode("NBUQ====")', '"hi"')),
      case("base32 round-trips", eq('m.decode(m.encode("hello"))', '"hello"'))]),

"base32hex": ("base32hex (extended hex)", "Base32 with `0-9A-V` instead of `A-Z2-7`, so the encoded text sorts like the bytes it carries.", '''
let ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUV"

export fn encode(text) {
    let src = str(text)
    var out = ""
    var buffer = 0
    var bits = 0
    var i = 0
    while i < len(src) {
        buffer = (buffer << 8) | ord(src[i])
        bits = bits + 8
        while bits >= 5 {
            bits = bits - 5
            out = out + ALPHABET[(buffer >> bits) & 31]
        }
        i = i + 1
    }
    if bits > 0 { out = out + ALPHABET[(buffer << (5 - bits)) & 31] }
    while len(out) % 8 != 0 { out = out + "=" }
    return out
}

export fn decode(text) {
    let src = str(text).upper()
    var out = ""
    var buffer = 0
    var bits = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch == "=" { i = i + 1; continue }
        let at = ALPHABET.index_of(ch)
        if at < 0 { g.fail("base32hex", "not a base32hex digit") }
        buffer = (buffer << 5) | at
        bits = bits + 5
        if bits >= 8 {
            bits = bits - 8
            out = out + chr((buffer >> bits) & 255)
            buffer = buffer & ((1 << bits) - 1)
        }
        i = i + 1
    }
    return out
}
''', [case("base32hex encodes", eq('m.encode("hi")', '"D1KG===="')),
      case("base32hex round-trips", eq('m.decode(m.encode("hello"))', '"hello"'))]),

"base58": ("base58 (Bitcoin alphabet)", "The alphabet omits the characters that look alike in print: 0, O, I and l.", '''
let ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

export fn encode(text) {
    let src = str(text)
    var value = 0
    var i = 0
    while i < len(src) { value = value * 256 + ord(src[i]); i = i + 1 }
    if value == 0 { return "1" }
    var out = ""
    while value > 0 {
        out = ALPHABET[value % 58] + out
        value = int(value / 58)
    }
    return out
}

export fn decode(text) {
    let src = str(text)
    var value = 0
    var i = 0
    while i < len(src) {
        let at = ALPHABET.index_of(src[i])
        if at < 0 { g.fail("base58", "not a base58 digit") }
        value = value * 58 + at
        i = i + 1
    }
    var out = ""
    while value > 0 {
        out = chr(value % 256) + out
        value = int(value / 256)
    }
    return out
}
''', [case("base58 encodes", eq('m.encode("hi")', '"8wr"')),
      case("base58 round-trips", eq('m.decode(m.encode("hello"))', '"hello"')),
      case("base58 rejects a lookalike", raises('m.decode("0")'))]),

"base62": ("base62", "Digits and both cases, in the order `0-9A-Za-z`; shorter than hex and URL-safe.", '''
let ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"

export fn encode(text) {
    let src = str(text)
    var value = 0
    var i = 0
    while i < len(src) { value = value * 256 + ord(src[i]); i = i + 1 }
    if value == 0 { return "0" }
    var out = ""
    while value > 0 {
        out = ALPHABET[value % 62] + out
        value = int(value / 62)
    }
    return out
}

export fn decode(text) {
    let src = str(text)
    var value = 0
    var i = 0
    while i < len(src) {
        let at = ALPHABET.index_of(src[i])
        if at < 0 { g.fail("base62", "not a base62 digit") }
        value = value * 62 + at
        i = i + 1
    }
    var out = ""
    while value > 0 {
        out = chr(value % 256) + out
        value = int(value / 256)
    }
    return out
}
''', [case("base62 encodes", eq('m.encode("hi")', '"6x7"')),
      case("base62 round-trips", eq('m.decode(m.encode("hello"))', '"hello"'))]),

"base64": ("base64 (RFC 4648)", "Six bits per character from `A-Za-z0-9+/`, padded with `=` to a multiple of four.", '''
let ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

export fn encode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i + 2 < len(src) {
        let a = ord(src[i])
        let b = ord(src[i + 1])
        let c = ord(src[i + 2])
        out = out + ALPHABET[a >> 2]
        out = out + ALPHABET[((a & 3) << 4) | (b >> 4)]
        out = out + ALPHABET[((b & 15) << 2) | (c >> 6)]
        out = out + ALPHABET[c & 63]
        i = i + 3
    }
    let left = len(src) - i
    if left == 1 {
        let a = ord(src[i])
        out = out + ALPHABET[a >> 2] + ALPHABET[(a & 3) << 4] + "=="
    } else if left == 2 {
        let a = ord(src[i])
        let b = ord(src[i + 1])
        out = out + ALPHABET[a >> 2] + ALPHABET[((a & 3) << 4) | (b >> 4)] + ALPHABET[(b & 15) << 2] + "="
    }
    return out
}

export fn decode(text) {
    let src = str(text).replace("\\n", "").replace("\\r", "")
    var out = ""
    var buffer = 0
    var bits = 0
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch == "=" { i = i + 1; continue }
        let at = ALPHABET.index_of(ch)
        if at < 0 { g.fail("base64", "not a base64 digit") }
        buffer = (buffer << 6) | at
        bits = bits + 6
        if bits >= 8 {
            bits = bits - 8
            out = out + chr((buffer >> bits) & 255)
            buffer = buffer & ((1 << bits) - 1)
        }
        i = i + 1
    }
    return out
}
''', [case("base64 encodes", eq('m.encode("hi")', '"aGk="')),
      case("base64 decodes", eq('m.decode("aGk=")', '"hi"')),
      case("base64 round-trips", eq('m.decode(m.encode("hello world"))', '"hello world"')),
      case("base64 pads one byte", eq('m.encode("a")', '"YQ=="'))]),

"base64url": ("base64url", "Base64 with `-` and `_` instead of `+` and `/`, so the result can live in a URL or a filename.", '''
let ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

export fn encode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i + 2 < len(src) {
        let a = ord(src[i])
        let b = ord(src[i + 1])
        let c = ord(src[i + 2])
        out = out + ALPHABET[a >> 2]
        out = out + ALPHABET[((a & 3) << 4) | (b >> 4)]
        out = out + ALPHABET[((b & 15) << 2) | (c >> 6)]
        out = out + ALPHABET[c & 63]
        i = i + 3
    }
    let left = len(src) - i
    if left == 1 {
        let a = ord(src[i])
        out = out + ALPHABET[a >> 2] + ALPHABET[(a & 3) << 4]
    } else if left == 2 {
        let a = ord(src[i])
        let b = ord(src[i + 1])
        out = out + ALPHABET[a >> 2] + ALPHABET[((a & 3) << 4) | (b >> 4)] + ALPHABET[(b & 15) << 2]
    }
    return out
}

export fn decode(text) {
    let src = str(text)
    var out = ""
    var buffer = 0
    var bits = 0
    var i = 0
    while i < len(src) {
        let at = ALPHABET.index_of(src[i])
        if at < 0 { g.fail("base64url", "not a base64url digit") }
        buffer = (buffer << 6) | at
        bits = bits + 6
        if bits >= 8 {
            bits = bits - 8
            out = out + chr((buffer >> bits) & 255)
        }
        i = i + 1
    }
    return out
}
''', [case("base64url encodes without padding", eq('m.encode("hi")', '"aGk"')),
      case("base64url round-trips", eq('m.decode(m.encode("hello?"))', '"hello?"')),
      case("base64url uses no plus", eq('m.encode("~~~")', '"fn5-"'))]),

"ascii85": ("ASCII85", "Four bytes become five characters from `!` to `u`; a run of four zero bytes becomes a single `z`.", '''
export fn encode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i + 3 < len(src) {
        let block = ord(src[i]) * 16777216 + ord(src[i + 1]) * 65536 + ord(src[i + 2]) * 256 + ord(src[i + 3])
        if block == 0 {
            out = out + "z"
        } else {
            var digits = []
            var k = 0
            while k < 5 { digits.push(0); k = k + 1 }
            var value = block
            k = 4
            while k >= 0 {
                digits[k] = value % 85
                value = int(value / 85)
                k = k - 1
            }
            k = 0
            while k < 5 { out = out + chr(33 + digits[k]); k = k + 1 }
        }
        i = i + 4
    }
    let left = len(src) - i
    if left > 0 {
        var block = 0
        var k = 0
        while k < 4 {
            block = block * 256
            if k < left { block = block + ord(src[i + k]) }
            k = k + 1
        }
        var digits = []
        k = 0
        while k < 5 { digits.push(0); k = k + 1 }
        var value = block
        k = 4
        while k >= 0 {
            digits[k] = value % 85
            value = int(value / 85)
            k = k - 1
        }
        k = 0
        while k < left + 1 { out = out + chr(33 + digits[k]); k = k + 1 }
    }
    return out
}

export fn decode(text) {
    let src = str(text)
    var out = ""
    var digits = []
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch == "z" and len(digits) == 0 {
            out = out + chr(0) + chr(0) + chr(0) + chr(0)
            i = i + 1
            continue
        }
        if ch >= "!" and ch <= "u" {
            digits.push(ord(ch) - 33)
            if len(digits) == 5 {
                var block = 0
                var k = 0
                while k < 5 { block = block * 85 + digits[k]; k = k + 1 }
                out = out + chr(int(block / 16777216) % 256) + chr(int(block / 65536) % 256) + chr(int(block / 256) % 256) + chr(block % 256)
                digits = []
            }
        }
        i = i + 1
    }
    if len(digits) > 1 {
        let count = len(digits)
        while len(digits) < 5 { digits.push(84) }
        var block = 0
        var k = 0
        while k < 5 { block = block * 85 + digits[k]; k = k + 1 }
        var full = chr(int(block / 16777216) % 256) + chr(int(block / 65536) % 256) + chr(int(block / 256) % 256) + chr(block % 256)
        out = out + full.slice(0, count - 1)
    }
    return out
}
''', [case("ascii85 encodes", eq('m.encode("hello")', '"BOu!rDZ"')),
      case("ascii85 round-trips", eq('m.decode(m.encode("hello world"))', '"hello world"')),
      case("ascii85 reads a zero run", eq("len(m.decode(\"z\"))", "4"))]),

"url": ("percent-encoding for a URL component", "Everything outside the unreserved set becomes `%XX`; decode turns the escapes back into bytes.", '''
fn safe(ch) {
    return (ch >= "a" and ch <= "z") or (ch >= "A" and ch <= "Z") or (ch >= "0" and ch <= "9") or ch == "-" or ch == "_" or ch == "." or ch == "~"
}

export fn encode(text) {
    let src = str(text)
    let digits = "0123456789ABCDEF"
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if safe(ch) {
            out = out + ch
        } else if ch == " " {
            out = out + "%20"
        } else {
            let value = ord(ch)
            out = out + "%" + digits[int(value / 16)] + digits[value % 16]
        }
        i = i + 1
    }
    return out
}

export fn decode(text) {
    let src = str(text).replace("+", " ")
    var out = ""
    var i = 0
    while i < len(src) {
        if src[i] == "%" {
            if i + 2 >= len(src) { g.fail("url", "a percent escape needs two digits") }
            let high = "0123456789ABCDEF".index_of(src[i + 1].upper())
            let low = "0123456789ABCDEF".index_of(src[i + 2].upper())
            if high < 0 or low < 0 { g.fail("url", "not a percent escape") }
            out = out + chr(high * 16 + low)
            i = i + 3
        } else {
            out = out + src[i]
            i = i + 1
        }
    }
    return out
}
''', [case("url encodes a space", eq('m.encode("a b")', '"a%20b"')),
      case("url encodes a slash", eq('m.encode("a/b")', '"a%2Fb"')),
      case("url decodes an escape", eq('m.decode("a%20b")', '"a b"')),
      case("url round-trips", eq('m.decode(m.encode("a+b&c"))', '"a+b&c"'))]),

"html_entities": ("HTML entities", "The five characters that must not appear raw in HTML, plus numeric escapes for everything else.", '''
let TABLE = {"&": "&amp;", "<": "&lt;", ">": "&gt;", "\\"": "&quot;", "'": "&#39;"}
let BACK = {"amp": "&", "lt": "<", "gt": ">", "quot": "\\"", "#39": "'", "apos": "'", "nbsp": " "}

export fn encode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if TABLE.has(ch) { out = out + TABLE.get(ch) } else { out = out + ch }
        i = i + 1
    }
    return out
}

export fn decode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        if src[i] == "&" {
            var end = i + 1
            while end < len(src) and src[end] != ";" and end - i < 10 { end = end + 1 }
            if end < len(src) and src[end] == ";" {
                let name = src.slice(i + 1, end)
                if BACK.has(name) {
                    out = out + BACK.get(name)
                } else if name.starts_with("#") {
                    let digits = name.slice(1, len(name))
                    var value = 0
                    if digits.starts_with("x") {
                        var k = 1
                        while k < len(digits) { value = value * 16 + "0123456789abcdef".index_of(digits[k].lower()); k = k + 1 }
                    } else {
                        var k = 0
                        while k < len(digits) { value = value * 10 + (ord(digits[k]) - 48); k = k + 1 }
                    }
                    out = out + chr(value)
                } else {
                    out = out + src.slice(i, end + 1)
                }
                i = end + 1
                continue
            }
        }
        out = out + src[i]
        i = i + 1
    }
    return out
}
''', [case("entities encode a tag", eq('m.encode("<a>")', '"&lt;a&gt;"')),
      case("entities encode an ampersand", eq('m.encode("a & b")', '"a &amp; b"')),
      case("entities decode a tag", eq('m.decode("&lt;a&gt;")', '"<a>"')),
      case("entities decode a number", eq('m.decode("&#65;")', '"A"'))]),

"quoted_printable": ("quoted-printable", "Bytes outside the printable range become `=XX`; decode reverses it. Lines are not folded here, which keeps the module a pure byte map.", '''
export fn encode(text) {
    let src = str(text)
    let digits = "0123456789ABCDEF"
    var out = ""
    var i = 0
    while i < len(src) {
        let value = ord(src[i])
        if value == 61 or value < 32 or value > 126 {
            out = out + "=" + digits[int(value / 16)] + digits[value % 16]
        } else {
            out = out + src[i]
        }
        i = i + 1
    }
    return out
}

export fn decode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        if src[i] == "=" {
            if i + 2 >= len(src) { g.fail("quoted_printable", "an escape needs two digits") }
            let high = "0123456789ABCDEF".index_of(src[i + 1].upper())
            let low = "0123456789ABCDEF".index_of(src[i + 2].upper())
            if high < 0 or low < 0 { g.fail("quoted_printable", "not a quoted-printable escape") }
            out = out + chr(high * 16 + low)
            i = i + 3
        } else {
            out = out + src[i]
            i = i + 1
        }
    }
    return out
}
''', [case("quoted_printable encodes an equals", eq('m.encode("a=b")', '"a=3Db"')),
      case("quoted_printable decodes", eq('m.decode("a=3Db")', '"a=b"')),
      case("quoted_printable keeps printable text", eq('m.encode("hello")', '"hello"'))]),

"uuencode": ("uuencode", "Three bytes become four characters by adding 32; each line starts with a length character.", '''
export fn encode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        let left = len(src) - i
        var take = 3
        if left < take { take = left }
        var block = 0
        var k = 0
        while k < 3 {
            block = block * 256
            if k < take { block = block + ord(src[i + k]) }
            k = k + 1
        }
        var chunk = chr(32 + take)
        k = 3
        while k >= 0 {
            chunk = chunk + chr(32 + (int(block / (64 ** k)) % 64))
            k = k - 1
        }
        out = out + chunk
        i = i + 3
    }
    return out
}

export fn decode(text) {
    let src = str(text)
    var out = ""
    var i = 0
    while i < len(src) {
        let count = ord(src[i]) - 32
        if count <= 0 or count > 3 { i = i + 1; continue }
        var block = 0
        var k = 0
        while k < 4 {
            block = block * 64 + (ord(src[i + 1 + k]) - 32)
            k = k + 1
        }
        let b0 = int(block / 65536) % 256
        let b1 = int(block / 256) % 256
        let b2 = block % 256
        let chunk = chr(b0) + chr(b1) + chr(b2)
        out = out + chunk.slice(0, count)
        i = i + 5
    }
    return out
}
''', [case("uuencode encodes", eq('m.encode("Cat")', '"#0V%T"')),
      case("uuencode decodes", eq('m.decode("#0V%T")', '"Cat"')),
      case("uuencode round-trips", eq('m.decode(m.encode("hello"))', '"hello"'))]),

"utf8": ("UTF-8 as bytes", "A code point becomes one to four bytes; `encode` returns the byte values as a list and `decode` reads them back.", '''
export fn encode(text) {
    let src = str(text)
    var out = []
    var i = 0
    while i < len(src) {
        let value = ord(src[i])
        if value < 128 {
            out.push(value)
        } else if value < 2048 {
            out.push(192 + int(value / 64))
            out.push(128 + value % 64)
        } else if value < 65536 {
            out.push(224 + int(value / 4096))
            out.push(128 + int(value / 64) % 64)
            out.push(128 + value % 64)
        } else {
            out.push(240 + int(value / 262144))
            out.push(128 + int(value / 4096) % 64)
            out.push(128 + int(value / 64) % 64)
            out.push(128 + value % 64)
        }
        i = i + 1
    }
    return out
}

export fn decode(bytes) {
    var out = ""
    var i = 0
    while i < len(bytes) {
        let first = bytes[i]
        if first < 128 {
            out = out + chr(first)
            i = i + 1
        } else if first < 224 {
            out = out + chr((first - 192) * 64 + (bytes[i + 1] - 128))
            i = i + 2
        } else if first < 240 {
            out = out + chr((first - 224) * 4096 + (bytes[i + 1] - 128) * 64 + (bytes[i + 2] - 128))
            i = i + 3
        } else {
            out = out + chr((first - 240) * 262144 + (bytes[i + 1] - 128) * 4096 + (bytes[i + 2] - 128) * 64 + (bytes[i + 3] - 128))
            i = i + 4
        }
    }
    return out
}
''', [case("utf8 encodes ascii", eq('m.encode("Hi")', "[72, 105]")),
      case("utf8 encodes two bytes", eq('m.encode("é")', "[195, 169]")),
      case("utf8 decodes ascii", eq('m.decode([72, 105])', '"Hi"')),
      case("utf8 round-trips", eq('m.decode(m.encode("héllo"))', '"héllo"'))]),
}


def encoding_module(name, title, doc, body, tests):
    return Module(path="codec/" + name, summary=title, doc=doc, code=G + body, tests=tests)


def modules():
    for name, (title, doc, body, tests) in CIPHERS.items():
        yield cipher_module(name, title, doc, body, tests)
    for name, (title, doc, body, tests) in ENCODINGS.items():
        yield encoding_module(name, title, doc, body, tests)
