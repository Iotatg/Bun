"""pano:kit/data — the structures a program builds when a list is not enough."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'

MODULES = {}

MODULES["stack"] = ("a last-in, first-out list",
"""A stack is a list with the verbs of a stack and nothing else: `push`,
`pop`, `peek`, `len`, `empty`. `pop` on an empty stack returns `none()`
instead of failing, so a caller can drain one in a loop.""",
'''export fn new() {
    return {"kind": "stack", "items": []}
}

fn check(s) {
    if type_of(s) != "dict" or s["kind"] != "stack" { g.fail("stack", "expected a stack") }
    return s
}

export fn push(s, value) {
    check(s)["items"].push(value)
    return s
}

export fn pop(s) {
    let items = check(s)["items"]
    if len(items) == 0 { return none() }
    return some(items.pop())
}

export fn peek(s) {
    let items = check(s)["items"]
    if len(items) == 0 { return none() }
    return some(items[len(items) - 1])
}

export fn len_of(s) {
    return len(check(s)["items"])
}

export fn empty(s) {
    return len_of(s) == 0
}

export fn to_list(s) {
    return check(s)["items"].slice(0, len(check(s)["items"]))
}
''', [
    case("stack pops what it pushed", eq('m.pop(m.push(m.push(m.new(), 1), 2))', '{"some": 2}')),
    case("stack peeks at the top", eq('m.peek(m.push(m.new(), 7))', '{"some": 7}')),
    case("stack reports empty", eq("m.empty(m.new())", "true")),
    case("stack counts its values", eq("m.len_of(m.push(m.new(), 1))", "1")),
])

MODULES["queue"] = ("a first-in, first-out ring",
"""A queue over one list and a head index: `enqueue` appends, `dequeue`
reads at the head and advances it, and the list is compacted when the head
passes half of it. Both ends are O(1) amortised.""",
'''export fn new() {
    return {"kind": "queue", "items": [], "head": 0}
}

fn check(q) {
    if type_of(q) != "dict" or q["kind"] != "queue" { g.fail("queue", "expected a queue") }
    return q
}

export fn enqueue(q, value) {
    check(q)["items"].push(value)
    return q
}

export fn dequeue(q) {
    let state = check(q)
    if state["head"] >= len(state["items"]) { return none() }
    let value = state["items"][state["head"]]
    state["head"] = state["head"] + 1
    if state["head"] > 32 and state["head"] * 2 > len(state["items"]) {
        state["items"] = state["items"].slice(state["head"], len(state["items"]))
        state["head"] = 0
    }
    return some(value)
}

export fn peek(q) {
    let state = check(q)
    if state["head"] >= len(state["items"]) { return none() }
    return some(state["items"][state["head"]])
}

export fn len_of(q) {
    let state = check(q)
    return len(state["items"]) - state["head"]
}

export fn empty(q) {
    return len_of(q) == 0
}
''', [
    case("queue keeps its order", eq('m.dequeue(m.enqueue(m.enqueue(m.new(), 1), 2))', '{"some": 1}')),
    case("queue peeks at the front", eq('m.peek(m.enqueue(m.new(), 9))', '{"some": 9}')),
    case("queue counts what is left", eq("m.len_of(m.enqueue(m.new(), 1))", "1")),
    case("queue of nothing is empty", eq("m.empty(m.new())", "true")),
])

MODULES["deque"] = ("a queue that grows at both ends",
"""A deque over a list with a head index, the same trick the queue uses, plus
`push_front` and `pop_back`. The index only moves; the list is compacted
when the wasted prefix is longer than what is in use.""",
'''export fn new() {
    return {"kind": "deque", "items": [], "head": 0}
}

fn check(d) {
    if type_of(d) != "dict" or d["kind"] != "deque" { g.fail("deque", "expected a deque") }
    return d
}

fn compact(d) {
    if d["head"] > 32 and d["head"] * 2 > len(d["items"]) {
        d["items"] = d["items"].slice(d["head"], len(d["items"]))
        d["head"] = 0
    }
    return d
}

export fn push_back(d, value) {
    check(d)["items"].push(value)
    return d
}

export fn push_front(d, value) {
    let state = check(d)
    if state["head"] > 0 {
        state["head"] = state["head"] - 1
        state["items"][state["head"]] = value
    } else {
        var out = [value]
        var i = 0
        while i < len(state["items"]) { out.push(state["items"][i]); i = i + 1 }
        state["items"] = out
    }
    return state
}

export fn pop_front(d) {
    let state = check(d)
    if state["head"] >= len(state["items"]) { return none() }
    let value = state["items"][state["head"]]
    state["head"] = state["head"] + 1
    compact(state)
    return some(value)
}

export fn pop_back(d) {
    let state = check(d)
    if state["head"] >= len(state["items"]) { return none() }
    return some(state["items"].pop())
}

export fn len_of(d) {
    let state = check(d)
    return len(state["items"]) - state["head"]
}
''', [
    case("deque pushes at the front", eq('m.pop_front(m.push_front(m.new(), 1))', '{"some": 1}')),
    case("deque pops at the back", eq('m.pop_back(m.push_back(m.new(), 2))', '{"some": 2}')),
    case("deque counts both ends", eq('m.len_of(m.push_front(m.push_back(m.new(), 1), 0))', "2")),
])

MODULES["ring_buffer"] = ("a fixed buffer that overwrites the oldest value",
"""A ring of `capacity` slots. `write` always succeeds: when the ring is
full it overwrites the oldest value. `read` returns the values in the order
they were written, oldest first.""",
'''export fn new(capacity) {
    g.need_int("ring_buffer", "capacity", capacity)
    if capacity < 1 { g.fail("ring_buffer", "capacity must be positive") }
    return {"kind": "ring", "slots": [], "capacity": capacity, "next": 0, "count": 0}
}

fn check(r) {
    if type_of(r) != "dict" or r["kind"] != "ring" { g.fail("ring_buffer", "expected a ring buffer") }
    return r
}

export fn write(r, value) {
    let state = check(r)
    if len(state["slots"]) < state["capacity"] {
        state["slots"].push(value)
    } else {
        state["slots"][state["next"]] = value
    }
    state["next"] = (state["next"] + 1) % state["capacity"]
    if state["count"] < state["capacity"] { state["count"] = state["count"] + 1 }
    return state
}

export fn to_list(r) {
    let state = check(r)
    var out = []
    var i = 0
    let start = (state["next"] - state["count"] + state["capacity"] * 2) % state["capacity"]
    while i < state["count"] {
        out.push(state["slots"][(start + i) % state["capacity"]])
        i = i + 1
    }
    return out
}

export fn len_of(r) {
    return check(r)["count"]
}

export fn full(r) {
    let state = check(r)
    return state["count"] == state["capacity"]
}
''', [
    case("ring keeps the last values", eq('m.to_list(m.write(m.write(m.write(m.new(2), 1), 2), 3))', "[2, 3]")),
    case("ring reports fullness", eq("m.full(m.write(m.new(1), 1))", "true")),
    case("ring counts its values", eq("m.len_of(m.write(m.new(3), 1))", "1")),
])

MODULES["priority_queue"] = ("a min-heap with push and pop",
"""A binary min-heap in a list: `push` sifts up, `pop` takes the root and
sifts the last value down. The smallest value is always at index zero.""",
'''export fn new() {
    return {"kind": "pq", "items": []}
}

fn check(q) {
    if type_of(q) != "dict" or q["kind"] != "pq" { g.fail("priority_queue", "expected a priority queue") }
    return q
}

fn sift_up(items, at) {
    var i = at
    while i > 0 {
        let parent = int((i - 1) / 2)
        if items[i] < items[parent] {
            let tmp = items[i]
            items[i] = items[parent]
            items[parent] = tmp
            i = parent
        } else {
            return items
        }
    }
    return items
}

fn sift_down(items, at) {
    var i = at
    while i * 2 + 1 < len(items) {
        var child = i * 2 + 1
        if child + 1 < len(items) and items[child + 1] < items[child] { child = child + 1 }
        if items[child] < items[i] {
            let tmp = items[i]
            items[i] = items[child]
            items[child] = tmp
            i = child
        } else {
            return items
        }
    }
    return items
}

export fn push(q, value) {
    let state = check(q)
    state["items"].push(value)
    sift_up(state["items"], len(state["items"]) - 1)
    return state
}

export fn pop(q) {
    let state = check(q)
    let items = state["items"]
    if len(items) == 0 { return none() }
    let top = items[0]
    let last = items.pop()
    if len(items) > 0 {
        items[0] = last
        sift_down(items, 0)
    }
    return some(top)
}

export fn peek(q) {
    let items = check(q)["items"]
    if len(items) == 0 { return none() }
    return some(items[0])
}

export fn len_of(q) {
    return len(check(q)["items"])
}
''', [
    case("priority queue pops the smallest", eq('m.pop(m.push(m.push(m.new(), 3), 1))', '{"some": 1}')),
    case("priority queue peeks", eq('m.peek(m.push(m.new(), 5))', '{"some": 5}')),
    case("priority queue keeps the rest", eq('m.len_of(m.push(m.push(m.new(), 1), 2))', "2")),
    case("priority queue of nothing", eq("m.pop(m.new())", '{"none": null}')),
])

MODULES["bst"] = ("a binary search tree",
"""Keys smaller than a node go left, the rest go right. The tree is a dict
with `key`, `left` and `right`; a missing child is `null`. `in_order` reads
the keys in sorted order, which is the test that the tree is a search tree.""",
'''export fn new() {
    return {"kind": "bst", "root": null, "size": 0}
}

fn check(t) {
    if type_of(t) != "dict" or t["kind"] != "bst" { g.fail("bst", "expected a bst") }
    return t
}

fn node(key) {
    return {"key": key, "left": null, "right": null}
}

fn insert_at(current, key) {
    if current == null { return node(key) }
    if key < current["key"] {
        current["left"] = insert_at(current["left"], key)
    } else if current["key"] < key {
        current["right"] = insert_at(current["right"], key)
    }
    return current
}

export fn insert(t, key) {
    let state = check(t)
    let before = state["size"]
    state["root"] = insert_at(state["root"], key)
    if contains(t, key) and before == state["size"] { return state }
    state["size"] = state["size"] + 1
    return state
}

fn find_at(current, key) {
    if current == null { return false }
    if key == current["key"] { return true }
    if key < current["key"] { return find_at(current["left"], key) }
    return find_at(current["right"], key)
}

export fn contains(t, key) {
    return find_at(check(t)["root"], key)
}

fn walk(current, out) {
    if current == null { return out }
    walk(current["left"], out)
    out.push(current["key"])
    walk(current["right"], out)
    return out
}

export fn in_order(t) {
    return walk(check(t)["root"], [])
}

export fn height(t) {
    return height_at(check(t)["root"])
}

fn height_at(current) {
    if current == null { return 0 }
    let left = height_at(current["left"])
    let right = height_at(current["right"])
    if right < left { return left + 1 }
    return right + 1
}
''', [
    case("bst keeps sorted order", eq('m.in_order(m.insert(m.insert(m.insert(m.new(), 2), 1), 3))', "[1, 2, 3]")),
    case("bst finds a key", eq('m.contains(m.insert(m.new(), 5), 5)', "true")),
    case("bst rejects a missing key", eq('m.contains(m.insert(m.new(), 5), 4)', "false")),
    case("bst has a height", eq('m.height(m.insert(m.insert(m.new(), 2), 1))', "2")),
])

MODULES["avl"] = ("a self-balancing search tree",
"""A binary search tree that keeps the height difference of every node
within one by rotating after each insertion. The rotations are the four
cases: left-left, right-right, left-right and right-left.""",
'''export fn new() {
    return {"kind": "avl", "root": null}
}

fn check(t) {
    if type_of(t) != "dict" or t["kind"] != "avl" { g.fail("avl", "expected an avl tree") }
    return t
}

fn node(key) {
    return {"key": key, "left": null, "right": null, "height": 1}
}

fn height_at(n) {
    if n == null { return 0 }
    return n["height"]
}

fn fix(n) {
    let left = height_at(n["left"])
    let right = height_at(n["right"])
    if right < left { n["height"] = left + 1 } else { n["height"] = right + 1 }
    return n
}

fn rotate_right(n) {
    let pivot = n["left"]
    n["left"] = pivot["right"]
    pivot["right"] = n
    fix(n)
    fix(pivot)
    return pivot
}

fn rotate_left(n) {
    let pivot = n["right"]
    n["right"] = pivot["left"]
    pivot["left"] = n
    fix(n)
    fix(pivot)
    return pivot
}

fn balance(n) {
    fix(n)
    let gap = height_at(n["left"]) - height_at(n["right"])
    if gap > 1 {
        if height_at(n["left"]["left"]) < height_at(n["left"]["right"]) {
            n["left"] = rotate_left(n["left"])
        }
        return rotate_right(n)
    }
    if gap < -1 {
        if height_at(n["right"]["right"]) < height_at(n["right"]["left"]) {
            n["right"] = rotate_right(n["right"])
        }
        return rotate_left(n)
    }
    return n
}

fn insert_at(current, key) {
    if current == null { return node(key) }
    if key < current["key"] {
        current["left"] = insert_at(current["left"], key)
    } else if current["key"] < key {
        current["right"] = insert_at(current["right"], key)
    } else {
        return current
    }
    return balance(current)
}

export fn insert(t, key) {
    let state = check(t)
    state["root"] = insert_at(state["root"], key)
    return state
}

fn walk(current, out) {
    if current == null { return out }
    walk(current["left"], out)
    out.push(current["key"])
    walk(current["right"], out)
    return out
}

export fn in_order(t) {
    return walk(check(t)["root"], [])
}

export fn height(t) {
    return height_at(check(t)["root"])
}

fn find_at(current, key) {
    if current == null { return false }
    if key == current["key"] { return true }
    if key < current["key"] { return find_at(current["left"], key) }
    return find_at(current["right"], key)
}

export fn contains(t, key) {
    return find_at(check(t)["root"], key)
}
''', [
    case("avl stays balanced", eq('m.height(m.insert(m.insert(m.insert(m.new(), 3), 2), 1))', "2")),
    case("avl keeps sorted order", eq('m.in_order(m.insert(m.insert(m.insert(m.new(), 2), 3), 1))', "[1, 2, 3]")),
    case("avl finds a key", eq('m.contains(m.insert(m.new(), 4), 4)', "true")),
])

MODULES["trie"] = ("a prefix tree over text keys",
"""Each node holds a dictionary of children and a flag for the end of a key.
`insert` walks the key one character at a time; `starts_with` answers
whether any key has the prefix, which is the question a completion box
asks.""",
'''export fn new() {
    return {"kind": "trie", "root": node(), "size": 0}
}

fn node() {
    return {"children": {}, "end": false}
}

fn check(t) {
    if type_of(t) != "dict" or t["kind"] != "trie" { g.fail("trie", "expected a trie") }
    return t
}

export fn insert(t, key) {
    let state = check(t)
    let text = str(key)
    var current = state["root"]
    var i = 0
    while i < len(text) {
        let ch = text[i]
        if not current["children"].has(ch) { current["children"].set(ch, node()) }
        current = current["children"].get(ch)
        i = i + 1
    }
    if not current["end"] {
        current["end"] = true
        state["size"] = state["size"] + 1
    }
    return state
}

fn walk_to(t, prefix) {
    var current = check(t)["root"]
    var i = 0
    while i < len(prefix) {
        let ch = prefix[i]
        if not current["children"].has(ch) { return null }
        current = current["children"].get(ch)
        i = i + 1
    }
    return current
}

export fn contains(t, key) {
    let node = walk_to(t, str(key))
    if node == null { return false }
    return node["end"]
}

export fn starts_with(t, prefix) {
    return walk_to(t, str(prefix)) != null
}

fn collect(node, prefix, out) {
    if node["end"] { out.push(prefix) }
    for ch in node["children"] {
        collect(node["children"].get(ch), prefix + ch, out)
    }
    return out
}

export fn words(t) {
    let root = check(t)["root"]
    return collect(root, "", [])
}

export fn size_of(t) {
    return check(t)["size"]
}
''', [
    case("trie contains an inserted word", eq('m.contains(m.insert(m.new(), "cat"), "cat")', "true")),
    case("trie rejects a prefix as a word", eq('m.contains(m.insert(m.new(), "cat"), "ca")', "false")),
    case("trie knows a prefix", eq('m.starts_with(m.insert(m.new(), "cat"), "ca")', "true")),
    case("trie lists its words", eq('m.words(m.insert(m.insert(m.new(), "a"), "ab"))', "[\"a\", \"ab\"]")),
])

MODULES["segment_tree"] = ("range sums with point updates",
"""A segment tree in a flat list of size 2n: the leaves are the values and
each internal node is the sum of its two children. `query` sums a half-open
range in O(log n); `update` changes one leaf and repairs its ancestors.""",
'''export fn build(values) {
    let n = len(values)
    var tree = []
    var i = 0
    while i < 2 * n { tree.push(0); i = i + 1 }
    i = 0
    while i < n { tree[n + i] = values[i]; i = i + 1 }
    i = n - 1
    while i > 0 {
        tree[i] = tree[i * 2] + tree[i * 2 + 1]
        i = i - 1
    }
    return {"kind": "segment", "tree": tree, "size": n}
}

fn check(s) {
    if type_of(s) != "dict" or s["kind"] != "segment" { g.fail("segment_tree", "expected a segment tree") }
    return s
}

export fn query(s, left, right) {
    let state = check(s)
    let n = state["size"]
    var low = left + n
    var high = right + n
    var total = 0
    while low < high {
        if low % 2 == 1 { total = total + state["tree"][low]; low = low + 1 }
        if high % 2 == 1 { high = high - 1; total = total + state["tree"][high] }
        low = int(low / 2)
        high = int(high / 2)
    }
    return total
}

export fn update(s, at, value) {
    let state = check(s)
    var i = at + state["size"]
    state["tree"][i] = value
    i = int(i / 2)
    while i > 0 {
        state["tree"][i] = state["tree"][i * 2] + state["tree"][i * 2 + 1]
        i = int(i / 2)
    }
    return state
}
''', [
    case("segment tree sums a range", eq("m.query(m.build([1, 2, 3, 4]), 1, 3)", "5")),
    case("segment tree sums everything", eq("m.query(m.build([1, 2, 3]), 0, 3)", "6")),
    case("segment tree updates a leaf", eq("m.query(m.update(m.build([1, 2, 3]), 0, 10), 0, 3)", "15")),
    case("segment tree sums an empty range", eq("m.query(m.build([1, 2]), 1, 1)", "0")),
])

MODULES["fenwick"] = ("prefix sums with point updates",
"""A Fenwick tree stores partial sums in a list where index `i` covers the
range that ends at `i` and has the length of its lowest set bit. `add`
walks up, `prefix` walks down, and a range is the difference of two
prefixes.""",
'''export fn new(size) {
    g.need_int("fenwick", "size", size)
    var tree = []
    var i = 0
    while i <= size { tree.push(0); i = i + 1 }
    return {"kind": "fenwick", "tree": tree, "size": size}
}

fn check(f) {
    if type_of(f) != "dict" or f["kind"] != "fenwick" { g.fail("fenwick", "expected a fenwick tree") }
    return f
}

export fn add(f, at, value) {
    let state = check(f)
    var i = at + 1
    while i <= state["size"] {
        state["tree"][i] = state["tree"][i] + value
        i = i + (i & (0 - i))
    }
    return state
}

export fn prefix(f, count) {
    let state = check(f)
    var total = 0
    var i = count
    while i > 0 {
        total = total + state["tree"][i]
        i = i - (i & (0 - i))
    }
    return total
}

export fn range(f, left, right) {
    return prefix(f, right) - prefix(f, left)
}

export fn from_list(values) {
    let state = new(len(values))
    var i = 0
    while i < len(values) { add(state, i, values[i]); i = i + 1 }
    return state
}
''', [
    case("fenwick sums a prefix", eq("m.prefix(m.from_list([1, 2, 3, 4]), 2)", "3")),
    case("fenwick sums a range", eq("m.range(m.from_list([1, 2, 3, 4]), 1, 4)", "9")),
    case("fenwick updates a point", eq("m.prefix(m.add(m.from_list([1, 2]), 1, 10), 2)", "13")),
    case("fenwick prefixes nothing", eq("m.prefix(m.from_list([1, 2]), 0)", "0")),
])

MODULES["union_find"] = ("disjoint sets with path compression",
"""Every set has a representative; `find` walks to it and compresses the
path, `union` joins two sets by size. `connected` is the question the
structure exists to answer in almost constant time.""",
'''export fn new(size) {
    g.need_int("union_find", "size", size)
    var parent = []
    var weight = []
    var i = 0
    while i < size { parent.push(i); weight.push(1); i = i + 1 }
    return {"kind": "uf", "parent": parent, "weight": weight, "count": size}
}

fn check(u) {
    if type_of(u) != "dict" or u["kind"] != "uf" { g.fail("union_find", "expected a union-find") }
    return u
}

export fn find(u, value) {
    let state = check(u)
    var root = value
    while state["parent"][root] != root { root = state["parent"][root] }
    var at = value
    while state["parent"][at] != root {
        let next = state["parent"][at]
        state["parent"][at] = root
        at = next
    }
    return root
}

export fn union(u, left, right) {
    let state = check(u)
    let a = find(state, left)
    let b = find(state, right)
    if a == b { return state }
    if state["weight"][a] < state["weight"][b] {
        state["parent"][a] = b
        state["weight"][b] = state["weight"][b] + state["weight"][a]
    } else {
        state["parent"][b] = a
        state["weight"][a] = state["weight"][a] + state["weight"][b]
    }
    state["count"] = state["count"] - 1
    return state
}

export fn connected(u, left, right) {
    return find(u, left) == find(u, right)
}

export fn count(u) {
    return check(u)["count"]
}
''', [
    case("union_find joins two sets", eq("m.connected(m.union(m.new(4), 0, 1), 0, 1)", "true")),
    case("union_find keeps strangers apart", eq("m.connected(m.new(4), 0, 1)", "false")),
    case("union_find counts sets", eq("m.count(m.union(m.new(4), 0, 1))", "3")),
    case("union_find finds a root", eq("m.find(m.new(3), 2)", "2")),
])

MODULES["lru_cache"] = ("a bounded cache that evicts the least recently used",
"""A dictionary of keys to values plus a list that records the order of use.
`get` moves the key to the young end; `put` evicts from the old end when the
cache is over capacity.""",
'''export fn new(capacity) {
    g.need_int("lru", "capacity", capacity)
    if capacity < 1 { g.fail("lru", "capacity must be positive") }
    return {"kind": "lru", "capacity": capacity, "values": {}, "order": []}
}

fn check(c) {
    if type_of(c) != "dict" or c["kind"] != "lru" { g.fail("lru", "expected an lru cache") }
    return c
}

fn touch(state, key) {
    var out = []
    var i = 0
    while i < len(state["order"]) {
        if state["order"][i] != key { out.push(state["order"][i]) }
        i = i + 1
    }
    out.push(key)
    state["order"] = out
    return state
}

export fn get(c, key) {
    let state = check(c)
    if not state["values"].has(key) { return none() }
    touch(state, key)
    return some(state["values"].get(key))
}

export fn put(c, key, value) {
    let state = check(c)
    state["values"].set(key, value)
    touch(state, key)
    while len(state["order"]) > state["capacity"] {
        let oldest = state["order"][0]
        state["values"].remove(oldest)
        state["order"] = state["order"].slice(1, len(state["order"]))
    }
    return state
}

export fn len_of(c) {
    return len(check(c)["order"])
}

export fn keys(c) {
    return check(c)["order"].slice(0, len(check(c)["order"]))
}
''', [
    case("lru returns a stored value", eq('m.get(m.put(m.new(2), "a", 1), "a")', '{"some": 1}')),
    case("lru evicts the oldest", eq('m.len_of(m.put(m.put(m.put(m.new(2), "a", 1), "b", 2), "c", 3))', "2")),
    case("lru misses a key", eq('m.get(m.new(2), "x")', '{"none": null}')),
    case("lru keeps the newest keys", eq('m.keys(m.put(m.put(m.new(2), "a", 1), "b", 2))', "[\"a\", \"b\"]")),
])

MODULES["bloom_filter"] = ("a set that can say maybe",
"""A bit array and k hash positions. `add` sets k bits; `might_contain`
answers false only when a bit is missing. A false positive is possible, a
false negative is not, which is the whole contract.""",
'''export fn new(bits, hashes) {
    g.need_int("bloom", "bits", bits)
    g.need_int("bloom", "hashes", hashes)
    var slots = []
    var i = 0
    while i < bits { slots.push(false); i = i + 1 }
    return {"kind": "bloom", "slots": slots, "hashes": hashes, "count": 0}
}

fn check(b) {
    if type_of(b) != "dict" or b["kind"] != "bloom" { g.fail("bloom", "expected a bloom filter") }
    return b
}

fn hash_of(text, seed) {
    var value = seed
    var i = 0
    while i < len(text) {
        value = (value * 31 + ord(text[i])) % 1000000007
        i = i + 1
    }
    return value
}

fn positions(state, text) {
    var out = []
    var seed = 7
    var i = 0
    while i < state["hashes"] {
        out.push(hash_of(text, seed) % len(state["slots"]))
        seed = seed + 101
        i = i + 1
    }
    return out
}

export fn add(b, text) {
    let state = check(b)
    let spots = positions(state, str(text))
    var i = 0
    while i < len(spots) {
        if not state["slots"][spots[i]] { state["count"] = state["count"] + 1 }
        state["slots"][spots[i]] = true
        i = i + 1
    }
    return state
}

export fn might_contain(b, text) {
    let state = check(b)
    let spots = positions(state, str(text))
    var i = 0
    while i < len(spots) {
        if not state["slots"][spots[i]] { return false }
        i = i + 1
    }
    return true
}

export fn size_of(b) {
    return check(b)["count"]
}
''', [
    case("bloom finds what it added", eq('m.might_contain(m.add(m.new(64, 3), "abc"), "abc")', "true")),
    case("bloom rejects a stranger", eq('m.might_contain(m.new(64, 3), "abc")', "false")),
    case("bloom counts its bits", eq('m.size_of(m.add(m.new(64, 3), "abc"))', "3")),
])

MODULES["skip_list"] = ("a sorted list with express lanes",
"""Nodes carry a tower of forward pointers. The height of a new tower is
decided by hashing the key, so the structure is deterministic and a search
skips over whole runs instead of walking them.""",
'''fn level_for(key) {
    var value = 0
    var i = 0
    let text = str(key)
    while i < len(text) {
        value = (value * 131 + ord(text[i])) % 1000003
        i = i + 1
    }
    var level = 1
    while level < 8 and value % 2 == 0 {
        level = level + 1
        value = int(value / 2)
    }
    return level
}

export fn new() {
    return {"kind": "skip", "head": {"key": null, "next": [null]}, "level": 1, "size": 0}
}

fn check(s) {
    if type_of(s) != "dict" or s["kind"] != "skip" { g.fail("skip_list", "expected a skip list") }
    return s
}

export fn insert(s, key) {
    let state = check(s)
    let level = level_for(key)
    var node = {"key": key, "next": []}
    var i = 0
    while i < level { node["next"].push(null); i = i + 1 }
    var current = state["head"]
    var top = state["level"] - 1
    while top >= 0 {
        while current["next"][top] != null and current["next"][top]["key"] < key {
            current = current["next"][top]
        }
        if top < level {
            node["next"][top] = current["next"][top]
            current["next"][top] = node
        }
        top = top - 1
    }
    if level > state["level"] {
        while state["level"] < level {
            state["head"]["next"].push(node)
            state["level"] = state["level"] + 1
        }
    }
    state["size"] = state["size"] + 1
    return state
}

export fn contains(s, key) {
    let state = check(s)
    var current = state["head"]
    var top = state["level"] - 1
    while top >= 0 {
        while current["next"][top] != null and current["next"][top]["key"] < key {
            current = current["next"][top]
        }
        top = top - 1
    }
    current = current["next"][0]
    return current != null and current["key"] == key
}

export fn to_list(s) {
    let state = check(s)
    var out = []
    var current = state["head"]["next"][0]
    while current != null {
        out.push(current["key"])
        current = current["next"][0]
    }
    return out
}

export fn size_of(s) {
    return check(s)["size"]
}
''', [
    case("skip list finds a key", eq('m.contains(m.insert(m.new(), 5), 5)', "true")),
    case("skip list misses a key", eq('m.contains(m.insert(m.new(), 5), 4)', "false")),
    case("skip list stays sorted", eq('m.to_list(m.insert(m.insert(m.new(), 3), 1))', "[1, 3]")),
    case("skip list counts its keys", eq('m.size_of(m.insert(m.new(), 1))', "1")),
])

MODULES["bitset"] = ("a fixed set of small integers",
"""A list of booleans with the operations a set wants: `set`, `clear`,
`get`, `count`, `union`, `intersection`. It is not a packed word; it is
the readable version, and the one a test can print.""",
'''export fn new(size) {
    g.need_int("bitset", "size", size)
    var bits = []
    var i = 0
    while i < size { bits.push(false); i = i + 1 }
    return {"kind": "bitset", "bits": bits}
}

fn check(b) {
    if type_of(b) != "dict" or b["kind"] != "bitset" { g.fail("bitset", "expected a bitset") }
    return b
}

export fn set(b, at) {
    let state = check(b)
    state["bits"][at] = true
    return state
}

export fn clear(b, at) {
    let state = check(b)
    state["bits"][at] = false
    return state
}

export fn get(b, at) {
    return check(b)["bits"][at]
}

export fn count(b) {
    let bits = check(b)["bits"]
    var total = 0
    var i = 0
    while i < len(bits) {
        if bits[i] { total = total + 1 }
        i = i + 1
    }
    return total
}

export fn union(left, right) {
    let a = check(left)["bits"]
    let b = check(right)["bits"]
    let size = len(a)
    var out = new(size)
    var i = 0
    while i < size {
        if a[i] or b[i] { set(out, i) }
        i = i + 1
    }
    return out
}

export fn intersection(left, right) {
    let a = check(left)["bits"]
    let b = check(right)["bits"]
    let size = len(a)
    var out = new(size)
    var i = 0
    while i < size {
        if a[i] and b[i] { set(out, i) }
        i = i + 1
    }
    return out
}
''', [
    case("bitset sets a bit", eq("m.get(m.set(m.new(4), 2), 2)", "true")),
    case("bitset counts bits", eq("m.count(m.set(m.set(m.new(4), 1), 3))", "2")),
    case("bitset intersects", eq("m.count(m.intersection(m.set(m.new(4), 1), m.set(m.new(4), 1)))", "1")),
    case("bitset unions", eq("m.count(m.union(m.set(m.new(4), 1), m.set(m.new(4), 2)))", "2")),
])

MODULES["sparse_table"] = ("range minima in O(1) after O(n log n) work",
"""`table[k][i]` is the minimum of the 2^k values starting at `i`. A range
minimum is the smaller of the two blocks that cover the range, which is
why the query needs no loop.""",
'''export fn build(values) {
    let n = len(values)
    var table = [values.slice(0, n)]
    var width = 1
    while width * 2 <= n {
        let prev = table[len(table) - 1]
        var row = []
        var i = 0
        while i + width * 2 <= n {
            let left = prev[i]
            let right = prev[i + width]
            if right < left { row.push(right) } else { row.push(left) }
            i = i + 1
        }
        table.push(row)
        width = width * 2
    }
    return {"kind": "sparse", "table": table, "size": n}
}

fn check(s) {
    if type_of(s) != "dict" or s["kind"] != "sparse" { g.fail("sparse_table", "expected a sparse table") }
    return s
}

fn log2(value) {
    var power = 0
    var v = value
    while v > 1 { v = int(v / 2); power = power + 1 }
    return power
}

export fn query(s, left, right) {
    let state = check(s)
    let width = right - left
    if width <= 0 { g.fail("sparse_table", "the range must not be empty") }
    let k = log2(width)
    let row = state["table"][k]
    let a = row[left]
    let b = row[right - (1 << k)]
    if b < a { return b }
    return a
}
''', [
    case("sparse table finds a range minimum", eq("m.query(m.build([5, 2, 8, 1, 9]), 1, 4)", "1")),
    case("sparse table handles one value", eq("m.query(m.build([7]), 0, 1)", "7")),
    case("sparse table handles a prefix", eq("m.query(m.build([4, 3, 2]), 0, 2)", "3")),
])

MODULES["linked_list"] = ("a list of nodes, not an array",
"""Each node holds a value and a pointer to the next node. `push_front` is
O(1), which is the operation an array is worst at; `to_list` walks the
chain and is how every test reads the result.""",
'''export fn new() {
    return {"kind": "linked", "head": null, "size": 0}
}

fn check(l) {
    if type_of(l) != "dict" or l["kind"] != "linked" { g.fail("linked_list", "expected a linked list") }
    return l
}

export fn push_front(l, value) {
    let state = check(l)
    state["head"] = {"value": value, "next": state["head"]}
    state["size"] = state["size"] + 1
    return state
}

export fn push_back(l, value) {
    let state = check(l)
    let node = {"value": value, "next": null}
    if state["head"] == null {
        state["head"] = node
    } else {
        var current = state["head"]
        while current["next"] != null { current = current["next"] }
        current["next"] = node
    }
    state["size"] = state["size"] + 1
    return state
}

export fn remove(l, value) {
    let state = check(l)
    if state["head"] == null { return state }
    if state["head"]["value"] == value {
        state["head"] = state["head"]["next"]
        state["size"] = state["size"] - 1
        return state
    }
    var current = state["head"]
    while current["next"] != null {
        if current["next"]["value"] == value {
            current["next"] = current["next"]["next"]
            state["size"] = state["size"] - 1
            return state
        }
        current = current["next"]
    }
    return state
}

export fn to_list(l) {
    var out = []
    var current = check(l)["head"]
    while current != null {
        out.push(current["value"])
        current = current["next"]
    }
    return out
}

export fn len_of(l) {
    return check(l)["size"]
}
''', [
    case("linked list pushes at the front", eq('m.to_list(m.push_front(m.push_front(m.new(), 1), 2))', "[2, 1]")),
    case("linked list pushes at the back", eq('m.to_list(m.push_back(m.push_back(m.new(), 1), 2))', "[1, 2]")),
    case("linked list removes a value", eq('m.to_list(m.remove(m.push_back(m.push_back(m.new(), 1), 2), 1))', "[2]")),
    case("linked list counts its nodes", eq("m.len_of(m.push_back(m.new(), 1))", "1")),
])

MODULES["counter"] = ("count how often each value appears",
"""A dictionary from value to count, plus the questions a frequency table
gets asked: the total, the distinct values, and the most common ones in
order.""",
'''export fn new() {
    return {"kind": "counter", "counts": {}, "total": 0}
}

fn check(c) {
    if type_of(c) != "dict" or c["kind"] != "counter" { g.fail("counter", "expected a counter") }
    return c
}

export fn add(c, value, times = 1) {
    let state = check(c)
    if state["counts"].has(value) {
        state["counts"].set(value, state["counts"].get(value) + times)
    } else {
        state["counts"].set(value, times)
    }
    state["total"] = state["total"] + times
    return state
}

export fn count_of(c, value) {
    let state = check(c)
    if not state["counts"].has(value) { return 0 }
    return state["counts"].get(value)
}

export fn total(c) {
    return check(c)["total"]
}

export fn distinct(c) {
    return len(check(c)["counts"])
}

export fn most_common(c, limit) {
    let state = check(c)
    var pairs = []
    for key in state["counts"] {
        pairs.push([key, state["counts"].get(key)])
    }
    pairs.sort_by(fn(pair) { return 0 - pair[1] })
    if limit < len(pairs) { return pairs.slice(0, limit) }
    return pairs
}
''', [
    case("counter counts repeats", eq('m.count_of(m.add(m.add(m.new(), "a"), "a"), "a")', "2")),
    case("counter totals its adds", eq('m.total(m.add(m.new(), "a", 3))', "3")),
    case("counter counts distinct values", eq('m.distinct(m.add(m.add(m.new(), "a"), "b"))', "2")),
    case("counter ranks the common values", eq('m.most_common(m.add(m.add(m.new(), "b"), "a", 2), 1)', "[[\"a\", 2]]")),
])

MODULES["multiset"] = ("a set that remembers how many",
"""Values may repeat. `add` raises a count, `remove` lowers it and deletes
the value at zero, and `unique` lists the distinct values.""",
'''export fn new() {
    return {"kind": "multiset", "counts": {}, "size": 0}
}

fn check(s) {
    if type_of(s) != "dict" or s["kind"] != "multiset" { g.fail("multiset", "expected a multiset") }
    return s
}

export fn add(s, value) {
    let state = check(s)
    if state["counts"].has(value) {
        state["counts"].set(value, state["counts"].get(value) + 1)
    } else {
        state["counts"].set(value, 1)
    }
    state["size"] = state["size"] + 1
    return state
}

export fn remove(s, value) {
    let state = check(s)
    if not state["counts"].has(value) { return state }
    let left = state["counts"].get(value) - 1
    if left <= 0 { state["counts"].remove(value) } else { state["counts"].set(value, left) }
    state["size"] = state["size"] - 1
    return state
}

export fn count_of(s, value) {
    let state = check(s)
    if not state["counts"].has(value) { return 0 }
    return state["counts"].get(value)
}

export fn unique(s) {
    return check(s)["counts"].keys()
}

export fn len_of(s) {
    return check(s)["size"]
}
''', [
    case("multiset counts repeats", eq('m.count_of(m.add(m.add(m.new(), 1), 1), 1)', "2")),
    case("multiset removes one", eq('m.count_of(m.remove(m.add(m.new(), 1), 1), 1)', "0")),
    case("multiset lists unique values", eq('m.unique(m.add(m.add(m.new(), 1), 1))', "[1]")),
    case("multiset counts its size", eq("m.len_of(m.add(m.new(), 1))", "1")),
])

MODULES["interval_set"] = ("a set of ranges that merges what touches",
"""Intervals are `[start, end)` pairs. `add` inserts one and merges every
overlap or touch; `contains` asks whether a value is inside any interval.
The list stays sorted and disjoint.""",
'''export fn new() {
    return {"kind": "intervals", "items": []}
}

fn check(s) {
    if type_of(s) != "dict" or s["kind"] != "intervals" { g.fail("interval_set", "expected an interval set") }
    return s
}

export fn add(s, start, end) {
    let state = check(s)
    if end <= start { g.fail("interval_set", "an interval must have positive width") }
    var out = []
    var low = start
    var high = end
    var i = 0
    while i < len(state["items"]) {
        let item = state["items"][i]
        if item[1] < low or high < item[0] {
            out.push(item)
        } else {
            if item[0] < low { low = item[0] }
            if high < item[1] { high = item[1] }
        }
        i = i + 1
    }
    out.push([low, high])
    out.sort_by(fn(item) { return item[0] })
    state["items"] = out
    return state
}

export fn contains(s, value) {
    let items = check(s)["items"]
    var i = 0
    while i < len(items) {
        if items[i][0] <= value and value < items[i][1] { return true }
        i = i + 1
    }
    return false
}

export fn to_list(s) {
    return check(s)["items"].slice(0, len(check(s)["items"]))
}

export fn total_width(s) {
    let items = check(s)["items"]
    var total = 0
    var i = 0
    while i < len(items) {
        total = total + (items[i][1] - items[i][0])
        i = i + 1
    }
    return total
}
''', [
    case("intervals merge an overlap", eq('m.to_list(m.add(m.add(m.new(), 0, 5), 3, 8))', "[[0, 8]]")),
    case("intervals keep strangers apart", eq('m.to_list(m.add(m.add(m.new(), 0, 1), 3, 4))', "[[0, 1], [3, 4]]")),
    case("intervals contain a value", eq("m.contains(m.add(m.new(), 2, 5), 3)", "true")),
    case("intervals sum their width", eq("m.total_width(m.add(m.new(), 1, 4))", "3")),
])

MODULES["graph_adjacency"] = ("a graph as neighbour lists",
"""Nodes are keys and edges are values in a dictionary of lists. `bfs` and
`dfs` return the order they reached the nodes; `has_path` stops as soon as
it finds one.""",
'''export fn new() {
    return {"kind": "graph", "edges": {}, "directed": false}
}

fn check(g) {
    if type_of(g) != "dict" or g["kind"] != "graph" { g.fail("graph_adjacency", "expected a graph") }
    return g
}

export fn add_node(g, node) {
    let state = check(g)
    if not state["edges"].has(node) { state["edges"].set(node, []) }
    return state
}

export fn add_edge(g, left, right) {
    let state = check(g)
    add_node(state, left)
    add_node(state, right)
    if not state["edges"].get(left).contains(right) { state["edges"].get(left).push(right) }
    if not state["directed"] and not state["edges"].get(right).contains(left) {
        state["edges"].get(right).push(left)
    }
    return state
}

export fn neighbors(g, node) {
    let state = check(g)
    if not state["edges"].has(node) { return [] }
    return state["edges"].get(node).slice(0, len(state["edges"].get(node)))
}

export fn bfs(g, start) {
    let state = check(g)
    var seen = {}
    var order = []
    var queue = [start]
    seen.set(start, true)
    var at = 0
    while at < len(queue) {
        let node = queue[at]
        at = at + 1
        order.push(node)
        let next = neighbors(state, node)
        var i = 0
        while i < len(next) {
            if not seen.has(next[i]) {
                seen.set(next[i], true)
                queue.push(next[i])
            }
            i = i + 1
        }
    }
    return order
}

fn visit(g, node, seen, order) {
    if seen.has(node) { return order }
    seen.set(node, true)
    order.push(node)
    let next = neighbors(g, node)
    var i = 0
    while i < len(next) {
        visit(g, next[i], seen, order)
        i = i + 1
    }
    return order
}

export fn dfs(g, start) {
    return visit(check(g), start, {}, [])
}

export fn has_path(g, start, goal) {
    let order = bfs(g, start)
    return order.contains(goal)
}
''', [
    case("graph walks breadth first", eq('m.bfs(m.add_edge(m.add_edge(m.new(), 1, 2), 2, 3), 1)', "[1, 2, 3]")),
    case("graph walks depth first", eq('m.dfs(m.add_edge(m.new(), 1, 2), 1)', "[1, 2]")),
    case("graph finds a path", eq('m.has_path(m.add_edge(m.new(), 1, 2), 1, 2)', "true")),
    case("graph lists neighbours", eq('m.neighbors(m.add_edge(m.new(), 1, 2), 1)', "[2]")),
])

MODULES["graph_matrix"] = ("a graph as a square of booleans",
"""A dense graph: `matrix[i][j]` is true when there is an edge. It costs
n^2 space and answers an edge question in one index, which is the right
trade for a small, dense graph.""",
'''export fn new(size) {
    g.need_int("graph_matrix", "size", size)
    var rows = []
    var i = 0
    while i < size {
        var row = []
        var j = 0
        while j < size { row.push(false); j = j + 1 }
        rows.push(row)
        i = i + 1
    }
    return {"kind": "matrix_graph", "rows": rows, "size": size, "edges": 0}
}

fn check(g) {
    if type_of(g) != "dict" or g["kind"] != "matrix_graph" { g.fail("graph_matrix", "expected a matrix graph") }
    return g
}

export fn add_edge(g, left, right) {
    let state = check(g)
    if not state["rows"][left][right] { state["edges"] = state["edges"] + 1 }
    state["rows"][left][right] = true
    state["rows"][right][left] = true
    return state
}

export fn has_edge(g, left, right) {
    return check(g)["rows"][left][right]
}

export fn neighbors(g, node) {
    let state = check(g)
    var out = []
    var i = 0
    while i < state["size"] {
        if state["rows"][node][i] { out.push(i) }
        i = i + 1
    }
    return out
}

export fn degree(g, node) {
    return len(neighbors(g, node))
}

export fn edge_count(g) {
    return check(g)["edges"]
}
''', [
    case("matrix graph stores an edge", eq("m.has_edge(m.add_edge(m.new(3), 0, 2), 0, 2)", "true")),
    case("matrix graph is symmetric", eq("m.has_edge(m.add_edge(m.new(3), 0, 2), 2, 0)", "true")),
    case("matrix graph lists neighbours", eq("m.neighbors(m.add_edge(m.new(3), 1, 2), 1)", "[2]")),
    case("matrix graph counts edges", eq("m.edge_count(m.add_edge(m.new(3), 0, 1))", "1")),
])

MODULES["monotonic_stack"] = ("the next greater value for every position",
"""A stack of indices whose values only decrease. When a larger value
arrives it pops every index that was waiting for it, so each index is
pushed and popped once and the whole pass is O(n).""",
'''export fn next_greater(values) {
    var out = []
    var i = 0
    while i < len(values) { out.push(-1); i = i + 1 }
    var stack = []
    i = 0
    while i < len(values) {
        while len(stack) > 0 and values[stack[len(stack) - 1]] < values[i] {
            out[stack.pop()] = i
        }
        stack.push(i)
        i = i + 1
    }
    return out
}

export fn previous_greater(values) {
    var out = []
    var i = 0
    while i < len(values) { out.push(-1); i = i + 1 }
    var stack = []
    i = 0
    while i < len(values) {
        while len(stack) > 0 and values[stack[len(stack) - 1]] <= values[i] {
            stack.pop()
        }
        if len(stack) > 0 { out[i] = stack[len(stack) - 1] }
        stack.push(i)
        i = i + 1
    }
    return out
}

export fn next_smaller(values) {
    var out = []
    var i = 0
    while i < len(values) { out.push(-1); i = i + 1 }
    var stack = []
    i = 0
    while i < len(values) {
        while len(stack) > 0 and values[i] < values[stack[len(stack) - 1]] {
            out[stack.pop()] = i
        }
        stack.push(i)
        i = i + 1
    }
    return out
}
''', [
    case("next_greater finds the next larger index", eq("m.next_greater([2, 1, 3])", "[2, 2, -1]")),
    case("previous_greater finds the earlier larger index", eq("m.previous_greater([2, 1, 3])", "[-1, 0, -1]")),
    case("next_smaller finds the next smaller index", eq("m.next_smaller([3, 1, 2])", "[1, -1, -1]")),
])


def modules():
    for name, (summary, doc, body, tests) in MODULES.items():
        yield Module(path="data/" + name, summary=summary, doc=doc, code=G + body, tests=tests)
