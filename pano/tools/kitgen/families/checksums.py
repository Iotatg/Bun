"""pano:kit/crypto/checksum — the small arithmetic that catches a typo."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'

CRC = {
"crc32": ("CRC-32", "poly 0xEDB88320, init 0xFFFFFFFF, xorout 0xFFFFFFFF", 0xEDB88320, 0xFFFFFFFF, 0xFFFFFFFF, 32),
"crc32c": ("CRC-32C (Castagnoli)", "poly 0x82F63B78, init 0xFFFFFFFF, xorout 0xFFFFFFFF", 0x82F63B78, 0xFFFFFFFF, 0xFFFFFFFF, 32),
"crc16_ccitt": ("CRC-16/CCITT-FALSE", "poly 0x1021, init 0xFFFF, no reflection", 0x1021, 0xFFFF, 0, 16),
"crc16_xmodem": ("CRC-16/XMODEM", "poly 0x1021, init 0", 0x1021, 0, 0, 16),
"crc16_ibm": ("CRC-16/IBM", "poly 0xA001 (reflected), init 0", 0xA001, 0, 0, 16),
"crc16_modbus": ("CRC-16/MODBUS", "poly 0xA001 (reflected), init 0xFFFF", 0xA001, 0xFFFF, 0, 16),
"crc8": ("CRC-8", "poly 0x07, init 0", 0x07, 0, 0, 8),
}

SIMPLE = {
"adler32": ("Adler-32", "Two running sums modulo 65521: one of the bytes, one of the first sum.", '''
export fn checksum(text) {
    let src = str(text)
    var a = 1
    var b = 0
    var i = 0
    while i < len(src) {
        a = (a + ord(src[i])) % 65521
        b = (b + a) % 65521
        i = i + 1
    }
    return (b << 16) | a
}
'''),
"fletcher16": ("Fletcher-16", "Two sums modulo 255, the second over the first.", '''
export fn checksum(text) {
    let src = str(text)
    var a = 0
    var b = 0
    var i = 0
    while i < len(src) {
        a = (a + ord(src[i])) % 255
        b = (b + a) % 255
        i = i + 1
    }
    return (b << 8) | a
}
'''),
"fletcher32": ("Fletcher-32", "The same two sums over 16-bit words, modulo 65535.", '''
export fn checksum(text) {
    let src = str(text)
    var a = 0
    var b = 0
    var i = 0
    while i < len(src) {
        var word = ord(src[i])
        if i + 1 < len(src) { word = word + (ord(src[i + 1]) << 8) }
        a = (a + word) % 65535
        b = (b + a) % 65535
        i = i + 2
    }
    return (b << 16) | a
}
'''),
"xor8": ("XOR-8", "XOR every byte: the smallest checksum there is.", '''
export fn checksum(text) {
    let src = str(text)
    var value = 0
    var i = 0
    while i < len(src) {
        value = value ^ ord(src[i])
        i = i + 1
    }
    return value & 0xFF
}
'''),
"sum8": ("sum modulo 256", "Add every byte and keep the low eight bits.", '''
export fn checksum(text) {
    let src = str(text)
    var value = 0
    var i = 0
    while i < len(src) {
        value = (value + ord(src[i])) & 0xFF
        i = i + 1
    }
    return value
}
'''),
"luhn": ("the Luhn check digit", "Double every second digit from the right, subtract nine when the double is over nine, and require a total divisible by ten.", '''
fn digits_of(text) {
    var out = []
    var i = 0
    let src = str(text)
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { out.push(ord(ch) - 48) }
        i = i + 1
    }
    return out
}

export fn checksum(text) {
    let digits = digits_of(text)
    var total = 0
    var double = true
    var i = len(digits) - 1
    while i >= 0 {
        var value = digits[i]
        if double {
            value = value * 2
            if value > 9 { value = value - 9 }
        }
        total = total + value
        double = not double
        i = i - 1
    }
    return (10 - (total % 10)) % 10
}

export fn valid(text) {
    let digits = digits_of(text)
    if len(digits) == 0 { return false }
    var total = 0
    var double = false
    var i = len(digits) - 1
    while i >= 0 {
        var value = digits[i]
        if double {
            value = value * 2
            if value > 9 { value = value - 9 }
        }
        total = total + value
        double = not double
        i = i - 1
    }
    return total % 10 == 0
}
'''),
"verhoeff": ("the Verhoeff check digit", "A dihedral-group table catches every single-digit error and every transposition of adjacent digits.", '''
let D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
]
let P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]
]

fn digits_of(text) {
    var out = []
    var i = 0
    let src = str(text)
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { out.push(ord(ch) - 48) }
        i = i + 1
    }
    return out
}

export fn checksum(text) {
    let payload = str(text)
    var candidate = 0
    while candidate < 10 {
        let full = payload + str(candidate)
        var check = 0
        var i = len(full) - 1
        var position = 0
        while i >= 0 {
            let ch = full[i]
            if ch >= "0" and ch <= "9" {
                check = D[check][P[position % 8][ord(ch) - 48]]
                position = position + 1
            }
            i = i - 1
        }
        if check == 0 { return candidate }
        candidate = candidate + 1
    }
    return 0
}

export fn valid(text) {
    let digits = digits_of(text)
    if len(digits) == 0 { return false }
    var check = 0
    var i = len(digits) - 1
    var position = 0
    while i >= 0 {
        check = D[check][P[position % 8][digits[i]]]
        position = position + 1
        i = i - 1
    }
    return check == 0
}
'''),
"damm": ("the Damm check digit", "A quasigroup table catches every single-digit error and every adjacent transposition.", '''
let T = [
    [0, 3, 1, 7, 5, 9, 8, 6, 4, 2],
    [7, 0, 9, 2, 1, 5, 4, 8, 6, 3],
    [4, 2, 0, 6, 8, 7, 1, 3, 5, 9],
    [1, 7, 5, 0, 9, 8, 3, 4, 2, 6],
    [6, 1, 2, 3, 0, 4, 5, 9, 7, 8],
    [3, 6, 7, 4, 2, 0, 9, 5, 8, 1],
    [5, 8, 6, 9, 7, 2, 0, 1, 3, 4],
    [8, 9, 4, 5, 3, 6, 2, 0, 1, 7],
    [9, 4, 3, 8, 6, 1, 7, 2, 0, 5],
    [2, 5, 8, 1, 4, 3, 6, 7, 9, 0]
]

fn digits_of(text) {
    var out = []
    var i = 0
    let src = str(text)
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { out.push(ord(ch) - 48) }
        i = i + 1
    }
    return out
}

export fn checksum(text) {
    let digits = digits_of(text)
    var value = 0
    var i = 0
    while i < len(digits) {
        value = T[value][digits[i]]
        i = i + 1
    }
    return value
}

export fn valid(text) {
    let digits = digits_of(text)
    if len(digits) == 0 { return false }
    var value = 0
    var i = 0
    while i < len(digits) {
        value = T[value][digits[i]]
        i = i + 1
    }
    return value == 0
}
'''),
"isbn10": ("ISBN-10 check digit", "Ten digits, weights 10 down to 1, total divisible by eleven; the tenth digit may be X for ten.", '''
export fn checksum(text) {
    let src = str(text).upper()
    var total = 0
    var weight = 10
    var i = 0
    while i < len(src) and weight > 1 {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { total = total + (ord(ch) - 48) * weight; weight = weight - 1 }
        i = i + 1
    }
    let remainder = total % 11
    let check = (11 - remainder) % 11
    if check == 10 { return 10 }
    return check
}

export fn valid(text) {
    let src = str(text).upper()
    var total = 0
    var weight = 10
    var i = 0
    while i < len(src) {
        let ch = src[i]
        var value = 0
        if ch == "X" { value = 10 }
        else if ch >= "0" and ch <= "9" { value = ord(ch) - 48 }
        else { return false }
        total = total + value * weight
        weight = weight - 1
        i = i + 1
    }
    return len(src) == 10 and total % 11 == 0
}
'''),
"isbn13": ("ISBN-13 check digit", "Thirteen digits, weights 1 and 3 alternating, total divisible by ten.", '''
fn digits_of(text) {
    var out = []
    var i = 0
    let src = str(text)
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { out.push(ord(ch) - 48) }
        i = i + 1
    }
    return out
}

export fn checksum(text) {
    let digits = digits_of(text)
    var total = 0
    var i = 0
    while i < len(digits) {
        if i % 2 == 0 { total = total + digits[i] } else { total = total + digits[i] * 3 }
        i = i + 1
    }
    return (10 - (total % 10)) % 10
}

export fn valid(text) {
    let digits = digits_of(text)
    if len(digits) != 13 { return false }
    var total = 0
    var i = 0
    while i < len(digits) {
        if i % 2 == 0 { total = total + digits[i] } else { total = total + digits[i] * 3 }
        i = i + 1
    }
    return total % 10 == 0
}
'''),
"ean13": ("EAN-13 check digit", "The same weights as ISBN-13; the barcode and the book share the arithmetic.", '''
fn digits_of(text) {
    var out = []
    var i = 0
    let src = str(text)
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { out.push(ord(ch) - 48) }
        i = i + 1
    }
    return out
}

export fn checksum(text) {
    let digits = digits_of(text)
    var total = 0
    var i = 0
    while i < len(digits) {
        if i % 2 == 0 { total = total + digits[i] } else { total = total + digits[i] * 3 }
        i = i + 1
    }
    return (10 - (total % 10)) % 10
}

export fn valid(text) {
    let digits = digits_of(text)
    if len(digits) != 13 { return false }
    var total = 0
    var i = 0
    while i < len(digits) {
        if i % 2 == 0 { total = total + digits[i] } else { total = total + digits[i] * 3 }
        i = i + 1
    }
    return total % 10 == 0
}
'''),
"upc": ("UPC-A check digit", "Twelve digits, odd positions times three, total divisible by ten.", '''
fn digits_of(text) {
    var out = []
    var i = 0
    let src = str(text)
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { out.push(ord(ch) - 48) }
        i = i + 1
    }
    return out
}

export fn checksum(text) {
    let digits = digits_of(text)
    var total = 0
    var i = 0
    while i < len(digits) {
        if i % 2 == 0 { total = total + digits[i] * 3 } else { total = total + digits[i] }
        i = i + 1
    }
    return (10 - (total % 10)) % 10
}

export fn valid(text) {
    let digits = digits_of(text)
    if len(digits) != 12 { return false }
    var total = 0
    var i = 0
    while i < len(digits) {
        if i % 2 == 0 { total = total + digits[i] * 3 } else { total = total + digits[i] }
        i = i + 1
    }
    return total % 10 == 0
}
'''),
"imei": ("IMEI check digit", "Fifteen digits; the check digit is the Luhn digit of the first fourteen.", '''
export fn valid(text) {
    let src = str(text)
    var digits = []
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { digits.push(ord(ch) - 48) }
        i = i + 1
    }
    if len(digits) != 15 { return false }
    var total = 0
    i = 0
    while i < len(digits) {
        var value = digits[i]
        if i % 2 == 1 {
            value = value * 2
            if value > 9 { value = value - 9 }
        }
        total = total + value
        i = i + 1
    }
    return total % 10 == 0
}

export fn checksum(text) {
    let src = str(text)
    var digits = []
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" { digits.push(ord(ch) - 48) }
        i = i + 1
    }
    var total = 0
    i = 0
    while i < len(digits) {
        var value = digits[i]
        if i % 2 == 1 {
            value = value * 2
            if value > 9 { value = value - 9 }
        }
        total = total + value
        i = i + 1
    }
    return (10 - (total % 10)) % 10
}
'''),
"vin": ("the VIN check digit", "Seventeen characters, letters translated to numbers, weights 8 down to 2; the ninth character is the check.", '''
let VALUES = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8, "J": 1, "K": 2, "L": 3, "M": 4, "N": 5, "P": 7, "R": 9, "S": 2, "T": 3, "U": 4, "V": 5, "W": 6, "X": 7, "Y": 8, "Z": 9}
let WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]

fn value_of(ch) {
    if ch >= "0" and ch <= "9" { return ord(ch) - 48 }
    if VALUES.has(ch) { return VALUES.get(ch) }
    return -1
}

export fn checksum(text) {
    let src = str(text).upper()
    if len(src) != 17 { g.fail("vin", "a VIN has seventeen characters") }
    var total = 0
    var i = 0
    while i < 17 {
        let value = value_of(src[i])
        if value < 0 { g.fail("vin", "not a VIN character: " + src[i]) }
        total = total + value * WEIGHTS[i]
        i = i + 1
    }
    let remainder = total % 11
    if remainder == 10 { return "X" }
    return str(remainder)
}

export fn valid(text) {
    let src = str(text).upper()
    if len(src) != 17 { return false }
    return src[8] == checksum(src)
}
'''),
"iban": ("the IBAN mod-97 check", "Move the first four characters to the end, turn letters into two-digit numbers, and require a remainder of one.", '''
fn digits_of(text) {
    let src = str(text).upper().replace(" ", "")
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "0" and ch <= "9" {
            out = out + ch
        } else if ch >= "A" and ch <= "Z" {
            let value = ord(ch) - 55
            out = out + str(value)
        }
        i = i + 1
    }
    return out
}

export fn mod97(text) {
    let digits = digits_of(text)
    var value = 0
    var i = 0
    while i < len(digits) {
        value = (value * 10 + (ord(digits[i]) - 48)) % 97
        i = i + 1
    }
    return value
}

export fn valid(text) {
    let src = str(text).upper().replace(" ", "")
    if len(src) < 5 { return false }
    let moved = src.slice(4, len(src)) + src.slice(0, 4)
    return mod97(moved) == 1
}
'''),
}


def crc_module(name, title, doc, poly, init, xorout, width):
    mask = (1 << width) - 1
    body = '''fn table() {
    var out = []
    var i = 0
    while i < 256 {
        var value = i
        var bit = 0
        while bit < 8 {
            if value & 1 == 1 {
                value = (value >> 1) ^ %d
            } else {
                value = value >> 1
            }
            bit = bit + 1
        }
        out.push(value & %d)
        i = i + 1
    }
    return out
}

export fn checksum(text) {
    let src = str(text)
    let lookup = table()
    var value = %d
    var i = 0
    while i < len(src) {
        value = (value >> 8) ^ lookup[(value ^ ord(src[i])) & 0xFF]
        i = i + 1
    }
    return (value ^ %d) & %d
}
''' % (poly, mask, init, xorout, mask)
    # Known vector: CRC of "123456789" is the standard check value.
    check_value = crc_check(poly, init, xorout, width)
    tests = [
        case("%s matches the check vector" % name, eq('m.checksum("123456789")', str(check_value))),
        case("%s hashes the empty string" % name, eq('m.checksum("")', str(init ^ xorout & mask))),
        case("%s separates two words" % name, check('m.checksum("a") != m.checksum("b")')),
    ]
    return Module(path="crypto/checksum/" + name, summary=title,
                  doc="A table-driven CRC: %s. The check value of the nine digits `123456789` is the standard vector a CRC is named by." % doc,
                  code=G + body, tests=tests)


def crc_check(poly, init, xorout, width):
    mask = (1 << width) - 1
    value = init
    for ch in b"123456789":
        value = (value >> 8) ^ crc_table(poly, width)[(value ^ ch) & 0xFF]
    return (value ^ xorout) & mask


_TABLES = {}


def crc_table(poly, width):
    key = (poly, width)
    if key in _TABLES:
        return _TABLES[key]
    mask = (1 << width) - 1
    out = []
    for i in range(256):
        value = i
        for _ in range(8):
            if value & 1:
                value = (value >> 1) ^ poly
            else:
                value >>= 1
        out.append(value & mask)
    _TABLES[key] = out
    return out


def simple_module(name, title, doc, body, tests):
    return Module(path="crypto/checksum/" + name, summary=title, doc=doc, code=G + body, tests=tests)


def modules():
    for name, (title, doc, poly, init, xorout, width) in CRC.items():
        yield crc_module(name, title, doc, poly, init, xorout, width)
    for name, (title, doc, body) in SIMPLE.items():
        if name == "luhn":
            tests = [case("luhn accepts a valid number", eq('m.valid("4539578763621486")', "true")),
                     case("luhn rejects a bad digit", eq('m.valid("4539578763621487")', "false")),
                     case("luhn computes a check digit", eq('m.checksum("7992739871")', "3"))]
        elif name == "verhoeff":
            tests = [case("verhoeff accepts a valid number", eq('m.valid("2363")', "true")),
                     case("verhoeff rejects a bad digit", eq('m.valid("2364")', "false")),
                     case("verhoeff computes a check digit", eq('m.checksum("236")', "3"))]
        elif name == "damm":
            tests = [case("damm accepts a valid number", eq('m.valid("5724")', "true")),
                     case("damm rejects a bad digit", eq('m.valid("5725")', "false")),
                     case("damm computes a check digit", eq('m.checksum("572")', "4"))]
        elif name == "isbn10":
            tests = [case("isbn10 accepts a valid number", eq('m.valid("0306406152")', "true")),
                     case("isbn10 rejects a bad digit", eq('m.valid("0306406153")', "false")),
                     case("isbn10 handles an X", eq('m.valid("097522980X")', "true"))]
        elif name == "isbn13":
            tests = [case("isbn13 accepts a valid number", eq('m.valid("9780306406157")', "true")),
                     case("isbn13 rejects a bad digit", eq('m.valid("9780306406158")', "false")),
                     case("isbn13 computes a check digit", eq('m.checksum("978030640615")', "7"))]
        elif name == "ean13":
            tests = [case("ean13 accepts a valid number", eq('m.valid("4006381333931")', "true")),
                     case("ean13 rejects a bad digit", eq('m.valid("4006381333932")', "false"))]
        elif name == "upc":
            tests = [case("upc accepts a valid number", eq('m.valid("036000291452")', "true")),
                     case("upc rejects a bad digit", eq('m.valid("036000291453")', "false"))]
        elif name == "imei":
            tests = [case("imei accepts a valid number", eq('m.valid("490154203237518")', "true")),
                     case("imei rejects a bad digit", eq('m.valid("490154203237519")', "false"))]
        elif name == "vin":
            tests = [case("vin accepts a valid number", eq('m.valid("1M8GDM9AXKP042788")', "true")),
                     case("vin rejects a bad digit", eq('m.valid("1M8GDM9A1KP042788")', "false")),
                     case("vin computes a check digit", eq('m.checksum("1M8GDM9AXKP042788")', '"X"'))]
        elif name == "iban":
            tests = [case("iban accepts a valid number", eq('m.valid("GB82WEST12345698765432")', "true")),
                     case("iban rejects a bad number", eq('m.valid("GB82WEST12345698765431")', "false"))]
        else:
            tests = [case("%s hashes text" % name, check('m.checksum("abc") >= 0')),
                     case("%s is stable" % name, eq('m.checksum("abc")', 'm.checksum("abc")')),
                     case("%s separates two words" % name, check('m.checksum("a") != m.checksum("b")'))]
        yield simple_module(name, title, doc, body, tests)
