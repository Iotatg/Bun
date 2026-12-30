"""pano:kit reference data: media types, HTTP status, UTC offsets, Unicode blocks."""
from common import Module, case, eq, check

G = 'import "pano:kit/core/guard" as g\n\n'

MIME = [
    ("txt", "text/plain", False), ("html", "text/html", False), ("css", "text/css", False),
    ("js", "text/javascript", False), ("mjs", "text/javascript", False), ("json", "application/json", False),
    ("xml", "application/xml", False), ("csv", "text/csv", False), ("md", "text/markdown", False),
    ("yaml", "application/yaml", False), ("toml", "application/toml", False), ("svg", "image/svg+xml", False),
    ("png", "image/png", True), ("jpg", "image/jpeg", True), ("jpeg", "image/jpeg", True),
    ("gif", "image/gif", True), ("webp", "image/webp", True), ("ico", "image/x-icon", True),
    ("bmp", "image/bmp", True), ("tif", "image/tiff", True), ("avif", "image/avif", True),
    ("mp3", "audio/mpeg", True), ("wav", "audio/wav", True), ("ogg", "audio/ogg", True),
    ("flac", "audio/flac", True), ("m4a", "audio/mp4", True), ("aac", "audio/aac", True),
    ("mp4", "video/mp4", True), ("webm", "video/webm", True), ("mov", "video/quicktime", True),
    ("avi", "video/x-msvideo", True), ("mkv", "video/x-matroska", True), ("pdf", "application/pdf", True),
    ("zip", "application/zip", True), ("gz", "application/gzip", True), ("tar", "application/x-tar", True),
    ("bz2", "application/x-bzip2", True), ("xz", "application/x-xz", True),
    ("7z", "application/x-7z-compressed", True), ("rar", "application/vnd.rar", True),
    ("woff", "font/woff", True), ("woff2", "font/woff2", True), ("ttf", "font/ttf", True),
    ("otf", "font/otf", True), ("wasm", "application/wasm", True), ("bin", "application/octet-stream", True),
    ("doc", "application/msword", True), ("xls", "application/vnd.ms-excel", True),
    ("ppt", "application/vnd.ms-powerpoint", True), ("rtf", "application/rtf", False),
]

STATUS = [
    (100, "Continue"), (101, "Switching Protocols"), (102, "Processing"), (103, "Early Hints"),
    (200, "OK"), (201, "Created"), (202, "Accepted"), (203, "Non-Authoritative Information"),
    (204, "No Content"), (205, "Reset Content"), (206, "Partial Content"), (207, "Multi-Status"),
    (208, "Already Reported"), (226, "IM Used"),
    (300, "Multiple Choices"), (301, "Moved Permanently"), (302, "Found"), (303, "See Other"),
    (304, "Not Modified"), (307, "Temporary Redirect"), (308, "Permanent Redirect"),
    (400, "Bad Request"), (401, "Unauthorized"), (402, "Payment Required"), (403, "Forbidden"),
    (404, "Not Found"), (405, "Method Not Allowed"), (406, "Not Acceptable"),
    (407, "Proxy Authentication Required"), (408, "Request Timeout"), (409, "Conflict"),
    (410, "Gone"), (411, "Length Required"), (412, "Precondition Failed"),
    (413, "Content Too Large"), (414, "URI Too Long"), (415, "Unsupported Media Type"),
    (416, "Range Not Satisfiable"), (417, "Expectation Failed"), (418, "I'm a teapot"),
    (421, "Misdirected Request"), (422, "Unprocessable Content"), (423, "Locked"),
    (424, "Failed Dependency"), (425, "Too Early"), (426, "Upgrade Required"),
    (428, "Precondition Required"), (429, "Too Many Requests"), (431, "Request Header Fields Too Large"),
    (451, "Unavailable For Legal Reasons"),
    (500, "Internal Server Error"), (501, "Not Implemented"), (502, "Bad Gateway"),
    (503, "Service Unavailable"), (504, "Gateway Timeout"), (505, "HTTP Version Not Supported"),
    (506, "Variant Also Negotiates"), (507, "Insufficient Storage"), (508, "Loop Detected"),
    (510, "Not Extended"), (511, "Network Authentication Required"),
]

ZONES = [
    ("utc_minus_12", -720, "UTC-12:00"), ("utc_minus_11", -660, "UTC-11:00"),
    ("utc_minus_10", -600, "UTC-10:00"), ("utc_minus_9_30", -570, "UTC-09:30"),
    ("utc_minus_9", -540, "UTC-09:00"), ("utc_minus_8", -480, "UTC-08:00"),
    ("utc_minus_7", -420, "UTC-07:00"), ("utc_minus_6", -360, "UTC-06:00"),
    ("utc_minus_5", -300, "UTC-05:00"), ("utc_minus_4", -240, "UTC-04:00"),
    ("utc_minus_3_30", -210, "UTC-03:30"), ("utc_minus_3", -180, "UTC-03:00"),
    ("utc_minus_2", -120, "UTC-02:00"), ("utc_minus_1", -60, "UTC-01:00"),
    ("utc", 0, "UTC±00:00"),
    ("utc_plus_1", 60, "UTC+01:00"), ("utc_plus_2", 120, "UTC+02:00"),
    ("utc_plus_3", 180, "UTC+03:00"), ("utc_plus_3_30", 210, "UTC+03:30"),
    ("utc_plus_4", 240, "UTC+04:00"), ("utc_plus_4_30", 270, "UTC+04:30"),
    ("utc_plus_5", 300, "UTC+05:00"), ("utc_plus_5_30", 330, "UTC+05:30"),
    ("utc_plus_5_45", 345, "UTC+05:45"), ("utc_plus_6", 360, "UTC+06:00"),
    ("utc_plus_6_30", 390, "UTC+06:30"), ("utc_plus_7", 420, "UTC+07:00"),
    ("utc_plus_8", 480, "UTC+08:00"), ("utc_plus_8_45", 525, "UTC+08:45"),
    ("utc_plus_9", 540, "UTC+09:00"), ("utc_plus_9_30", 570, "UTC+09:30"),
    ("utc_plus_10", 600, "UTC+10:00"), ("utc_plus_10_30", 630, "UTC+10:30"),
    ("utc_plus_11", 660, "UTC+11:00"), ("utc_plus_12", 720, "UTC+12:00"),
    ("utc_plus_12_45", 765, "UTC+12:45"), ("utc_plus_13", 780, "UTC+13:00"),
    ("utc_plus_14", 840, "UTC+14:00"),
]

BLOCKS = [
    ("basic_latin", "Basic Latin", 0x0000, 0x007F),
    ("latin_1_supplement", "Latin-1 Supplement", 0x0080, 0x00FF),
    ("latin_extended_a", "Latin Extended-A", 0x0100, 0x017F),
    ("latin_extended_b", "Latin Extended-B", 0x0180, 0x024F),
    ("ipa_extensions", "IPA Extensions", 0x0250, 0x02AF),
    ("spacing_modifier_letters", "Spacing Modifier Letters", 0x02B0, 0x02FF),
    ("combining_diacritical_marks", "Combining Diacritical Marks", 0x0300, 0x036F),
    ("greek_and_coptic", "Greek and Coptic", 0x0370, 0x03FF),
    ("cyrillic", "Cyrillic", 0x0400, 0x04FF),
    ("cyrillic_supplement", "Cyrillic Supplement", 0x0500, 0x052F),
    ("armenian", "Armenian", 0x0530, 0x058F),
    ("hebrew", "Hebrew", 0x0590, 0x05FF),
    ("arabic", "Arabic", 0x0600, 0x06FF),
    ("syriac", "Syriac", 0x0700, 0x074F),
    ("arabic_supplement", "Arabic Supplement", 0x0750, 0x077F),
    ("thaana", "Thaana", 0x0780, 0x07BF),
    ("nko", "NKo", 0x07C0, 0x07FF),
    ("samaritan", "Samaritan", 0x0800, 0x083F),
    ("devanagari", "Devanagari", 0x0900, 0x097F),
    ("bengali", "Bengali", 0x0980, 0x09FF),
    ("gurmukhi", "Gurmukhi", 0x0A00, 0x0A7F),
    ("gujarati", "Gujarati", 0x0A80, 0x0AFF),
    ("oriya", "Oriya", 0x0B00, 0x0B7F),
    ("tamil", "Tamil", 0x0B80, 0x0BFF),
    ("telugu", "Telugu", 0x0C00, 0x0C7F),
    ("kannada", "Kannada", 0x0C80, 0x0CFF),
    ("malayalam", "Malayalam", 0x0D00, 0x0D7F),
    ("thai", "Thai", 0x0E00, 0x0E7F),
    ("lao", "Lao", 0x0E80, 0x0EFF),
    ("tibetan", "Tibetan", 0x0F00, 0x0FFF),
]


def mime_module(ext, mime, binary):
    path = "mime/" + ext
    body = '''export let extension = "%s"
export let type = "%s"
export let binary = %s

export fn matches(path) {
    let text = str(path).lower()
    return text.ends_with("." + extension)
}

export fn is_text() {
    return not binary
}

export fn describe() {
    return "." + extension + " is " + type
}
''' % (ext, mime, "true" if binary else "false")
    tests = [
        case("%s carries its type" % ext, eq("m.type", '"%s"' % mime)),
        case("%s matches a path" % ext, check('m.matches("file.%s")' % ext)),
        case("%s rejects another path" % ext, eq('m.matches("file.zzz")', "false")),
        case("%s knows whether it is text" % ext, eq("m.is_text()", "false" if binary else "true")),
    ]
    return Module(path=path, summary="the %s media type" % ext,
                  doc="""One extension and the media type it maps to, plus whether the
bytes are text. `matches` looks only at the final suffix, case-insensitively.""",
                  code=G + body, tests=tests)


def status_module(code, reason):
    path = "http/status/%d" % code
    klass = int(code / 100)
    body = '''export let code = %d
export let reason = "%s"
export let klass = %d

export fn is_success() {
    return code >= 200 and code < 300
}

export fn is_redirect() {
    return code >= 300 and code < 400
}

export fn is_error() {
    return code >= 400
}

export fn describe() {
    return str(code) + " " + reason
}
''' % (code, reason.replace('"', '\\"'), klass)
    tests = [
        case("%d carries its reason" % code, eq("m.reason", '"%s"' % reason.replace('"', '\\"'))),
        case("%d is in class %d" % (code, klass), eq("m.klass", str(klass))),
        case("%d knows success" % code, eq("m.is_success()", "true" if 200 <= code < 300 else "false")),
        case("%d knows errors" % code, eq("m.is_error()", "true" if code >= 400 else "false")),
        case("%d describes itself" % code, check('m.describe().starts_with("%d ")' % code)),
    ]
    return Module(path=path, summary="HTTP %d %s" % (code, reason),
                  doc="""One HTTP status: the code, the reason phrase, the class (the first
digit) and the three questions a handler asks about it.""",
                  code=G + body, tests=tests)


def zone_module(name, minutes, label):
    path = "timezones/" + name
    body = '''export let label = "%s"
export let offset_minutes = %d

export fn offset_hours() {
    return offset_minutes / 60.0
}

export fn apply(minutes) {
    g.need_number("timezones", "minutes", minutes)
    return minutes + offset_minutes
}

export fn describe() {
    return label
}
''' % (label, minutes)
    tests = [
        case("%s has its offset" % name, eq("m.offset_minutes", str(minutes))),
        case("%s applies its offset" % name, "t.near(m.apply(0), %d, 1e-9)" % minutes),
        case("%s has hours" % name, "t.near(m.offset_hours(), %r, 1e-9)" % (minutes / 60.0)),
        case("%s describes itself" % name, eq("m.describe()", '"%s"' % label)),
    ]
    return Module(path=path, summary="the fixed offset %s" % label,
                  doc="""A fixed offset from UTC, in minutes. This is not a time zone with
daylight saving; it is the arithmetic part, which is the part a program
can do without a database.""",
                  code=G + body, tests=tests)


def block_module(slug, name, start, end):
    path = "unicode/blocks/" + slug
    body = '''export let name = "%s"
export let start = %d
export let end = %d

export fn contains(codepoint) {
    g.need_int("unicode", "codepoint", codepoint)
    return codepoint >= start and codepoint <= end
}

export fn size() {
    return end - start + 1
}

fn hex4(value) {
    let digits = "0123456789ABCDEF"
    var out = ""
    var v = value
    while v > 0 {
        out = digits[v %% 16] + out
        v = int(v / 16)
    }
    while len(out) < 4 { out = "0" + out }
    return out
}

export fn describe() {
    return name + " U+" + hex4(start) + "..U+" + hex4(end)
}
''' % (name, start, end)
    tests = [
        case("%s contains its first point" % name, eq("m.contains(%d)" % start, "true")),
        case("%s contains its last point" % name, eq("m.contains(%d)" % end, "true")),
        case("%s rejects the point after" % name, eq("m.contains(%d)" % (end + 1), "false")),
        case("%s counts its points" % name, eq("m.size()", str(end - start + 1))),
        case("%s describes its range" % name, check('m.describe().contains("%04X")' % start)),
    ]
    return Module(path=path, summary="the Unicode block %s" % name,
                  doc="""One Unicode block: its name and its inclusive code point range.
`contains` is the whole test a tokenizer needs to ask which script a
character belongs to.""",
                  code=G + body, tests=tests)


def modules():
    for entry in MIME:
        yield mime_module(*entry)
    for entry in STATUS:
        yield status_module(*entry)
    for entry in ZONES:
        yield zone_module(*entry)
    for entry in BLOCKS:
        yield block_module(*entry)
