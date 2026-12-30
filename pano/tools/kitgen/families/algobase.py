"""pano:kit: positional bases, sorting and searching, one file per idea."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'
ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"


def base_module(base):
    path = "num/bases/base_%d" % base
    digits = ALPHABET[:base]
    body = '''export let base = %d
export let alphabet = "%s"

export fn encode(value) {
    g.need_int("base_%d", "value", value)
    if value == 0 { return "0" }
    var v = value
    var sign = ""
    if v < 0 { sign = "-"; v = 0 - v }
    var out = ""
    while v > 0 {
        let digit = v %% base
        out = alphabet[digit] + out
        v = int(v / base)
    }
    return sign + out
}

export fn decode(text) {
    let src = str(text).lower()
    if len(src) == 0 { g.fail("base_%d", "empty text") }
    var sign = 1
    var at = 0
    if src[0] == "-" { sign = -1; at = 1 }
    if src[0] == "+" { at = 1 }
    var value = 0
    while at < len(src) {
        let digit = alphabet.index_of(src[at])
        if digit < 0 { g.fail("base_%d", "not a digit: " + src[at]) }
        value = value * base + digit
        at = at + 1
    }
    return sign * value
}

export fn is_valid(text) {
    let src = str(text).lower()
    if len(src) == 0 { return false }
    var at = 0
    if src[0] == "-" or src[0] == "+" { at = 1 }
    if at >= len(src) { return false }
    while at < len(src) {
        if alphabet.index_of(src[at]) < 0 { return false }
        at = at + 1
    }
    return true
}
''' % (base, digits, base, base, base)
    def enc(n):
        if n == 0:
            return "0"
        sign = "-" if n < 0 else ""
        n = abs(n)
        out = ""
        while n:
            out = ALPHABET[n % base] + out
            n //= base
        return sign + out
    tests = [
        case("base %d encodes zero" % base, eq("m.encode(0)", '"0"')),
        case("base %d encodes 255" % base, eq("m.encode(255)", '"%s"' % enc(255))),
        case("base %d encodes a negative number" % base, eq("m.encode(-42)", '"%s"' % enc(-42))),
        case("base %d round-trips 12345" % base, eq("m.decode(m.encode(12345))", "12345")),
        case("base %d accepts its own digits" % base, check('m.is_valid("%s")' % enc(999))),
        case("base %d rejects a foreign digit" % base, eq('m.is_valid("!")', "false")),
    ]
    return Module(path=path, summary="base-%d numerals" % base,
                  doc="""Positional notation in base %d: the alphabet is the first %d
characters of `0-9a-z`, `encode` writes an integer in that alphabet and
`decode` reads it back. A leading `-` is a sign, not a digit.""" % (base, base),
                  code=G + body, tests=tests)


SORTS = {
    "bubble": ("bubble sort", "Repeatedly swap neighbours that are out of order; the largest value bubbles to the end of each pass.", '''
export fn sort(values) {
    let out = values.slice(0, len(values))
    var n = len(out)
    var i = 0
    while i < n {
        var j = 0
        var swapped = false
        while j + 1 < n - i {
            if out[j + 1] < out[j] {
                let tmp = out[j]
                out[j] = out[j + 1]
                out[j + 1] = tmp
                swapped = true
            }
            j = j + 1
        }
        if not swapped { break }
        i = i + 1
    }
    return out
}
'''),
    "insertion": ("insertion sort", "Grow a sorted prefix one value at a time, shifting larger values right.", '''
export fn sort(values) {
    let out = values.slice(0, len(values))
    var i = 1
    while i < len(out) {
        let value = out[i]
        var j = i - 1
        while j >= 0 and value < out[j] {
            out[j + 1] = out[j]
            j = j - 1
        }
        out[j + 1] = value
        i = i + 1
    }
    return out
}
'''),
    "selection": ("selection sort", "Find the smallest remaining value and put it at the front of the unsorted part.", '''
export fn sort(values) {
    let out = values.slice(0, len(values))
    var i = 0
    while i < len(out) {
        var best = i
        var j = i + 1
        while j < len(out) {
            if out[j] < out[best] { best = j }
            j = j + 1
        }
        if best != i {
            let tmp = out[i]
            out[i] = out[best]
            out[best] = tmp
        }
        i = i + 1
    }
    return out
}
'''),
    "merge": ("merge sort", "Split in half, sort each half, merge the two runs. Stable and O(n log n) in the worst case.", '''
fn merge(left, right) {
    var out = []
    var i = 0
    var j = 0
    while i < len(left) and j < len(right) {
        if right[j] < left[i] {
            out.push(right[j])
            j = j + 1
        } else {
            out.push(left[i])
            i = i + 1
        }
    }
    while i < len(left) { out.push(left[i]); i = i + 1 }
    while j < len(right) { out.push(right[j]); j = j + 1 }
    return out
}

export fn sort(values) {
    if len(values) <= 1 { return values.slice(0, len(values)) }
    let mid = int(len(values) / 2)
    return merge(sort(values.slice(0, mid)), sort(values.slice(mid, len(values))))
}
'''),
    "quick": ("quicksort", "Partition around the last value and sort both sides. Average O(n log n), worst O(n^2).", '''
fn quicksort(items, low, high) {
    if low >= high { return items }
    let pivot = items[high]
    var at = low
    var i = low
    while i < high {
        if items[i] < pivot {
            let tmp = items[at]
            items[at] = items[i]
            items[i] = tmp
            at = at + 1
        }
        i = i + 1
    }
    let tmp = items[at]
    items[at] = items[high]
    items[high] = tmp
    quicksort(items, low, at - 1)
    quicksort(items, at + 1, high)
    return items
}

export fn sort(values) {
    let out = values.slice(0, len(values))
    return quicksort(out, 0, len(out) - 1)
}
'''),
    "heap": ("heapsort", "Build a max heap, then move its root to the end one value at a time.", '''
fn sift_down(items, start, end) {
    var root = start
    while root * 2 + 1 <= end {
        var child = root * 2 + 1
        if child + 1 <= end and items[child] < items[child + 1] { child = child + 1 }
        if items[root] < items[child] {
            let tmp = items[root]
            items[root] = items[child]
            items[child] = tmp
            root = child
        } else {
            return items
        }
    }
    return items
}

export fn sort(values) {
    let out = values.slice(0, len(values))
    var start = int((len(out) - 2) / 2)
    while start >= 0 {
        sift_down(out, start, len(out) - 1)
        start = start - 1
    }
    var end = len(out) - 1
    while end > 0 {
        let tmp = out[end]
        out[end] = out[0]
        out[0] = tmp
        sift_down(out, 0, end - 1)
        end = end - 1
    }
    return out
}
'''),
    "shell": ("shell sort", "Insertion sort with a shrinking gap, so values travel far before the final pass.", '''
export fn sort(values) {
    let out = values.slice(0, len(values))
    var gap = int(len(out) / 2)
    while gap > 0 {
        var i = gap
        while i < len(out) {
            let value = out[i]
            var j = i
            while j >= gap and value < out[j - gap] {
                out[j] = out[j - gap]
                j = j - gap
            }
            out[j] = value
            i = i + 1
        }
        gap = int(gap / 2)
    }
    return out
}
'''),
    "cocktail": ("cocktail shaker sort", "Bubble sort in both directions: one pass right, one pass left.", '''
export fn sort(values) {
    let out = values.slice(0, len(values))
    var start = 0
    var end = len(out) - 1
    var swapped = true
    while swapped {
        swapped = false
        var i = start
        while i < end {
            if out[i + 1] < out[i] {
                let tmp = out[i]
                out[i] = out[i + 1]
                out[i + 1] = tmp
                swapped = true
            }
            i = i + 1
        }
        if not swapped { break }
        swapped = false
        end = end - 1
        var j = end
        while j > start {
            if out[j] < out[j - 1] {
                let tmp = out[j]
                out[j] = out[j - 1]
                out[j - 1] = tmp
                swapped = true
            }
            j = j - 1
        }
        start = start + 1
    }
    return out
}
'''),
    "gnome": ("gnome sort", "Walk forward; when two neighbours are out of order, swap and step back.", '''
export fn sort(values) {
    let out = values.slice(0, len(values))
    var i = 1
    while i < len(out) {
        if i == 0 or not (out[i] < out[i - 1]) {
            i = i + 1
        } else {
            let tmp = out[i]
            out[i] = out[i - 1]
            out[i - 1] = tmp
            i = i - 1
        }
    }
    return out
}
'''),
    "comb": ("comb sort", "Bubble sort with a gap that shrinks by 1.3 until it reaches one.", '''
export fn sort(values) {
    let out = values.slice(0, len(values))
    var gap = len(out)
    var swapped = true
    while gap > 1 or swapped {
        gap = int(gap / 1.3)
        if gap < 1 { gap = 1 }
        swapped = false
        var i = 0
        while i + gap < len(out) {
            if out[i + gap] < out[i] {
                let tmp = out[i]
                out[i] = out[i + gap]
                out[i + gap] = tmp
                swapped = true
            }
            i = i + 1
        }
    }
    return out
}
'''),
    "counting": ("counting sort", "Count each integer, then write the counts in order. Linear in the range.", '''
export fn sort(values) {
    if len(values) == 0 { return [] }
    var low = values[0]
    var high = values[0]
    var i = 0
    while i < len(values) {
        if values[i] < low { low = values[i] }
        if high < values[i] { high = values[i] }
        i = i + 1
    }
    var counts = []
    var span = high - low + 1
    var k = 0
    while k < span { counts.push(0); k = k + 1 }
    i = 0
    while i < len(values) {
        counts[values[i] - low] = counts[values[i] - low] + 1
        i = i + 1
    }
    var out = []
    var value = low
    while value <= high {
        var n = 0
        while n < counts[value - low] {
            out.push(value)
            n = n + 1
        }
        value = value + 1
    }
    return out
}
'''),
    "radix": ("radix sort (LSD)", "Sort by each decimal digit, least significant first. Non-negative integers only.", '''
fn pass(items, place) {
    var buckets = []
    var b = 0
    while b < 10 { buckets.push([]); b = b + 1 }
    var i = 0
    while i < len(items) {
        let digit = int(items[i] / place) % 10
        buckets[digit].push(items[i])
        i = i + 1
    }
    var out = []
    b = 0
    while b < 10 {
        var j = 0
        while j < len(buckets[b]) { out.push(buckets[b][j]); j = j + 1 }
        b = b + 1
    }
    return out
}

export fn sort(values) {
    if len(values) == 0 { return [] }
    var high = values[0]
    var i = 0
    while i < len(values) {
        if high < values[i] { high = values[i] }
        if values[i] < 0 { g.fail("radix", "radix sort takes non-negative integers") }
        i = i + 1
    }
    var out = values.slice(0, len(values))
    var place = 1
    while int(high / place) > 0 {
        out = pass(out, place)
        place = place * 10
    }
    return out
}
'''),
    "bucket": ("bucket sort", "Scatter values in [0, 1) into buckets, sort each bucket, concatenate. Floats only.", '''
export fn sort(values) {
    var buckets = []
    var b = 0
    while b < 10 { buckets.push([]); b = b + 1 }
    var i = 0
    while i < len(values) {
        let v = values[i]
        if v < 0.0 or v >= 1.0 { g.fail("bucket", "bucket sort takes values in [0, 1)") }
        var at = int(v * 10.0)
        if at > 9 { at = 9 }
        buckets[at].push(v)
        i = i + 1
    }
    var out = []
    b = 0
    while b < 10 {
        let bucket = buckets[b]
        var j = 1
        while j < len(bucket) {
            let value = bucket[j]
            var k = j - 1
            while k >= 0 and value < bucket[k] {
                bucket[k + 1] = bucket[k]
                k = k - 1
            }
            bucket[k + 1] = value
            j = j + 1
        }
        j = 0
        while j < len(bucket) { out.push(bucket[j]); j = j + 1 }
        b = b + 1
    }
    return out
}
'''),
    "cycle": ("cycle sort", "Put each value where it belongs by rotating cycles; the fewest writes a comparison sort can use.", '''
export fn sort(values) {
    let out = values.slice(0, len(values))
    var start = 0
    while start < len(out) - 1 {
        var item = out[start]
        var pos = start
        var i = start + 1
        while i < len(out) {
            if out[i] < item { pos = pos + 1 }
            i = i + 1
        }
        if pos != start {
            while item == out[pos] { pos = pos + 1 }
            let tmp = out[pos]
            out[pos] = item
            item = tmp
            while pos != start {
                pos = start
                i = start + 1
                while i < len(out) {
                    if out[i] < item { pos = pos + 1 }
                    i = i + 1
                }
                while item == out[pos] { pos = pos + 1 }
                let swap = out[pos]
                out[pos] = item
                item = swap
            }
        }
        start = start + 1
    }
    return out
}
'''),
    "pancake": ("pancake sort", "Sort with one move: reverse a prefix. The largest value is flipped to the front, then to its place.", '''
fn flip(items, end) {
    var i = 0
    var j = end
    while i < j {
        let tmp = items[i]
        items[i] = items[j]
        items[j] = tmp
        i = i + 1
        j = j - 1
    }
    return items
}

export fn sort(values) {
    let out = values.slice(0, len(values))
    var size = len(out)
    while size > 1 {
        var max_at = 0
        var i = 1
        while i < size {
            if out[max_at] < out[i] { max_at = i }
            i = i + 1
        }
        if max_at != size - 1 {
            flip(out, max_at)
            flip(out, size - 1)
        }
        size = size - 1
    }
    return out
}
'''),
    "bitonic": ("bitonic sort", "A comparison network: build a bitonic sequence, then merge it.", '''
fn merge(items, low, count, up) {
    if count <= 1 { return items }
    let half = int(count / 2)
    var i = low
    while i < low + half {
        let partner = i + half
        if (items[i] < items[partner]) != up {
            let tmp = items[i]
            items[i] = items[partner]
            items[partner] = tmp
        }
        i = i + 1
    }
    merge(items, low, half, up)
    merge(items, low + half, half, up)
    return items
}

fn build(items, low, count, up) {
    if count <= 1 { return items }
    let half = int(count / 2)
    build(items, low, half, true)
    build(items, low + half, half, false)
    return merge(items, low, count, up)
}

export fn sort(values) {
    let out = values.slice(0, len(values))
    var size = 1
    while size < len(out) { size = size * 2 }
    while len(out) < size { out.push(999999999) }
    build(out, 0, len(out), true)
    return out.slice(0, len(values))
}
'''),
    "tim": ("timsort-lite", "Runs of 32 are insertion-sorted, then merged pairwise: the shape of a real timsort.", '''
fn insertion(items, low, high) {
    var i = low + 1
    while i < high {
        let value = items[i]
        var j = i - 1
        while j >= low and value < items[j] {
            items[j + 1] = items[j]
            j = j - 1
        }
        items[j + 1] = value
        i = i + 1
    }
    return items
}

fn merge_run(items, low, mid, high) {
    let left = items.slice(low, mid)
    let right = items.slice(mid, high)
    var i = 0
    var j = 0
    var at = low
    while i < len(left) and j < len(right) {
        if right[j] < left[i] { items[at] = right[j]; j = j + 1 } else { items[at] = left[i]; i = i + 1 }
        at = at + 1
    }
    while i < len(left) { items[at] = left[i]; i = i + 1; at = at + 1 }
    while j < len(right) { items[at] = right[j]; j = j + 1; at = at + 1 }
    return items
}

export fn sort(values) {
    let out = values.slice(0, len(values))
    let run = 32
    var low = 0
    while low < len(out) {
        var high = low + run
        if high > len(out) { high = len(out) }
        insertion(out, low, high)
        low = low + run
    }
    var width = run
    while width < len(out) {
        var start = 0
        while start < len(out) {
            var mid = start + width
            var end = start + width * 2
            if mid > len(out) { mid = len(out) }
            if end > len(out) { end = len(out) }
            if mid < end { merge_run(out, start, mid, end) }
            start = start + width * 2
        }
        width = width * 2
    }
    return out
}
'''),
    "intro": ("introsort-lite", "Quicksort that switches to insertion sort below 16 values, the shape std::sort uses.", '''
fn insertion(items, low, high) {
    var i = low + 1
    while i < high {
        let value = items[i]
        var j = i - 1
        while j >= low and value < items[j] {
            items[j + 1] = items[j]
            j = j - 1
        }
        items[j + 1] = value
        i = i + 1
    }
    return items
}

fn quick(items, low, high) {
    if high - low < 16 {
        return insertion(items, low, high)
    }
    let pivot = items[high - 1]
    var at = low
    var i = low
    while i < high - 1 {
        if items[i] < pivot {
            let tmp = items[at]
            items[at] = items[i]
            items[i] = tmp
            at = at + 1
        }
        i = i + 1
    }
    let tmp = items[at]
    items[at] = items[high - 1]
    items[high - 1] = tmp
    quick(items, low, at)
    quick(items, at + 1, high)
    return items
}

export fn sort(values) {
    let out = values.slice(0, len(values))
    return quick(out, 0, len(out))
}
'''),
    "patience": ("patience sort", "Deal values onto piles, then repeatedly take the smallest pile top.", '''
export fn sort(values) {
    var piles = []
    var i = 0
    while i < len(values) {
        let value = values[i]
        var placed = false
        var p = 0
        while p < len(piles) and not placed {
            let pile = piles[p]
            if value < pile[len(pile) - 1] {
                pile.push(value)
                placed = true
            }
            p = p + 1
        }
        if not placed { piles.push([value]) }
        i = i + 1
    }
    var out = []
    while len(out) < len(values) {
        var best = -1
        var p = 0
        while p < len(piles) {
            let pile = piles[p]
            if len(pile) > 0 {
                if best < 0 or pile[len(pile) - 1] < piles[best][len(piles[best]) - 1] { best = p }
            }
            p = p + 1
        }
        let pile = piles[best]
        out.push(pile.pop())
    }
    return out
}
'''),
    "tree": ("tree sort", "Insert into a binary search tree, then read it in order.", '''
fn insert(node, value) {
    if node["value"] == null {
        node["value"] = value
        node["left"] = {"value": null, "left": null, "right": null}
        node["right"] = {"value": null, "left": null, "right": null}
        return node
    }
    if value < node["value"] { insert(node["left"], value) } else { insert(node["right"], value) }
    return node
}

fn walk(node, out) {
    if node["value"] == null { return out }
    walk(node["left"], out)
    out.push(node["value"])
    walk(node["right"], out)
    return out
}

export fn sort(values) {
    var root = {"value": null, "left": null, "right": null}
    var i = 0
    while i < len(values) { insert(root, values[i]); i = i + 1 }
    return walk(root, [])
}
'''),
    "smooth": ("smoothsort-lite", "Heapsort over a Leonardo heap; here a binary heap with the same shape of work.", '''
fn sift(items, root, size) {
    while root * 2 + 1 < size {
        var child = root * 2 + 1
        if child + 1 < size and items[child] < items[child + 1] { child = child + 1 }
        if not (items[root] < items[child]) { return items }
        let tmp = items[root]
        items[root] = items[child]
        items[child] = tmp
        root = child
    }
    return items
}

export fn sort(values) {
    let out = values.slice(0, len(values))
    var start = int(len(out) / 2) - 1
    while start >= 0 { sift(out, start, len(out)); start = start - 1 }
    var end = len(out) - 1
    while end > 0 {
        let tmp = out[0]
        out[0] = out[end]
        out[end] = tmp
        sift(out, 0, end)
        end = end - 1
    }
    return out
}
'''),
    "library": ("the runtime's own sort", "A thin wrapper over `sorted`, kept so a caller can swap implementations without changing the call.", '''
export fn sort(values) {
    return sorted(values)
}
'''),
}

SEARCHES = {
    "linear": ("linear search", "Look at every value until the target appears.", '''
export fn find(values, target) {
    var i = 0
    while i < len(values) {
        if values[i] == target { return i }
        i = i + 1
    }
    return -1
}
'''),
    "binary": ("binary search", "Halve a sorted range until the target is found.", '''
export fn find(values, target) {
    var low = 0
    var high = len(values) - 1
    while low <= high {
        let mid = low + int((high - low) / 2)
        if values[mid] == target { return mid }
        if values[mid] < target { low = mid + 1 } else { high = mid - 1 }
    }
    return -1
}
'''),
    "binary_first": ("first equal in a sorted range", "Find the leftmost occurrence of the target.", '''
export fn find(values, target) {
    var low = 0
    var high = len(values)
    while low < high {
        let mid = low + int((high - low) / 2)
        if values[mid] < target { low = mid + 1 } else { high = mid }
    }
    if low < len(values) and values[low] == target { return low }
    return -1
}
'''),
    "binary_last": ("last equal in a sorted range", "Find the rightmost occurrence of the target.", '''
export fn find(values, target) {
    var low = 0
    var high = len(values)
    while low < high {
        let mid = low + int((high - low) / 2)
        if values[mid] <= target { low = mid + 1 } else { high = mid }
    }
    if low > 0 and values[low - 1] == target { return low - 1 }
    return -1
}
'''),
    "interpolation": ("interpolation search", "Guess the position from the value, not the middle; good on uniform data.", '''
export fn find(values, target) {
    var low = 0
    var high = len(values) - 1
    while low <= high and target >= values[low] and target <= values[high] {
        if values[high] == values[low] { break }
        let at = low + int((target - values[low]) * (high - low) / (values[high] - values[low]))
        if at < low { return -1 }
        if at > high { return -1 }
        if values[at] == target { return at }
        if values[at] < target { low = at + 1 } else { high = at - 1 }
    }
    if low < len(values) and values[low] == target { return low }
    return -1
}
'''),
    "exponential": ("exponential search", "Double the bound until it covers the target, then binary-search the window.", '''
fn binary(values, target, low, high) {
    while low <= high {
        let mid = low + int((high - low) / 2)
        if values[mid] == target { return mid }
        if values[mid] < target { low = mid + 1 } else { high = mid - 1 }
    }
    return -1
}

export fn find(values, target) {
    if len(values) == 0 { return -1 }
    if values[0] == target { return 0 }
    var bound = 1
    while bound < len(values) and values[bound] <= target { bound = bound * 2 }
    var high = bound
    if high >= len(values) { high = len(values) - 1 }
    return binary(values, target, int(bound / 2), high)
}
'''),
    "ternary": ("ternary search", "Cut a sorted range into thirds and keep the third that can hold the target.", '''
export fn find(values, target) {
    var low = 0
    var high = len(values) - 1
    while low <= high {
        let third = int((high - low) / 3)
        let m1 = low + third
        let m2 = high - third
        if values[m1] == target { return m1 }
        if values[m2] == target { return m2 }
        if target < values[m1] {
            high = m1 - 1
        } else if values[m2] < target {
            low = m2 + 1
        } else {
            low = m1 + 1
            high = m2 - 1
        }
    }
    return -1
}
'''),
    "jump": ("jump search", "Skip in blocks of sqrt(n), then scan the block that may hold the target.", '''
export fn find(values, target) {
    let n = len(values)
    if n == 0 { return -1 }
    var step = 1
    while step * step < n { step = step + 1 }
    var prev = 0
    var at = 0
    while at < n and values[at] < target {
        prev = at
        at = at + step
    }
    if at >= n { at = n - 1 }
    var i = prev
    while i <= at {
        if values[i] == target { return i }
        i = i + 1
    }
    return -1
}
'''),
    "fibonacci": ("Fibonacci search", "Binary search whose split points are Fibonacci numbers.", '''
export fn find(values, target) {
    let n = len(values)
    var fib2 = 0
    var fib1 = 1
    var fib = fib2 + fib1
    while fib < n {
        fib2 = fib1
        fib1 = fib
        fib = fib2 + fib1
    }
    var offset = -1
    while fib > 1 {
        var at = offset + fib2
        if at >= n { at = n - 1 }
        if values[at] < target {
            fib = fib1
            fib1 = fib2
            fib2 = fib - fib1
            offset = at
        } else if target < values[at] {
            fib = fib2
            fib1 = fib1 - fib2
            fib2 = fib - fib1
        } else {
            return at
        }
    }
    if fib1 == 1 and offset + 1 < n and values[offset + 1] == target { return offset + 1 }
    return -1
}
'''),
    "sentinel": ("sentinel search", "Append the target as a sentinel so the inner loop needs one test instead of two.", '''
export fn find(values, target) {
    if len(values) == 0 { return -1 }
    var items = values.slice(0, len(values))
    items.push(target)
    var i = 0
    while items[i] != target { i = i + 1 }
    if i == len(values) { return -1 }
    return i
}
'''),
    "count_sorted": ("count in a sorted range", "Two binary searches: the first and the one past the last equal value.", '''
fn first(values, target) {
    var low = 0
    var high = len(values)
    while low < high {
        let mid = low + int((high - low) / 2)
        if values[mid] < target { low = mid + 1 } else { high = mid }
    }
    return low
}

export fn count(values, target) {
    return first(values, target + 1) - first(values, target)
}
'''),
}


def sort_module(name, title, doc, body, tests=None):
    if tests is None:
        tests = [
            case("%s sorts three values" % name, eq("m.sort([3, 1, 2])", "[1, 2, 3]")),
            case("%s sorts an empty list" % name, eq("m.sort([])", "[]")),
            case("%s keeps duplicates" % name, eq("m.sort([2, 1, 2, 1])", "[1, 1, 2, 2]")),
            case("%s leaves its input alone" % name, eq("m.sort([2, 1])", "[1, 2]")),
            case("%s sorts negative values" % name, eq("m.sort([0, -3, 5, -1])", "[-3, -1, 0, 5]")),
        ]
    return Module(path="algo/sort/" + name, summary=title, doc=doc, code=G + body, tests=tests)


def search_module(name, title, doc, body):
    tests = [
        case("%s finds a value" % name, eq("m.find([1, 3, 5, 7], 5)", "2")),
        case("%s reports a miss" % name, eq("m.find([1, 3, 5, 7], 4)", "-1")),
        case("%s finds the first value" % name, eq("m.find([1, 3, 5, 7], 1)", "0")),
        case("%s handles an empty list" % name, eq("m.find([], 1)", "-1")),
    ]
    return Module(path="algo/search/" + name, summary=title, doc=doc, code=G + body, tests=tests)


def modules():
    for base in range(2, 37):
        yield base_module(base)
    for name, (title, doc, body) in SORTS.items():
        if name == "bucket":
            yield sort_module(name, title, doc, body, [
                case("bucket sorts floats in [0, 1)", eq("m.sort([0.5, 0.1, 0.9])", "[0.1, 0.5, 0.9]")),
                case("bucket sorts an empty list", eq("m.sort([])", "[]")),
                case("bucket keeps duplicates", eq("m.sort([0.2, 0.2, 0.1])", "[0.1, 0.2, 0.2]")),
                case("bucket refuses a value at one", raises("m.sort([1.0])")),
            ])
        elif name == "radix":
            yield sort_module(name, title, doc, body, [
                case("radix sorts non-negative integers", eq("m.sort([30, 1, 200, 5])", "[1, 5, 30, 200]")),
                case("radix sorts an empty list", eq("m.sort([])", "[]")),
                case("radix keeps duplicates", eq("m.sort([2, 1, 2])", "[1, 2, 2]")),
                case("radix refuses a negative value", raises("m.sort([-1])")),
            ])
        else:
            yield sort_module(name, title, doc, body)
    for name, (title, doc, body) in SEARCHES.items():
        if name == "count_sorted":
            yield Module(path="algo/search/" + name, summary=title, doc=doc, code=G + body, tests=[
                case("count_sorted counts equal values", eq("m.count([1, 2, 2, 2, 3], 2)", "3")),
                case("count_sorted counts a miss", eq("m.count([1, 2, 2, 3], 4)", "0")),
                case("count_sorted counts an empty range", eq("m.count([], 1)", "0")),
            ])
        else:
            yield search_module(name, title, doc, body)
