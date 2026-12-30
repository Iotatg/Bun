"""pano:kit reference data: colours, languages and currencies."""
from common import Module, case, eq, check

G = 'import "pano:kit/core/guard" as g\n\n'

COLORS = """aliceblue F0F8FF antiquewhite FAEBD7 aqua 00FFFF aquamarine 7FFFD4 azure F0FFFF
beige F5F5DC bisque FFE4C4 black 000000 blanchedalmond FFEBCD blue 0000FF
blueviolet 8A2BE2 brown A52A2A burlywood DEB887 cadetblue 5F9EA0 chartreuse 7FFF00
chocolate D2691E coral FF7F50 cornflowerblue 6495ED cornsilk FFF8DC crimson DC143C
cyan 00FFFF darkblue 00008B darkcyan 008B8B darkgoldenrod B8860B darkgray A9A9A9
darkgreen 006400 darkkhaki BDB76B darkmagenta 8B008B darkolivegreen 556B2F
darkorange FF8C00 darkorchid 9932CC darkred 8B0000 darksalmon E9967A
darkseagreen 8FBC8F darkslateblue 483D8B darkslategray 2F4F4F darkturquoise 00CED1
darkviolet 9400D3 deeppink FF1493 deepskyblue 00BFFF dimgray 696969 dodgerblue 1E90FF
firebrick B22222 floralwhite FFFAF0 forestgreen 228B22 fuchsia FF00FF gainsboro DCDCDC
ghostwhite F8F8FF gold FFD700 goldenrod DAA520 gray 808080 green 008000
greenyellow ADFF2F honeydew F0FFF0 hotpink FF69B4 indianred CD5C5C indigo 4B0082
ivory FFFFF0 khaki F0E68C"""

LANGUAGES = [
    ("en", "English", "English", False), ("hi", "Hindi", "हिन्दी", False),
    ("bn", "Bengali", "বাংলা", False), ("ta", "Tamil", "தமிழ்", False),
    ("te", "Telugu", "తెలుగు", False), ("mr", "Marathi", "मराठी", False),
    ("gu", "Gujarati", "ગુજરાતી", False), ("kn", "Kannada", "ಕನ್ನಡ", False),
    ("ml", "Malayalam", "മലയാളം", False), ("pa", "Punjabi", "ਪੰਜਾਬੀ", False),
    ("ur", "Urdu", "اردو", True), ("ar", "Arabic", "العربية", True),
    ("fa", "Persian", "فارسی", True), ("he", "Hebrew", "עברית", True),
    ("ru", "Russian", "Русский", False), ("uk", "Ukrainian", "Українська", False),
    ("pl", "Polish", "Polski", False), ("cs", "Czech", "Čeština", False),
    ("sk", "Slovak", "Slovenčina", False), ("hu", "Hungarian", "Magyar", False),
    ("ro", "Romanian", "Română", False), ("bg", "Bulgarian", "Български", False),
    ("sr", "Serbian", "Српски", False), ("hr", "Croatian", "Hrvatski", False),
    ("sl", "Slovenian", "Slovenščina", False), ("de", "German", "Deutsch", False),
    ("nl", "Dutch", "Nederlands", False), ("sv", "Swedish", "Svenska", False),
    ("no", "Norwegian", "Norsk", False), ("da", "Danish", "Dansk", False),
    ("fi", "Finnish", "Suomi", False), ("is", "Icelandic", "Íslenska", False),
    ("et", "Estonian", "Eesti", False), ("lv", "Latvian", "Latviešu", False),
    ("lt", "Lithuanian", "Lietuvių", False), ("fr", "French", "Français", False),
    ("es", "Spanish", "Español", False), ("pt", "Portuguese", "Português", False),
    ("it", "Italian", "Italiano", False), ("ca", "Catalan", "Català", False),
    ("gl", "Galician", "Galego", False), ("el", "Greek", "Ελληνικά", False),
    ("tr", "Turkish", "Türkçe", False), ("az", "Azerbaijani", "Azərbaycan", False),
    ("kk", "Kazakh", "Қазақ", False), ("uz", "Uzbek", "Oʻzbek", False),
    ("th", "Thai", "ไทย", False), ("vi", "Vietnamese", "Tiếng Việt", False),
    ("id", "Indonesian", "Bahasa Indonesia", False), ("ms", "Malay", "Bahasa Melayu", False),
    ("zh", "Chinese", "中文", False), ("ja", "Japanese", "日本語", False),
    ("ko", "Korean", "한국어", False), ("sw", "Swahili", "Kiswahili", False),
    ("am", "Amharic", "አማርኛ", False), ("yo", "Yoruba", "Yorùbá", False),
    ("ig", "Igbo", "Igbo", False), ("ha", "Hausa", "Hausa", False),
    ("zu", "Zulu", "isiZulu", False),
]

CURRENCIES = [
    ("USD", "United States dollar", "$", 2), ("EUR", "Euro", "€", 2),
    ("GBP", "Pound sterling", "£", 2), ("JPY", "Japanese yen", "¥", 0),
    ("CNY", "Chinese yuan", "¥", 2), ("INR", "Indian rupee", "₹", 2),
    ("RUB", "Russian ruble", "₽", 2), ("KRW", "South Korean won", "₩", 0),
    ("BRL", "Brazilian real", "R$", 2), ("AUD", "Australian dollar", "A$", 2),
    ("CAD", "Canadian dollar", "C$", 2), ("CHF", "Swiss franc", "CHF", 2),
    ("SEK", "Swedish krona", "kr", 2), ("NOK", "Norwegian krone", "kr", 2),
    ("DKK", "Danish krone", "kr", 2), ("PLN", "Polish zloty", "zł", 2),
    ("CZK", "Czech koruna", "Kč", 2), ("HUF", "Hungarian forint", "Ft", 2),
    ("RON", "Romanian leu", "lei", 2), ("BGN", "Bulgarian lev", "лв", 2),
    ("TRY", "Turkish lira", "₺", 2), ("UAH", "Ukrainian hryvnia", "₴", 2),
    ("ILS", "Israeli new shekel", "₪", 2), ("SAR", "Saudi riyal", "ر.س", 2),
    ("AED", "UAE dirham", "د.إ", 2), ("QAR", "Qatari riyal", "ر.ق", 2),
    ("KWD", "Kuwaiti dinar", "د.ك", 3), ("BHD", "Bahraini dinar", ".د.ب", 3),
    ("OMR", "Omani rial", "ر.ع.", 3), ("JOD", "Jordanian dinar", "د.ا", 3),
    ("EGP", "Egyptian pound", "E£", 2), ("ZAR", "South African rand", "R", 2),
    ("NGN", "Nigerian naira", "₦", 2), ("KES", "Kenyan shilling", "KSh", 2),
    ("GHS", "Ghanaian cedi", "₵", 2), ("MAD", "Moroccan dirham", "د.م.", 2),
    ("TND", "Tunisian dinar", "د.ت", 3), ("DZD", "Algerian dinar", "د.ج", 2),
    ("PKR", "Pakistani rupee", "₨", 2), ("BDT", "Bangladeshi taka", "৳", 2),
    ("LKR", "Sri Lankan rupee", "Rs", 2), ("NPR", "Nepalese rupee", "₨", 2),
    ("THB", "Thai baht", "฿", 2), ("VND", "Vietnamese dong", "₫", 0),
    ("IDR", "Indonesian rupiah", "Rp", 2), ("MYR", "Malaysian ringgit", "RM", 2),
    ("SGD", "Singapore dollar", "S$", 2), ("PHP", "Philippine peso", "₱", 2),
    ("MXN", "Mexican peso", "MX$", 2), ("ARS", "Argentine peso", "$", 2),
    ("CLP", "Chilean peso", "$", 0), ("COP", "Colombian peso", "$", 2),
    ("PEN", "Peruvian sol", "S/", 2),
]


def color_module(name, hexcode):
    path = "colors/" + name
    body = '''export let name = "%s"
export let hex = "%s"

export fn rgb() {
    var out = []
    var i = 0
    while i < 6 {
        out.push(hex_at(i) * 16 + hex_at(i + 1))
        i = i + 2
    }
    return out
}

fn hex_at(at) {
    let ch = hex[at]
    if ch >= "0" and ch <= "9" { return ord(ch) - 48 }
    if ch >= "a" and ch <= "f" { return ord(ch) - 87 }
    if ch >= "A" and ch <= "F" { return ord(ch) - 55 }
    g.fail("colors", "not a hex digit: " + ch)
}

export fn css() {
    return "#" + hex.lower()
}

export fn luminance() {
    let parts = rgb()
    return (0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]) / 255.0
}

export fn is_dark() {
    return luminance() < 0.5
}
''' % (name, hexcode)
    r = int(hexcode[0:2], 16)
    gg = int(hexcode[2:4], 16)
    b = int(hexcode[4:6], 16)
    lum = (0.2126 * r + 0.7152 * gg + 0.0722 * b) / 255.0
    tests = [
        case("%s keeps its hex" % name, eq("m.hex", '"%s"' % hexcode)),
        case("%s splits into rgb" % name, eq("m.rgb()", "[%d, %d, %d]" % (r, gg, b))),
        case("%s writes css" % name, eq("m.css()", '"#%s"' % hexcode.lower())),
        case("%s has a luminance" % name, "t.near(m.luminance(), %r, 1e-6)" % lum),
        case("%s knows whether it is dark" % name, eq("m.is_dark()", "true" if lum < 0.5 else "false")),
    ]
    return Module(path=path, summary="the colour %s (%s)" % (name, hexcode),
                  doc="""A named colour: its six-digit hex, its three channels, its CSS
spelling and its relative luminance. The luminance is the sRGB weighting
(0.2126 red, 0.7152 green, 0.0722 blue) scaled to 0..1.""",
                  code=G + body, tests=tests)


def language_module(code, name, native, rtl):
    path = "languages/" + code
    body = '''export let code = "%s"
export let name = "%s"
export let native_name = "%s"
export let right_to_left = %s

export fn matches(value) {
    let text = str(value).lower()
    return text == code or text == name.lower()
}

export fn is_rtl() {
    return right_to_left
}

export fn describe() {
    return name + " (" + code + ") — " + native_name
}
''' % (code, name, native, "true" if rtl else "false")
    tests = [
        case("%s has its code" % name, eq("m.code", '"%s"' % code)),
        case("%s knows its native name" % name, eq("m.native_name", '"%s"' % native)),
        case("%s matches its code" % name, check('m.matches("%s")' % code.upper())),
        case("%s has a direction" % name, eq("m.is_rtl()", "true" if rtl else "false")),
        case("%s describes itself" % name, check('m.describe().contains("%s")' % name)),
    ]
    return Module(path=path, summary="%s (%s)" % (name, code),
                  doc="""One language: its ISO 639-1 code, its English name, the name its
speakers use, and whether it is written right to left.""",
                  code=G + body, tests=tests)


def currency_module(code, name, symbol, decimals):
    path = "currencies/" + code.lower()
    body = '''export let code = "%s"
export let name = "%s"
export let symbol = "%s"
export let decimals = %d

fn scale_of() {
    var out = 1
    var i = 0
    while i < decimals { out = out * 10; i = i + 1 }
    return out
}

export fn format(amount) {
    g.need_number("currencies", "amount", amount)
    let scale = scale_of()
    var units = int(amount * scale + 0.5)
    var sign = ""
    if units < 0 { sign = "-"; units = 0 - units }
    let whole = units / scale
    let part = units %% scale
    if decimals == 0 { return sign + symbol + str(whole) }
    var frac = str(part)
    while len(frac) < decimals { frac = "0" + frac }
    return sign + symbol + str(whole) + "." + frac
}

export fn describe() {
    return code + " — " + name + " (" + symbol + ")"
}
''' % (code, name, symbol, decimals)
    if decimals == 2:
        sample = 'm.format(1234.5)'
        expected = '"%s1234.50"' % symbol
    elif decimals == 0:
        sample = 'm.format(1234.5)'
        expected = '"%s1235"' % symbol
    else:
        sample = 'm.format(1.2345)'
        expected = '"%s1.235"' % symbol
    tests = [
        case("%s has its code" % code, eq("m.code", '"%s"' % code)),
        case("%s formats an amount" % code, eq(sample, expected)),
        case("%s knows its decimals" % code, eq("m.decimals", str(decimals))),
        case("%s describes itself" % code, check('m.describe().contains("%s")' % code)),
    ]
    return Module(path=path, summary="%s (%s)" % (name, code),
                  doc="""One currency: ISO code, English name, symbol and the number of
fraction digits. `format` rounds half up and keeps the trailing zeros, so
an amount reads the way a price does.""",
                  code=G + body, tests=tests)


def modules():
    parts = COLORS.split()
    for i in range(0, len(parts), 2):
        yield color_module(parts[i], parts[i + 1].upper())
    for entry in LANGUAGES:
        yield language_module(*entry)
    for entry in CURRENCIES:
        yield currency_module(*entry)
