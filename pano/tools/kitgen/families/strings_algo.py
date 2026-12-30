"""pano:kit/algo/string and pano:kit/crypto/hash."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'

STRINGS = {
"kmp": ("Knuth-Morris-Pratt search",
"""The pattern is compiled into a table of proper prefixes that are also
suffixes; a mismatch then moves the pattern by what the table allows
instead of by one. The text is read once.""",
'''fn table(pattern) {
    var out = [0]
    var length = 0
    var i = 1
    while i < len(pattern) {
        if pattern[i] == pattern[length] {
            length = length + 1
            out.push(length)
            i = i + 1
        } else if length > 0 {
            length = out[length - 1]
        } else {
            out.push(0)
            i = i + 1
        }
    }
    return out
}

export fn find(text, pattern) {
    let src = str(text)
    let part = str(pattern)
    if len(part) == 0 { return 0 }
    let lps = table(part)
    var i = 0
    var j = 0
    while i < len(src) {
        if src[i] == part[j] {
            i = i + 1
            j = j + 1
            if j == len(part) { return i - j }
        } else if j > 0 {
            j = lps[j - 1]
        } else {
            i = i + 1
        }
    }
    return -1
}

export fn find_all(text, pattern) {
    let src = str(text)
    let part = str(pattern)
    var out = []
    if len(part) == 0 { return out }
    var start = 0
    while start <= len(src) - len(part) {
        let at = find(src.slice(start, len(src)), part)
        if at < 0 { return out }
        out.push(start + at)
        start = start + at + 1
    }
    return out
}
''', [case("kmp finds a pattern", eq('m.find("ababaca", "aca")', "4")),
      case("kmp reports a miss", eq('m.find("abc", "d")', "-1")),
      case("kmp finds every occurrence", eq('m.find_all("aaaa", "aa")', "[0, 1, 2]")),
      case("kmp finds the empty pattern at zero", eq('m.find("abc", "")', "0"))]),

"boyer_moore": ("Boyer-Moore-Horspool search",
"""The pattern is compared from its end, and the bad-character table says how
far the window can jump when the character under it does not match. On
ordinary text the window moves more than one character most of the time.""",
'''fn bad_table(pattern) {
    var out = {}
    var i = 0
    while i < len(pattern) - 1 {
        out.set(pattern[i], len(pattern) - 1 - i)
        i = i + 1
    }
    return out
}

export fn find(text, pattern) {
    let src = str(text)
    let part = str(pattern)
    let n = len(part)
    if n == 0 { return 0 }
    if n > len(src) { return -1 }
    let table = bad_table(part)
    var at = 0
    while at <= len(src) - n {
        var j = n - 1
        while j >= 0 and src[at + j] == part[j] { j = j - 1 }
        if j < 0 { return at }
        var shift = n
        if table.has(src[at + n - 1]) { shift = table.get(src[at + n - 1]) }
        if shift < 1 { shift = 1 }
        at = at + shift
    }
    return -1
}
''', [case("boyer_moore finds a pattern", eq('m.find("hello world", "world")', "6")),
      case("boyer_moore reports a miss", eq('m.find("hello", "xyz")', "-1")),
      case("boyer_moore finds a one-letter pattern", eq('m.find("abc", "b")', "1"))]),

"rabin_karp": ("Rabin-Karp rolling hash",
"""A window hash is updated by removing the leaving character and adding the
entering one, so each position costs one multiplication instead of a
comparison of the whole pattern.""",
'''fn code(ch) {
    return ord(ch)
}

export fn find_all(text, pattern) {
    let src = str(text)
    let part = str(pattern)
    var out = []
    let n = len(part)
    if n == 0 or n > len(src) { return out }
    let base = 257
    let mod = 2147483647
    var power = 1
    var i = 0
    while i < n - 1 { power = (power * base) % mod; i = i + 1 }
    var target = 0
    var window = 0
    i = 0
    while i < n {
        target = (target * base + code(part[i])) % mod
        window = (window * base + code(src[i])) % mod
        i = i + 1
    }
    var at = 0
    while at <= len(src) - n {
        if window == target {
            if src.slice(at, at + n) == part { out.push(at) }
        }
        if at + n < len(src) {
            window = (window - code(src[at]) * power) % mod
            if window < 0 { window = window + mod }
            window = (window * base + code(src[at + n])) % mod
        }
        at = at + 1
    }
    return out
}
''', [case("rabin_karp finds every match", eq('m.find_all("abababa", "aba")', "[0, 2, 4]")),
      case("rabin_karp reports no match", eq('m.find_all("abc", "zz")', "[]")),
      case("rabin_karp handles a whole-string pattern", eq('m.find_all("abc", "abc")', "[0]"))]),

"z_algorithm": ("the Z array",
"""`z[i]` is the length of the longest substring that starts at `i` and is
also a prefix of the string. The array answers prefix questions about a
text in linear time.""",
'''export fn z_array(text) {
    let src = str(text)
    let n = len(src)
    var z = []
    var i = 0
    while i < n { z.push(0); i = i + 1 }
    if n == 0 { return z }
    z[0] = n
    var left = 0
    var right = 0
    i = 1
    while i < n {
        if i <= right { z[i] = right - i + 1; if z[i] > z[i - left] { z[i] = z[i - left] } }
        while i + z[i] < n and src[z[i]] == src[i + z[i]] { z[i] = z[i] + 1 }
        if i + z[i] - 1 > right { left = i; right = i + z[i] - 1 }
        i = i + 1
    }
    return z
}

export fn count_prefix_matches(text) {
    let z = z_array(text)
    var total = 0
    var i = 1
    while i < len(z) {
        if z[i] > 0 { total = total + 1 }
        i = i + 1
    }
    return total
}
''', [case("z_array marks the whole string", eq('m.z_array("aaa")[0]', "3")),
      case("z_array finds a repeated prefix", eq('m.z_array("abab")[2]', "2")),
      case("z_array is zero on a fresh start", eq('m.z_array("abcd")[1]', "0")),
      case("z_array counts prefix matches", eq('m.count_prefix_matches("aaaa")', "3"))]),

"manacher": ("longest palindromic substring",
"""Every palindrome is grown from its centre, and the mirror of the current
rightmost palindrome tells each centre how much it can skip. Linear time,
odd and even centres handled by the same pass.""",
'''export fn longest(text) {
    let src = str(text)
    if len(src) == 0 { return "" }
    var padded = "#"
    var i = 0
    while i < len(src) { padded = padded + src[i] + "#"; i = i + 1 }
    let n = len(padded)
    var radius = []
    i = 0
    while i < n { radius.push(0); i = i + 1 }
    var centre = 0
    var right = 0
    var best = 0
    var best_at = 0
    i = 0
    while i < n {
        if i < right { radius[i] = right - i; if radius[2 * centre - i] < radius[i] { radius[i] = radius[2 * centre - i] } }
        while i - radius[i] - 1 >= 0 and i + radius[i] + 1 < n and padded[i - radius[i] - 1] == padded[i + radius[i] + 1] {
            radius[i] = radius[i] + 1
        }
        if i + radius[i] > right { centre = i; right = i + radius[i] }
        if best < radius[i] { best = radius[i]; best_at = i }
        i = i + 1
    }
    let start = int((best_at - best) / 2)
    return src.slice(start, start + best)
}
''', [case("manacher finds an odd palindrome", eq('m.longest("babad")', '"bab"')),
      case("manacher finds an even palindrome", eq('m.longest("cbbd")', '"bb"')),
      case("manacher handles one letter", eq('m.longest("a")', '"a"')),
      case("manacher handles empty text", eq('m.longest("")', '""'))]),

"lcs": ("longest common subsequence",
"""A table of prefix lengths: if the two characters agree the answer grows
by one from the diagonal, otherwise it is the better of the two neighbours.
`of` reads the subsequence back out of the table.""",
'''fn table(left, right) {
    var rows = []
    var i = 0
    while i <= len(left) {
        var row = []
        var j = 0
        while j <= len(right) { row.push(0); j = j + 1 }
        rows.push(row)
        i = i + 1
    }
    i = 1
    while i <= len(left) {
        var j = 1
        while j <= len(right) {
            if left[i - 1] == right[j - 1] {
                rows[i][j] = rows[i - 1][j - 1] + 1
            } else if rows[i - 1][j] < rows[i][j - 1] {
                rows[i][j] = rows[i][j - 1]
            } else {
                rows[i][j] = rows[i - 1][j]
            }
            j = j + 1
        }
        i = i + 1
    }
    return rows
}

export fn length(left, right) {
    let rows = table(str(left), str(right))
    return rows[len(left)][len(right)]
}

export fn of(left, right) {
    let a = str(left)
    let b = str(right)
    let rows = table(a, b)
    var out = ""
    var i = len(a)
    var j = len(b)
    while i > 0 and j > 0 {
        if a[i - 1] == b[j - 1] {
            out = a[i - 1] + out
            i = i - 1
            j = j - 1
        } else if rows[i - 1][j] < rows[i][j - 1] {
            j = j - 1
        } else {
            i = i - 1
        }
    }
    return out
}
''', [case("lcs counts a subsequence", eq('m.length("abcde", "ace")', "3")),
      case("lcs reads the subsequence", eq('m.of("abcde", "ace")', '"ace"')),
      case("lcs of strangers is empty", eq('m.of("abc", "xyz")', '""'))]),

"lcsubstring": ("longest common substring",
"""The longest run that appears in both strings, not the longest subsequence:
the table is reset to zero whenever the characters disagree.""",
'''export fn length(left, right) {
    let a = str(left)
    let b = str(right)
    var best = 0
    var end = 0
    var prev = []
    var j = 0
    while j <= len(b) { prev.push(0); j = j + 1 }
    var i = 1
    while i <= len(a) {
        var row = [0]
        j = 1
        while j <= len(b) {
            if a[i - 1] == b[j - 1] {
                row.push(prev[j - 1] + 1)
                if best < row[j] { best = row[j]; end = i }
            } else {
                row.push(0)
            }
            j = j + 1
        }
        prev = row
        i = i + 1
    }
    return best
}

export fn of(left, right) {
    let a = str(left)
    let b = str(right)
    var best = 0
    var end = 0
    var prev = []
    var j = 0
    while j <= len(b) { prev.push(0); j = j + 1 }
    var i = 1
    while i <= len(a) {
        var row = [0]
        j = 1
        while j <= len(b) {
            if a[i - 1] == b[j - 1] {
                row.push(prev[j - 1] + 1)
                if best < row[j] { best = row[j]; end = i }
            } else {
                row.push(0)
            }
            j = j + 1
        }
        prev = row
        i = i + 1
    }
    return a.slice(end - best, end)
}
''', [case("lcsubstring counts a run", eq('m.length("abcdef", "zabcf")', "3")),
      case("lcsubstring reads the run", eq('m.of("abcdef", "zabcf")', '"abc"')),
      case("lcsubstring of strangers is empty", eq('m.of("abc", "xyz")', '""'))]),

"edit_distance": ("Levenshtein distance",
"""Insert, delete or substitute one character; each costs one. The table
holds the distance between every prefix pair, and the last cell is the
answer.""",
'''export fn distance(left, right) {
    let a = str(left)
    let b = str(right)
    var prev = []
    var j = 0
    while j <= len(b) { prev.push(j); j = j + 1 }
    var i = 1
    while i <= len(a) {
        var row = [i]
        j = 1
        while j <= len(b) {
            var cost = 1
            if a[i - 1] == b[j - 1] { cost = 0 }
            var best = prev[j] + 1
            if row[j - 1] + 1 < best { best = row[j - 1] + 1 }
            if prev[j - 1] + cost < best { best = prev[j - 1] + cost }
            row.push(best)
            j = j + 1
        }
        prev = row
        i = i + 1
    }
    return prev[len(b)]
}
''', [case("distance counts a substitution", eq('m.distance("kitten", "sitting")', "3")),
      case("distance of equal strings is zero", eq('m.distance("abc", "abc")', "0")),
      case("distance counts an insertion", eq('m.distance("abc", "abcd")', "1"))]),

"hamming": ("Hamming distance",
"""The number of positions at which two strings of the same length differ.
A length mismatch is refused, because the distance is not defined there.""",
'''export fn distance(left, right) {
    let a = str(left)
    let b = str(right)
    if len(a) != len(b) { g.fail("hamming", "the strings must have the same length") }
    var total = 0
    var i = 0
    while i < len(a) {
        if a[i] != b[i] { total = total + 1 }
        i = i + 1
    }
    return total
}
''', [case("hamming counts differences", eq('m.distance("karolin", "kathrin")', "3")),
      case("hamming of equal strings is zero", eq('m.distance("abc", "abc")', "0")),
      case("hamming refuses different lengths", raises('m.distance("a", "ab")'))]),

"jaro": ("Jaro similarity",
"""Two characters match when they are equal and at most half the length
apart; the score is the mean of the matching fraction in each string and
the fraction of transpositions.""",
'''export fn similarity(left, right) {
    let a = str(left)
    let b = str(right)
    if len(a) == 0 and len(b) == 0 { return 1.0 }
    if len(a) == 0 or len(b) == 0 { return 0.0 }
    let window = int(max([len(a), len(b)]) / 2) - 1
    if window < 0 { window = 0 }
    var a_match = []
    var b_match = []
    var i = 0
    while i < len(a) { a_match.push(false); i = i + 1 }
    i = 0
    while i < len(b) { b_match.push(false); i = i + 1 }
    var matches = 0
    i = 0
    while i < len(a) {
        var j = i - window
        if j < 0 { j = 0 }
        var stop = i + window
        if stop >= len(b) { stop = len(b) - 1 }
        while j <= stop {
            if not b_match[j] and a[i] == b[j] {
                a_match[i] = true
                b_match[j] = true
                matches = matches + 1
                j = stop + 1
            } else {
                j = j + 1
            }
        }
        i = i + 1
    }
    if matches == 0 { return 0.0 }
    var half = 0
    var k = 0
    i = 0
    while i < len(a) {
        if a_match[i] {
            while not b_match[k] { k = k + 1 }
            if a[i] != b[k] { half = half + 1 }
            k = k + 1
        }
        i = i + 1
    }
    let transpositions = half / 2.0
    let m = float(matches)
    return (m / len(a) + m / len(b) + (m - transpositions) / m) / 3.0
}
''', [case("jaro of equal strings is one", "t.near(m.similarity(\"abc\", \"abc\"), 1.0, 1e-9)"),
      case("jaro of strangers is zero", "t.near(m.similarity(\"abc\", \"xyz\"), 0.0, 1e-9)"),
      case("jaro scores a near match", "t.near(m.similarity(\"martha\", \"marhta\"), 0.9444444444444445, 1e-9)")]),

"jaro_winkler": ("Jaro-Winkler similarity",
"""Jaro with a bonus for a shared prefix, because names that start the same
way are usually the same name misspelled later.""",
'''export fn similarity(left, right) {
    let a = str(left)
    let b = str(right)
    if len(a) == 0 and len(b) == 0 { return 1.0 }
    if len(a) == 0 or len(b) == 0 { return 0.0 }
    let window = int(max([len(a), len(b)]) / 2) - 1
    if window < 0 { window = 0 }
    var a_match = []
    var b_match = []
    var i = 0
    while i < len(a) { a_match.push(false); i = i + 1 }
    i = 0
    while i < len(b) { b_match.push(false); i = i + 1 }
    var matches = 0
    i = 0
    while i < len(a) {
        var j = i - window
        if j < 0 { j = 0 }
        var stop = i + window
        if stop >= len(b) { stop = len(b) - 1 }
        while j <= stop {
            if not b_match[j] and a[i] == b[j] {
                a_match[i] = true
                b_match[j] = true
                matches = matches + 1
                j = stop + 1
            } else {
                j = j + 1
            }
        }
        i = i + 1
    }
    if matches == 0 { return 0.0 }
    var half = 0
    var k = 0
    i = 0
    while i < len(a) {
        if a_match[i] {
            while not b_match[k] { k = k + 1 }
            if a[i] != b[k] { half = half + 1 }
            k = k + 1
        }
        i = i + 1
    }
    let jaro = (float(matches) / len(a) + float(matches) / len(b) + (float(matches) - half / 2.0) / matches) / 3.0
    var prefix = 0
    while prefix < 4 and prefix < len(a) and prefix < len(b) and a[prefix] == b[prefix] { prefix = prefix + 1 }
    return jaro + prefix * 0.1 * (1.0 - jaro)
}
''', [case("jaro_winkler of equal strings is one", "t.near(m.similarity(\"abc\", \"abc\"), 1.0, 1e-9)"),
      case("jaro_winkler rewards a prefix", check('m.similarity("martha", "marhta") > 0.96')),
      case("jaro_winkler of strangers is zero", "t.near(m.similarity(\"abc\", \"xyz\"), 0.0, 1e-9)")]),

"soundex": ("American Soundex",
"""The first letter, then one digit per consonant group, then zeros to four
characters. Letters that sound alike share a digit, which is why the code
was used to file names by how they are said.""",
'''fn code_of(ch) {
    if ch == "b" or ch == "f" or ch == "p" or ch == "v" { return "1" }
    if ch == "c" or ch == "g" or ch == "j" or ch == "k" or ch == "q" or ch == "s" or ch == "x" or ch == "z" { return "2" }
    if ch == "d" or ch == "t" { return "3" }
    if ch == "l" { return "4" }
    if ch == "m" or ch == "n" { return "5" }
    if ch == "r" { return "6" }
    return ""
}

export fn encode(text) {
    let src = str(text).lower()
    var letters = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "a" and ch <= "z" { letters = letters + ch }
        i = i + 1
    }
    if len(letters) == 0 { return "" }
    var out = letters[0].upper()
    var last = code_of(letters[0])
    i = 1
    while i < len(letters) and len(out) < 4 {
        let digit = code_of(letters[i])
        if digit != "" and digit != last { out = out + digit }
        if letters[i] != "h" and letters[i] != "w" { last = digit }
        i = i + 1
    }
    while len(out) < 4 { out = out + "0" }
    return out
}
''', [case("soundex encodes a name", eq('m.encode("Robert")', '"R163"')),
      case("soundex pads with zeros", eq('m.encode("Lee")', '"L000"')),
      case("soundex ignores case", eq('m.encode("rupert")', '"R163"'))]),

"metaphone": ("a small Metaphone",
"""A phonetic key: silent letters are dropped, and the letters that share a
sound are folded together before the key is built. It is the coarser
cousin of Soundex and the one a search box uses.""",
'''export fn encode(text) {
    let src = str(text).upper()
    var out = ""
    var i = 0
    while i < len(src) {
        let ch = src[i]
        var next = ""
        if i + 1 < len(src) { next = src[i + 1] }
        if ch == "A" or ch == "E" or ch == "I" or ch == "O" or ch == "U" {
            if i == 0 { out = out + ch }
        } else if ch == "B" {
            if not (i == len(src) - 1 and i > 0 and src[i - 1] == "M") { out = out + "B" }
        } else if ch == "C" {
            if next == "H" { out = out + "X"; i = i + 1 }
            else if next == "I" or next == "E" or next == "Y" { out = out + "S" }
            else { out = out + "K" }
        } else if ch == "D" {
            if next == "G" and i + 2 < len(src) and (src[i + 2] == "E" or src[i + 2] == "Y") { out = out + "J"; i = i + 1 }
            else { out = out + "T" }
        } else if ch == "G" {
            if next == "H" { i = i + 1 }
            else if next == "N" { }
            else { out = out + "K" }
        } else if ch == "H" {
            if i > 0 and (src[i - 1] == "C" or src[i - 1] == "S" or src[i - 1] == "P" or src[i - 1] == "T" or src[i - 1] == "G") { }
            else if next == "A" or next == "E" or next == "I" or next == "O" or next == "U" { out = out + "H" }
        } else if ch == "K" {
            if i == 0 and next == "N" { }
            else if i == 0 or src[i - 1] != "C" { out = out + "K" }
        } else if ch == "P" {
            if next == "H" { out = out + "F"; i = i + 1 } else { out = out + "P" }
        } else if ch == "Q" { out = out + "K" }
        else if ch == "S" {
            if next == "H" { out = out + "X"; i = i + 1 } else { out = out + "S" }
        } else if ch == "T" {
            if next == "H" { out = out + "0"; i = i + 1 }
            else if next == "I" and i + 2 < len(src) and (src[i + 2] == "O" or src[i + 2] == "A") { out = out + "X" }
            else { out = out + "T" }
        } else if ch == "V" { out = out + "F" }
        else if ch == "W" or ch == "Y" {
            if next == "A" or next == "E" or next == "I" or next == "O" or next == "U" { out = out + ch }
        } else if ch == "X" { out = out + "KS" }
        else if ch == "Z" { out = out + "S" }
        else { out = out + ch }
        i = i + 1
    }
    return out
}
''', [case("metaphone folds a name", eq('m.encode("Smith")', '"SM0"')),
      case("metaphone handles a hard c", eq('m.encode("Cat")', '"KT"')),
      case("metaphone drops a silent pair", eq('m.encode("Knight")', '"NT"'))]),

"anagram": ("the same letters, rearranged",
"""Two strings are anagrams when their letters, lower-cased and sorted, are
equal. `signature` is that sorted form, which is also the key a dictionary
of anagrams uses.""",
'''export fn signature(text) {
    let src = str(text).lower()
    var letters = []
    var i = 0
    while i < len(src) {
        let ch = src[i]
        if ch >= "a" and ch <= "z" { letters.push(ch) }
        i = i + 1
    }
    letters.sort()
    return join(letters, "")
}

export fn is_anagram(left, right) {
    return signature(left) == signature(right)
}
''', [case("anagram matches reordered letters", eq('m.is_anagram("listen", "silent")', "true")),
      case("anagram rejects a missing letter", eq('m.is_anagram("listen", "silence")', "false")),
      case("anagram ignores spaces", eq('m.is_anagram("Dormitory", "dirty room")', "true")),
      case("anagram has a signature", eq('m.signature("cba")', '"abc"'))]),

"palindrome": ("the same forwards and backwards",
"""Only letters and digits count, and case is ignored. `longest` grows a
palindrome from every centre, which is O(n^2) but short enough to read.""",
'''fn keep(ch) {
    return (ch >= "a" and ch <= "z") or (ch >= "A" and ch <= "Z") or (ch >= "0" and ch <= "9")
}

export fn is_palindrome(text) {
    let src = str(text).lower()
    var left = 0
    var right = len(src) - 1
    while left < right {
        while left < right and not keep(src[left]) { left = left + 1 }
        while left < right and not keep(src[right]) { right = right - 1 }
        if src[left] != src[right] { return false }
        left = left + 1
        right = right - 1
    }
    return true
}

export fn longest(text) {
    let src = str(text)
    if len(src) == 0 { return "" }
    var best = 1
    var start = 0
    var i = 0
    while i < len(src) {
        var low = i
        var high = i
        while low >= 0 and high < len(src) and src[low] == src[high] {
            if best < high - low + 1 { best = high - low + 1; start = low }
            low = low - 1
            high = high + 1
        }
        low = i
        high = i + 1
        while low >= 0 and high < len(src) and src[low] == src[high] {
            if best < high - low + 1 { best = high - low + 1; start = low }
            low = low - 1
            high = high + 1
        }
        i = i + 1
    }
    return src.slice(start, start + best)
}
''', [case("palindrome accepts a phrase", eq('m.is_palindrome("A man, a plan, a canal: Panama")', "true")),
      case("palindrome rejects a phrase", eq('m.is_palindrome("hello")', "false")),
      case("palindrome finds the longest", eq('m.longest("forgeeksskeegfor")', '"geeksskeeg"'))]),

"word_break": ("can a string be cut into dictionary words",
"""A table of booleans: `ok[i]` is true when the first `i` characters can be
cut into words. Every cut point is tried, and the answer is the last cell.""",
'''export fn can_break(text, words) {
    let src = str(text)
    var ok = [true]
    var i = 1
    while i <= len(src) { ok.push(false); i = i + 1 }
    i = 1
    while i <= len(src) {
        var j = 0
        while j < i {
            if ok[j] and words.contains(src.slice(j, i)) {
                ok[i] = true
                j = i
            } else {
                j = j + 1
            }
        }
        i = i + 1
    }
    return ok[len(src)]
}
''', [case("word_break cuts a sentence", eq('m.can_break("leetcode", ["leet", "code"])', "true")),
      case("word_break refuses a bad cut", eq('m.can_break("catsandog", ["cats", "dog", "sand", "and", "cat"])', "false")),
      case("word_break accepts the empty string", eq('m.can_break("", [])', "true"))]),

"wildcard": ("match with * and ?",
"""`?` matches one character, `*` matches any run including the empty one.
The table is the standard two-dimensional one; the last cell is the
answer.""",
'''export fn match(text, pattern) {
    let src = str(text)
    let pat = str(pattern)
    var rows = []
    var i = 0
    while i <= len(src) {
        var row = []
        var j = 0
        while j <= len(pat) { row.push(false); j = j + 1 }
        rows.push(row)
        i = i + 1
    }
    rows[0][0] = true
    var j = 1
    while j <= len(pat) {
        if pat[j - 1] == "*" { rows[0][j] = rows[0][j - 1] }
        j = j + 1
    }
    i = 1
    while i <= len(src) {
        j = 1
        while j <= len(pat) {
            let ch = pat[j - 1]
            if ch == "?" {
                rows[i][j] = rows[i - 1][j - 1]
            } else if ch == "*" {
                rows[i][j] = rows[i - 1][j] or rows[i][j - 1]
            } else if ch == src[i - 1] {
                rows[i][j] = rows[i - 1][j - 1]
            }
            j = j + 1
        }
        i = i + 1
    }
    return rows[len(src)][len(pat)]
}
''', [case("wildcard matches a star", eq('m.match("abc", "a*")', "true")),
      case("wildcard matches a question mark", eq('m.match("abc", "a?c")', "true")),
      case("wildcard rejects a longer pattern", eq('m.match("abc", "a?")', "false")),
      case("wildcard matches everything", eq('m.match("anything", "*")', "true"))]),

"lcp": ("the longest common prefix",
"""Compare the strings from the left until they disagree. `of_all` folds the
operation over a list, which is how a directory listing is shortened.""",
'''export fn of(left, right) {
    let a = str(left)
    let b = str(right)
    var i = 0
    while i < len(a) and i < len(b) and a[i] == b[i] { i = i + 1 }
    return a.slice(0, i)
}

export fn of_all(values) {
    if len(values) == 0 { return "" }
    var out = str(values[0])
    var i = 1
    while i < len(values) {
        out = of(out, values[i])
        if len(out) == 0 { return "" }
        i = i + 1
    }
    return out
}
''', [case("lcp finds a shared prefix", eq('m.of("flower", "flow")', '"flow"')),
      case("lcp of strangers is empty", eq('m.of("abc", "xyz")', '""')),
      case("lcp folds over a list", eq('m.of_all(["flower", "flow", "flight"])', '"fl"'))]),
}

HASHES = {
"fnv1a_32": ("FNV-1a, 32 bits", "XOR the byte in, then multiply by the FNV prime; the offset basis is the hash of the empty string.", '''
export fn hash(text) {
    var value = 2166136261
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value ^ ord(src[i])) & 0xFFFFFFFF
        value = (value * 16777619) & 0xFFFFFFFF
        i = i + 1
    }
    return value
}
'''),
"fnv1_32": ("FNV-1, 32 bits", "Multiply first, then XOR the byte in; the older of the two FNV orders.", '''
export fn hash(text) {
    var value = 2166136261
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value * 16777619) & 0xFFFFFFFF
        value = value ^ ord(src[i])
        i = i + 1
    }
    return value
}
'''),
"djb2": ("djb2", "Start at 5381 and add the byte to 33 times the running value. Bernstein's string hash.", '''
export fn hash(text) {
    var value = 5381
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value * 33 + ord(src[i])) & 0xFFFFFFFF
        i = i + 1
    }
    return value
}
'''),
"sdbm": ("sdbm", "Shift the running value left by 6 and 16, subtract it, then add the byte.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (ord(src[i]) + (value << 6) + (value << 16) - value) & 0xFFFFFFFF
        i = i + 1
    }
    return value
}
'''),
"java": ("Java's String.hashCode", "31 times the running value plus the byte: the hash every Java string carries.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value * 31 + ord(src[i])) & 0xFFFFFFFF
        i = i + 1
    }
    return value
}
'''),
"jenkins": ("Jenkins one-at-a-time", "Add, shift, XOR in three rounds: a hash built to avalanche small changes.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value + ord(src[i])) & 0xFFFFFFFF
        value = (value + (value << 10)) & 0xFFFFFFFF
        value = value ^ (value >> 6)
        i = i + 1
    }
    value = (value + (value << 3)) & 0xFFFFFFFF
    value = value ^ (value >> 11)
    value = (value + (value << 15)) & 0xFFFFFFFF
    return value
}
'''),
"elf": ("ELF hash", "Shift left by four, add the byte, and fold the top nibble back in when it overflows.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value << 4) + ord(src[i])
        let high = value & 0xF0000000
        if high != 0 {
            value = value ^ (high >> 24)
            value = value & (0xFFFFFFFF ^ high)
        }
        i = i + 1
    }
    return value & 0xFFFFFFFF
}
'''),
"bkdr": ("BKDR hash", "Multiply by 131 and add the byte: the seed is the only difference from djb2.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value * 131 + ord(src[i])) & 0xFFFFFFFF
        i = i + 1
    }
    return value
}
'''),
"ap": ("AP hash", "Alternate the shift direction by position, then XOR the byte in.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        if i % 2 == 0 {
            value = (value ^ ((value << 7) ^ (value >> 3) ^ ord(src[i]))) & 0xFFFFFFFF
        } else {
            value = (value ^ ((0xFFFFFFFF ^ ((value << 11) ^ (value >> 5))) ^ ord(src[i]))) & 0xFFFFFFFF
        }
        i = i + 1
    }
    return value
}
'''),
"rs": ("RS hash", "Two multipliers, 63689 and 378551: the first changes every round, the second stays.", '''
fn mul32(left, right) {
    let a_low = left & 0xFFFF
    let a_high = left >> 16
    let b_low = right & 0xFFFF
    let b_high = right >> 16
    let low = a_low * b_low
    let mid = (a_low * b_high + a_high * b_low) & 0xFFFF
    return (low + (mid << 16)) & 0xFFFFFFFF
}

export fn hash(text) {
    var value = 0
    var a = 63689
    let b = 378551
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (mul32(value, a) + ord(src[i])) & 0xFFFFFFFF
        a = mul32(a, b)
        i = i + 1
    }
    return value
}
'''),
"js": ("JS hash", "Start at 1315423911 and mix the byte with shifted copies of the running value.", '''
export fn hash(text) {
    var value = 1315423911
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = value ^ (((value << 5) + ord(src[i]) + (value >> 2)) & 0xFFFFFFFF)
        i = i + 1
    }
    return value & 0xFFFFFFFF
}
'''),
"pjw": ("PJW hash", "Shift left by four, add the byte, and fold the top nibble back when it is set.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value << 4) + ord(src[i])
        let high = value & 0xF0000000
        if high != 0 { value = (value ^ (high >> 24)) ^ high }
        i = i + 1
    }
    return value & 0xFFFFFFFF
}
'''),
"dek": ("DEK hash", "Start at the length, then XOR shifted copies of the running value with the byte.", '''
export fn hash(text) {
    var value = len(str(text))
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = ((value << 5) ^ (value >> 27) ^ ord(src[i])) & 0xFFFFFFFF
        i = i + 1
    }
    return value
}
'''),
"sax": ("SAX hash", "XOR the running value with its own shifted copies plus the byte.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value ^ ((value << 5) + (value >> 2) + ord(src[i]))) & 0xFFFFFFFF
        i = i + 1
    }
    return value
}
'''),
"lose_lose": ("lose-lose hash", "Add every byte and keep the low 32 bits: the hash that makes collisions easy.", '''
export fn hash(text) {
    var value = 0
    var i = 0
    let src = str(text)
    while i < len(src) {
        value = (value + ord(src[i])) & 0xFFFFFFFF
        i = i + 1
    }
    return value
}
'''),
"murmur3": ("MurmurHash3, 32 bits", "Four-byte blocks are mixed with two constants and rotated; the tail and the length finish the avalanche.", '''
fn rotl(value, bits) {
    return ((value << bits) | (value >> (32 - bits))) & 0xFFFFFFFF
}

fn mul32(left, right) {
    let a_low = left & 0xFFFF
    let a_high = left >> 16
    let b_low = right & 0xFFFF
    let b_high = right >> 16
    let low = a_low * b_low
    let mid = (a_low * b_high + a_high * b_low) & 0xFFFF
    return (low + (mid << 16)) & 0xFFFFFFFF
}

export fn hash(text) {
    let src = str(text)
    var h = 0
    var i = 0
    while i + 4 <= len(src) {
        var k = ord(src[i]) | (ord(src[i + 1]) << 8) | (ord(src[i + 2]) << 16) | (ord(src[i + 3]) << 24)
        k = mul32(k, 0xCC9E2D51)
        k = rotl(k, 15)
        k = mul32(k, 0x1B873593)
        h = h ^ k
        h = rotl(h, 13)
        h = (h * 5 + 0xE6546B64) & 0xFFFFFFFF
        i = i + 4
    }
    var tail = 0
    let left = len(src) - i
    if left == 3 { tail = tail ^ (ord(src[i + 2]) << 16) }
    if left >= 2 { tail = tail ^ (ord(src[i + 1]) << 8) }
    if left >= 1 {
        tail = tail ^ ord(src[i])
        tail = mul32(tail, 0xCC9E2D51)
        tail = rotl(tail, 15)
        tail = mul32(tail, 0x1B873593)
        h = h ^ tail
    }
    h = h ^ len(src)
    h = h ^ (h >> 16)
    h = mul32(h, 0x85EBCA6B)
    h = h ^ (h >> 13)
    h = mul32(h, 0xC2B2AE35)
    h = h ^ (h >> 16)
    return h & 0xFFFFFFFF
}
'''),
}


def modules():
    for name, (title, doc, body, tests) in STRINGS.items():
        yield Module(path="algo/string/" + name, summary=title, doc=doc, code=G + body, tests=tests)
    for name, (title, doc, body) in HASHES.items():
        tests = [
            case("%s hashes the empty string" % name, "t.eq(type_of(m.hash(\"\")), \"int\")"),
            case("%s is stable" % name, eq('m.hash("hello")', 'm.hash("hello")')),
            case("%s separates two words" % name, check('m.hash("hello") != m.hash("world")')),
            case("%s reads a longer string" % name, check('m.hash("the quick brown fox") != m.hash("the quick brown fix")')),
        ]
        yield Module(path="crypto/hash/" + name, summary=title, doc=doc, code=G + body, tests=tests)
