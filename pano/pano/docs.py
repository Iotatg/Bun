"""Docstrings for the Pano standard library.

The registry is mirrored in `selfhost/docs.pn`; the parity suite checks
that both describe the same symbols.  Every entry has the same shape:

    "name": {
        "signature": "name(args: types) -> result",
        "summary":   one line,
        "details":   optional paragraph,
        "example":   optional runnable Pano program,
    }

An example is executed by `pano test --doc`, so it must not touch the
network or the filesystem.
"""

DOCS = {
    "__method": {
        "signature": "__method(fn: fn) -> fn",
        "summary": "Mark a function stored in a dictionary so it receives the dictionary as its first argument.",
    },
    "generator_result": {
        "signature": "generator_result(gen: any) -> any",
        "summary": "Return the final value returned by a finished generator, or null.",
    },
    "pl_abhi": {
        "signature": "pl_abhi() -> int",
        "summary": "Return the current virtual clock tick in Palan.",
    },
    "pl_avadhi": {
        "signature": "pl_avadhi(ticks: int) -> int",
        "summary": "Set a deadline budget in virtual ticks for the current Palan task.",
    },
    "pl_chunav": {
        "signature": "pl_chunav(bound: int) -> int",
        "summary": "Draw a deterministic seeded integer below bound in Palan.",
    },
    "pl_jaanch": {
        "signature": "pl_jaanch() -> int",
        "summary": "Check the current Palan task deadline and return remaining ticks.",
    },
    "pl_jokhim": {
        "signature": "pl_jokhim() -> bool",
        "summary": "Decide deterministically whether a declared Palan fault fires.",
    },
    "pl_note": {
        "signature": "pl_note(text: string) -> null",
        "summary": "Record a trace note in the Palan simulation report.",
    },
    "pl_report": {
        "signature": "pl_report() -> dict",
        "summary": "Return the Palan simulation report as a dictionary.",
    },
    "pl_sankat": {
        "signature": "pl_sankat(probability: float) -> float",
        "summary": "Set the fault-injection probability for the Palan simulator.",
    },
    "pl_sona": {
        "signature": "pl_sona(ticks: int) -> int",
        "summary": "Sleep on the Palan virtual clock for the given number of ticks.",
    },
    "sv_ajna": {
        "signature": "sv_ajna() -> null",
        "summary": "Yield control at a Samanvay scheduling checkpoint.",
    },
    "sv_band": {
        "signature": "sv_band(channel: dict) -> null",
        "summary": "Close a Samanvay channel.",
    },
    "sv_beej": {
        "signature": "sv_beej(seed: int) -> int",
        "summary": "Start the Samanvay deterministic scheduler with the given seed.",
    },
    "sv_bhej": {
        "signature": "sv_bhej(channel: dict, value: any) -> null",
        "summary": "Send a value on a Samanvay channel.",
    },
    "sv_chhod": {
        "signature": "sv_chhod(lock: dict) -> null",
        "summary": "Release a Samanvay lock.",
    },
    "sv_chhodo": {
        "signature": "sv_chhodo(task: dict) -> null",
        "summary": "Cancel a Samanvay task cooperatively.",
    },
    "sv_kanal": {
        "signature": "sv_kanal(capacity: int = 0) -> dict",
        "summary": "Create a Samanvay channel for task communication.",
    },
    "sv_kary": {
        "signature": "sv_kary(fn: fn, name: string = '', args: list = []) -> dict",
        "summary": "Spawn a task under the Samanvay deterministic scheduler.",
    },
    "sv_le": {
        "signature": "sv_le(channel: dict) -> any",
        "summary": "Receive a value from a Samanvay channel.",
    },
    "sv_likh": {
        "signature": "sv_likh(cell: dict, value: any) -> null",
        "summary": "Write to a Samanvay shared cell with happens-before tracking.",
    },
    "sv_mel": {
        "signature": "sv_mel(task: dict) -> any",
        "summary": "Join a Samanvay task and return its result.",
    },
    "sv_padh": {
        "signature": "sv_padh(cell: dict) -> any",
        "summary": "Read a Samanvay shared cell with happens-before tracking.",
    },
    "sv_pakad": {
        "signature": "sv_pakad(lock: dict) -> null",
        "summary": "Acquire a Samanvay lock with deadlock-cycle detection.",
    },
    "sv_sajha": {
        "signature": "sv_sajha(initial: any, name: string = '') -> dict",
        "summary": "Create a Samanvay shared cell tracked for data races.",
    },
    "sv_tal": {
        "signature": "sv_tal() -> dict",
        "summary": "Create a Samanvay lock.",
    },
    "sv_trace": {
        "signature": "sv_trace() -> dict",
        "summary": "Return the Samanvay scheduler trace and race report.",
    },
    "append_file": {
        "signature": "append_file(path: string, data: string)",
        "summary": "Append text to a file, creating it when needed.",
        "example": "append_file(\"out.txt\", \"line\\n\")\n",
    },
    "args": {
        "signature": "args() -> list",
        "summary": "Return the command line arguments of the program.",
        "details": "The first element is the script path.",
    },
    "aes_ctr_crypt": {
        "signature": "aes_ctr_crypt(data: list, key: list, iv: list) -> list",
        "summary": "Encrypt data with AES in counter mode.",
        "details": "The counter is the whole 16 byte block, counted up in big "
                   "endian. The mode is its own inverse, so the same function "
                   "both encrypts and decrypts.",
        "example": "var key = utf8_bytes(\"0123456789abcdef0123456789abcdef\")\n"
                   "var iv = utf8_bytes(\"fedcba9876543210\")\n"
                   "var data = utf8_bytes(\"0123456789abcdef\")\n"
                   "print(utf8_string(aes_ctr_crypt(aes_ctr_crypt(data, key, iv), key, iv)))\n",
    },
    "aes_ige_decrypt": {
        "signature": "aes_ige_decrypt(data: list, key: list, iv: list) -> list",
        "summary": "Decrypt data with AES in IGE mode.",
        "details": "The data length has to be a multiple of 16 bytes.",
        "example": "var key = utf8_bytes(\"0123456789abcdef0123456789abcdef\")\n"
                   "var iv = utf8_bytes(\"fedcba9876543210fedcba9876543210\")\n"
                   "var data = utf8_bytes(\"0123456789abcdef\")\n"
                   "print(utf8_string(aes_ige_decrypt(aes_ige_encrypt(data, key, iv), key, iv)))\n",
    },
    "aes_ige_encrypt": {
        "signature": "aes_ige_encrypt(data: list, key: list, iv: list) -> list",
        "summary": "Encrypt data with AES in IGE mode.",
        "details": "The data length has to be a multiple of 16 bytes.",
        "example": "var key = utf8_bytes(\"0123456789abcdef0123456789abcdef\")\n"
                   "var iv = utf8_bytes(\"fedcba9876543210fedcba9876543210\")\n"
                   "var data = utf8_bytes(\"0123456789abcdef\")\n"
                   "print(aes_ige_encrypt(data, key, iv).len())\n",
    },
    "bytes_append": {
        "signature": "bytes_append(data: list, payload: list) -> int",
        "summary": "Append a list of byte values to another list of byte values.",
        "details": "The first list grows in place, so the caller keeps the same "
                   "list. The result holds the number of the bytes that were "
                   "appended.",
        "example": "var data = utf8_bytes(\"01\")\n"
                   "bytes_append(data, utf8_bytes(\"23\"))\n"
                   "print(utf8_string(data))\n",
    },
    "bytes_slice": {
        "signature": "bytes_slice(data: list, start: int, end: int) -> list",
        "summary": "Take a part of a list of byte values.",
        "details": "The part begins at the start and ends before the end. An end "
                   "beyond the length of the data is held at the length.",
        "example": "var data = utf8_bytes(\"0123456789\")\n"
                   "print(utf8_string(bytes_slice(data, 2, 5)))\n",
    },
    "pano:ai": {
        "signature": "pano:ai",
        "summary": "The model stack: layers, attention, models, losses, "
                   "training and tokenisers.",
        "details": "A model is a dictionary with the weights, the layers and the "
                   "seed it was trained with. The gradient is the reverse-mode "
                   "tape of pano:tensor, and the random generator is seeded, so a "
                   "training run is the same on every machine. The attention and "
                   "the block of a transformer are layers of this stack, so a "
                   "transformer trains with one backward pass.",
        "example": "import { word_tokenizer } from \"pano:ai\"\n"
                   "let t = word_tokenizer(\"the cat sat\")\n"
                   "print(str(t[\"ids\"].len()))\n",
    },
    "pano:game": {
        "signature": "pano:game",
        "summary": "The game engine core: vectors, shapes, collisions and the loop.",
        "details": "The simulation advances in steps of a fixed size, so a replay "
                   "of the same inputs is the same every time.",
        "example": "import { vec2, vec2_add } from \"pano:game\"\n"
                   "print(str(vec2_add(vec2(1.0, 2.0), vec2(3.0, 4.0))[0]))\n",
    },
    "pano:math": {
        "signature": "pano:math",
        "summary": "The mathematics of the language: the square root, the "
                   "exponential, the logarithm, the circle and the rounding.",
        "details": "The module is written in Pano, so a program that uses the "
                   "mathematics needs nothing but the language. The argument is "
                   "made small, a series is summed, and the result is put back "
                   "together; the answer is right to about fifteen digits.",
        "example": "import { sqrt, pi } from \"pano:math\"\n"
                   "print(sqrt(2.0))\n"
                   "print(pi)\n",
    },
    "pano:sec": {
        "signature": "pano:sec",
        "summary": "The security layer: the capability manifest and the sandbox.",
        "details": "A manifest grants, it does not forbid. A capability that is "
                   "not named is not allowed.",
        "example": "import { capability } from \"pano:sec\"\n"
                   "let m = capability({ \"net\": [\"example.com\"] })\n"
                   "print(str(m[\"net\"].len()))\n",
    },
    "pano:tensor": {
        "signature": "pano:tensor",
        "summary": "The numerical core: tensors, matrix products and a tape.",
        "details": "A tensor is a plain dictionary with a flat list of numbers and "
                   "a shape. The reductions use a fixed order, so the same tensor "
                   "gives the same number on every run.",
        "example": "import { tensor, shape_str } from \"pano:tensor\"\n"
                   "print(shape_str(tensor([[1.0, 2.0], [3.0, 4.0]])))\n",
    },
    "pano:web": {
        "signature": "pano:web",
        "summary": "The web stack: the router, the templates and the HTTP server.",
        "details": "The value of a template is escaped, so a value that comes from "
                   "a user can never become markup.",
        "example": "import { html } from \"pano:web\"\n"
                   "print(html(\"<p>{{ name }}</p>\", { \"name\": \"pano\" }))\n",
    },
    "chr": {
        "signature": "chr(code: int) -> string",
        "summary": "Return the character for a Unicode code point.",
        "example": "print(chr(65))\n",
    },
    "dump": {
        "signature": "dump(value: any) -> string",
        "summary": "Render a value as canonical JSON with sorted keys.",
        "details": "Secrets are redacted.",
        "example": "print(dump({\"b\": 1, \"a\": 2}))\n",
    },
    "ends_with": {
        "signature": "ends_with(text: string, suffix: string) -> bool",
        "summary": "Report whether a string ends with a suffix.",
        "example": "print(ends_with(\"pano\", \"un\"))\n",
    },
    "exec": {
        "signature": "exec(command: list, timeout: number) -> dict",
        "summary": "Run a command and return its status, stdout and stderr.",
        "details": "The timeout is optional and counts the seconds the command may run.",
        "example": "var result = exec([\"echo\", \"hi\"], 10)\nprint(result[\"status\"])\n",
    },
    "installed_languages": {
        "signature": "installed_languages() -> list",
        "summary": "The languages of this machine a Pano program can call.",
        "example": "print(installed_languages())\n",
    },
    "run_language": {
        "signature": "run_language(language: string, code: string, args: list, timeout: number) -> dict",
        "summary": "Run a piece of code in another language and return its answer.",
        "details": "The answer carries ok, status, stdout, stderr and seconds. Compiled languages (c, cpp, rust, go, java) are built once and cached. See the languages of the machine with installed_languages().",
        "example": "let answer = run_language(\"python\", \"print(6 * 7)\")\nprint(answer[\"stdout\"])\n",
    },
    "regex_match": {
        "signature": "regex_match(pattern: string, text: string) -> bool",
        "summary": "True when the whole text matches the pattern.",
    },
    "regex_search": {
        "signature": "regex_search(pattern: string, text: string) -> string",
        "summary": "The first piece of the text that matches, or null.",
    },
    "regex_findall": {
        "signature": "regex_findall(pattern: string, text: string) -> list",
        "summary": "Every piece of the text that matches.",
    },
    "regex_replace": {
        "signature": "regex_replace(pattern: string, replacement: string, text: string) -> string",
        "summary": "Replace every match of the pattern in the text.",
    },
    "regex_groups": {
        "signature": "regex_groups(pattern: string, text: string) -> list",
        "summary": "The capture groups of the first match, or null.",
    },
    "csv_parse": {
        "signature": "csv_parse(text: string) -> list",
        "summary": "The rows of a CSV table as lists of cells.",
    },
    "csv_build": {
        "signature": "csv_build(rows: list) -> string",
        "summary": "A CSV table built from rows of cells.",
    },
    "html_escape": {
        "signature": "html_escape(text: string) -> string",
        "summary": "Turn the markup characters of a text into entities.",
    },
    "html_unescape": {
        "signature": "html_unescape(text: string) -> string",
        "summary": "Turn the entities of a text back into characters.",
    },
    "split_lines": {
        "signature": "split_lines(text: string) -> list",
        "summary": "The lines of a text, without the line ends.",
    },
    "slugify": {
        "signature": "slugify(text: string) -> string",
        "summary": "A text turned into a url-friendly slug.",
    },
    "gcd": {
        "signature": "gcd(a: int, b: int) -> int",
        "summary": "The greatest common divisor.",
    },
    "lcm": {
        "signature": "lcm(a: int, b: int) -> int",
        "summary": "The least common multiple.",
    },
    "factorial": {
        "signature": "factorial(n: int) -> int",
        "summary": "The product of 1 to n.",
    },
    "clamp": {
        "signature": "clamp(value: number, low: number, high: number) -> number",
        "summary": "The value kept inside the bounds.",
    },
    "sign": {
        "signature": "sign(value: number) -> int",
        "summary": "-1, 0 or 1.",
    },
    "now_ms": {
        "signature": "now_ms() -> int",
        "summary": "The time of the machine in milliseconds.",
    },
    "uuid": {
        "signature": "uuid() -> string",
        "summary": "A fresh random UUID (version 4).",
    },
    "crc32": {
        "signature": "crc32(data: any) -> int",
        "summary": "The CRC-32 checksum of a text or bytes.",
    },
    "file_size": {
        "signature": "file_size(path: string) -> int",
        "summary": "The size of a file in bytes, or null when it is not there.",
    },
    "rea_analyze": {
        "signature": "rea_analyze(path: string) -> dict",
        "summary": "The overview REA builds of any binary.",
    },
    "rea_exports": {
        "signature": "rea_exports(path: string) -> string",
        "summary": "The exported functions REA finds in a binary.",
    },
    "rea_decompile": {
        "signature": "rea_decompile(path: string, procedure: string) -> string",
        "summary": "The decompiled code of one procedure of a binary.",
    },
    "exit": {
        "signature": "exit(code: int)",
        "summary": "Stop the program with an exit code.",
    },
    "enum": {
        "signature": "enum Name { Variant, Variant(type, ...), ... }",
        "summary": "A named choice: one value of a set of variants.",
        "details": "A variant holds no fields or a fixed number of fields, like a struct. The name of the enum is not a value: a variant picks its fields, and the variant is the value. A match pattern binds the fields of a variant and answers for the variant alone.",
        "example": "enum Color {\n    Red\n    Green\n    Blue\n}\n\nlet c = Color.Green\nmatch c {\n    Color.Red => print(\"warm\")\n    Color.Green => print(\"cool\")\n    Color.Blue => print(\"deep\")\n}\n",
    },
    "eval": {
        "signature": "eval(source: string) -> any",
        "summary": "Run a piece of Pano source and return the value of its last expression.",
        "details": "The source is checked before it runs, so a name that does not exist is an error. The source runs in a fresh scope with the builtins available; the variables of the caller are not visible.",
        "example": "print(eval(\"1 + 1\"))\n",
    },
    "ffi_load": {
        "signature": "ffi_load(module: string) -> dict",
        "summary": "Load an allow-listed standard library module for FFI.",
    },
    "file_exists": {
        "signature": "file_exists(path: string) -> bool",
        "summary": "Report whether a path exists.",
    },
    "float": {
        "signature": "float(value: any) -> float",
        "summary": "Convert a value to a float.",
        "example": "print(float(\"1.5\"))\n",
    },
    "getenv": {
        "signature": "getenv(name: string) -> any",
        "summary": "Return an environment variable, or null when it is unset.",
    },
    "getenv_or": {
        "signature": "getenv_or(name: string, fallback: string) -> string",
        "summary": "Return an environment variable, or a fallback value.",
    },
    "http_get": {
        "signature": "http_get(url: string, headers: dict, timeout: any) -> dict",
        "summary": "Perform an HTTP GET request and return status and body.",
    },
    "http_post": {
        "signature": "http_post(url: string, headers: dict, body: string, timeout: any) -> dict",
        "summary": "Perform an HTTP POST request and return status and body.",
    },
    "http_post_multipart": {
        "signature": "http_post_multipart(url: string, headers: dict, parts: list, timeout: any) -> dict",
        "summary": "Post a multipart body with fields and files.",
        "details": "Every part is a dict. A part with a `value` is a field, and a part with a `path` is a file: its bytes are read from the disk.",
    },
    "index_of": {
        "signature": "index_of(text: string, needle: string) -> int",
        "summary": "Return the index of a substring, or -1 when it is absent.",
        "example": "print(index_of(\"pano\", \"u\"))\n",
    },
    "input": {
        "signature": "input(prompt: string) -> string",
        "summary": "Read one line from the standard input.",
        "details": "The prompt is optional. The line is returned without the line break.",
    },
    "int": {
        "signature": "int(value: any) -> int\nint(value: any, base: int) -> int",
        "summary": "Convert a value to an integer, optionally in a given base.",
        "example": "print(int(\"ff\", 16))\n",
    },
    "iterator": {
        "signature": "for item in value { ... }",
        "summary": "Walk a value that answers 'next()'.",
        "details": "A 'for' walks a list, a string, a dict or a set, and it walks any struct that has a 'next' method: the method answers 'some(item)' for the next item and 'none()' for the end of the sequence. The value is borrowed across the loop, so a 'next' that writes to a field keeps walking. A loop may stop with 'break', and the value keeps its place.",
        "example": "struct Counter {\n    var count: int\n    var limit: int\n}\n\nimpl Counter {\n    fn next(self) -> option {\n        if self.count >= self.limit {\n            return none()\n        }\n        self.count = self.count + 1\n        return some(self.count)\n    }\n}\n\nfor n in Counter(1, 4) {\n    print(n)\n}\n",
    },
    "join": {
        "signature": "join(items: list, separator: string) -> string",
        "summary": "Join the items of a list into a string.",
        "example": "print(join([\"a\", \"b\"], \", \"))\n",
    },
    "json_parse": {
        "signature": "json_parse(text: string) -> any",
        "summary": "Parse a JSON document.",
        "example": "print(json_parse(\"[1, 2]\")[0])\n",
    },
    "lang_table": {
        "signature": "lang_table(code: string) -> string",
        "summary": "Return a language pack's keyword table as JSON (\"\" if unknown).",
        "example": "print(len(lang_table(\"hi\")) > 0)\n",
    },
    "json_stringify": {
        "signature": "json_stringify(value: any) -> string",
        "summary": "Render a value as a JSON document.",
        "example": "print(json_stringify([1, 2]))\n",
    },
    "len": {
        "signature": "len(value: any) -> int",
        "summary": "Return the length of a string, list or dict.",
        "example": "print(len(\"pano\"))\n",
    },
    "list": {
        "signature": "list",
        "summary": "A list of the values, in the order they were put in.",
        "details": "A list has the methods \"push\", \"pop\", \"shift\", "
                   "\"len\", \"join\", \"contains\", \"reverse\", \"slice\", "
                   "\"sort\", \"sort_by\", \"splice\", \"insert\", \"map\", "
                   "\"filter\", \"reduce\", \"find\", \"any\", \"all\" and "
                   "\"each\". The methods that take a function take it as an "
                   "argument, because Pano has no keyword arguments in a "
                   "call.",
        "example": "print([1, 2, 3].len())\n",
    },
    "dict": {
        "signature": "dict",
        "summary": "A table of the values, by a key.",
        "details": "A dict has the methods \"len\", \"has\", \"get\", \"set\", "
                   "\"update\", \"keys\", \"values\", \"items\" and "
                   "\"remove\". The method \"items\" answers the pairs of the "
                   "dict, the key first.",
        "example": "print({\"a\": 1}.items())\n",
    },
    "list_dir": {
        "signature": "list_dir(path: string) -> list",
        "summary": "List the entries of a directory.",
    },
    "match": {
        "signature": "match value { pattern => body, ... }",
        "summary": "Choose a branch by the shape of a value.",
        "details": "A case holds one pattern and one body. A pattern is a "
                   "literal, a name that binds, a '_', a 'type', a range "
                   "'a..b', a list pattern '[a, b]', a dict pattern "
                   "'{key: pattern}', a variant of an enum or a struct "
                   "pattern 'Name(field: pattern, ...)'. A struct pattern "
                   "answers for a value of the named struct alone: the type "
                   "is tested, and every field it names is tested or bound "
                   "by its own pattern. A name that names an unknown struct, "
                   "or a field the struct does not have, is an error before "
                   "the program runs. A match is also an expression: every "
                   "arm answers a value of the same type, and that is the "
                   "value of the match.",
        "example": "struct Point {\n    var x: int\n    var y: int\n}\n\n"
                   "let p = Point(0, 3)\n"
                   "match p {\n    Point(x: 0, y) => print(y)\n"
                   "    Point(x, y) => print(x + y)\n}\n",
    },
    "lock": {
        "signature": "lock(mutex: dict)",
        "summary": "Lock a mutex, waiting until it is available.",
    },
    "lower": {
        "signature": "lower(text: string) -> string",
        "summary": "Convert a string to lower case.",
        "example": "print(lower(\"PANO\"))\n",
    },
    "make_dir": {
        "signature": "make_dir(path: string)",
        "summary": "Create a directory, including its parents.",
    },
    "mutex": {
        "signature": "mutex() -> dict",
        "summary": "Create a mutex that tasks can lock and unlock.",
    },
    "now": {
        "signature": "now() -> float",
        "summary": "Return the current time as a Unix timestamp.",
    },
    "ord": {
        "signature": "ord(text: string) -> int",
        "summary": "Return the Unicode code point of a character.",
        "example": "print(ord(\"A\"))\n",
    },
    "option": {
        "signature": "some(value) -> option, none() -> option",
        "summary": "A value that may be missing.",
        "details": "An option holds 'some(value)' or 'none()'. The '?' of an option gives its value in a function that answers an option, and a 'none' is passed along the way a failure is. 'is_some' and 'is_none' tell the two apart, and a 'for' may not walk one: an option is a value, not a sequence.",
        "example": "fn find(d: dict, key: string) -> option {\n    if d.has(key) {\n        return some(d[key])\n    }\n    return none()\n}\n\nlet d = {\"a\": 1}\nprint(is_some(find(d, \"a\")))\nprint(is_none(find(d, \"b\")))\n",
    },
    "pow_mod": {
        "signature": "pow_mod(base: int, exponent: int, modulus: int) -> int",
        "summary": "Raise a base to a power modulo a modulus.",
    },
    "next": {
        "signature": "next(generator: any) -> any\n"
                     "next(generator: any, default: any) -> any",
        "summary": "Give the next value of a generator.",
        "details": "A generator gives its values one at a time. This "
                   "builtin asks for the next one. A generator that is "
                   "over has no next value, and the second form gives the "
                   "value to use instead of the error.",
        "example": "fn counter() {\n"
                   "    yield 1\n"
                   "    yield 2\n"
                   "}\n"
                   "let g = counter()\n"
                   "print(next(g))\n",
    },
    "print": {
        "signature": "print(values: any...)",
        "summary": "Print the values with a space between them and a newline.",
        "details": "Any number of arguments is accepted. Without an argument "
                   "an empty line is written.",
        "example": "print(\"hello\", 1)\n",
    },
    "random": {
        "signature": "random() -> float",
        "summary": "Return a random number between zero and one.",
        "example": "print(random() < 1.0)\n",
    },
    "random_int": {
        "signature": "random_int(low: int, high: int) -> int",
        "summary": "Return a random integer between two bounds.",
        "details": "Both bounds belong to the range, the order of the bounds does not matter.",
        "example": "print(random_int(1, 6))\n",
    },
    "random_bytes": {
        "signature": "random_bytes(count: int) -> list",
        "summary": "Return cryptographically secure random bytes.",
    },
    "range": {
        "signature": "range(stop: int) -> list\nrange(start: int, stop: int) -> list\nrange(start: int, stop: int, step: int) -> list",
        "summary": "Build a list of integers, optionally with a step.",
        "example": "print(range(3))\n",
    },
    "read_file": {
        "signature": "read_file(path: string) -> string",
        "summary": "Read a whole file as text.",
    },
    "replace": {
        "signature": "replace(text: string, needle: string, replacement: string) -> string",
        "summary": "Replace every occurrence of a substring.",
        "example": "print(replace(\"a-b\", \"-\", \"+\"))\n",
    },
    "rsa_encrypt": {
        "signature": "rsa_encrypt(data: list, modulus: string, exponent: int) -> list",
        "summary": "Encrypt data with RSA.",
        "details": "The modulus is a hexadecimal string and the exponent is the public exponent.",
    },
    "secret": {
        "signature": "secret(value: any) -> secret",
        "summary": "Wrap a value so that it is redacted in every output.",
        "details": "Only `reveal()` returns the wrapped value.",
        "example": "var token = secret(\"hunter2\")\nprint(token)\n",
    },
    "sha1": {
        "signature": "sha1(data: list) -> list",
        "summary": "Return the SHA-1 digest of some bytes.",
    },
    "md5": {
        "signature": "md5(data: list) -> string",
        "summary": "Return the MD5 digest of some bytes as hex digits.",
        "details": "The result holds thirty two hex digits, the digest of the "
                   "bytes in the order of the bytes.",
        "example": "print(md5(utf8_bytes(\"abc\")))\n",
    },
    "pbkdf2_sha512": {
        "signature": "pbkdf2_sha512(password: list, salt: list, rounds: int, size: int) -> list",
        "summary": "Derive a key from a password with PBKDF2 over HMAC-SHA512.",
        "details": "The password holds the bytes of the password, the salt "
                   "holds the bytes of the salt, the rounds holds the number "
                   "of the rounds and the size holds the number of the bytes "
                   "of the key. The size is sixty four when the program does "
                   "not give it. The result holds the bytes of the key.",
        "example": "print(len(pbkdf2_sha512(utf8_bytes(\"abc\"), utf8_bytes(\"salt\"), 10, 32)))\n",
    },
    "sha256": {
        "signature": "sha256(data: list) -> list",
        "summary": "Return the SHA-256 digest of some bytes.",
    },
    "gzip_decompress": {
        "signature": "gzip_decompress(data: list) -> list",
        "summary": "Open a gzip stream and return its bytes.",
    },
    "base64_encode": {
        "signature": "base64_encode(data: list) -> string",
        "summary": "Encode some bytes as base64 text.",
    },
    "base64_decode": {
        "signature": "base64_decode(text: string) -> list",
        "summary": "Decode base64 text into a list of byte values.",
    },
    "sleep": {
        "signature": "sleep(seconds: float)",
        "summary": "Pause the program for a number of seconds.",
    },
    "spawn": {
        "signature": "spawn(function: fn) -> dict",
        "summary": "Run a function in a new task and return a task handle.",
    },
    "send": {
        "signature": "send(generator: any, value: any) -> any",
        "summary": "Send a value into a generator and give its next value.",
        "details": "The value is the answer of the `yield` that waits, "
                   "and the answer of the generator is the next value it "
                   "gives.",
        "example": "fn echo() {\n"
                   "    let answer = yield 1\n"
                   "    yield answer\n"
                   "}\n"
                   "let g = echo()\n"
                   "print(next(g))\n"
                   "print(send(g, 7))\n",
    },
    "split": {
        "signature": "split(text: string, separator: string) -> list",
        "summary": "Split a string into a list of parts.",
        "example": "print(split(\"a,b\", \",\"))\n",
    },
    "starts_with": {
        "signature": "starts_with(text: string, prefix: string) -> bool",
        "summary": "Report whether a string starts with a prefix.",
        "example": "print(starts_with(\"pano\", \"b\"))\n",
    },
    "str": {
        "signature": "str(value: any) -> string",
        "summary": "Convert a value to its string form.",
        "example": "print(str(12))\n",
    },
    "struct": {
        "signature": "struct Name { field: type, ... }",
        "summary": "Declare a type of value that holds named fields.",
        "details": "A field is written 'let' (read-only), 'var' (writable), or "
                   "with neither (writable). A field may carry a type and a "
                   "default value. The name of the struct is its constructor: "
                   "the arguments are positional and follow the order of the "
                   "fields. A struct is a value, so an assignment or an "
                   "argument copies it.",
        "example": "struct Point {\n"
                   "    var x: int,\n"
                   "    var y: int\n"
                   "}\n"
                   "let p = Point(3, 4)\n"
                   "print(p.x + p.y)\n",
    },
    "impl": {
        "signature": "impl Name { fn method(self, ...) { ... } }",
        "summary": "Give a struct its methods.",
        "details": "The first parameter of a method is the receiver, and it is "
                   "named 'self'. A method call borrows the receiver, so a "
                   "method that writes to 'self.<field>' changes the value it "
                   "is called on. Such a method may only be called on a 'var' "
                   "name.",
        "example": "struct Point {\n"
                   "    var x: int,\n"
                   "    var y: int\n"
                   "}\n"
                   "impl Point {\n"
                   "    fn sum(self) -> int {\n"
                   "        return self.x + self.y\n"
                   "    }\n"
                   "}\n"
                   "print(Point(3, 4).sum())\n",
    },
    "protocol": {
        "signature": "protocol Name { fn method(self, ...) -> type, ... }",
        "summary": "Name the methods a value must have.",
        "details": "A protocol holds method signatures without a body. A type "
                   "satisfies a protocol when it has every method of the "
                   "protocol. A protocol may be written as the type of a "
                   "parameter, of a field or of a variable: the value is then "
                   "checked against the methods of the protocol. A protocol "
                   "is a type, so it is not a value.",
        "example": "protocol Shape {\n"
                   "    fn area(self) -> float\n"
                   "}\n"
                   "struct Circle {\n"
                   "    var r: float\n"
                   "}\n"
                   "impl Circle {\n"
                   "    fn area(self) -> float {\n"
                   "        return 3.0 * self.r * self.r\n"
                   "    }\n"
                   "}\n"
                   "fn show(shape: Shape) {\n"
                   "    print(shape.area())\n"
                   "}\n"
                   "show(Circle(2.0))\n",
    },
    "generics": {
        "signature": "fn name<T: Bound>(args: list<T>) -> T { ... }",
        "summary": "Write a function once for many types.",
        "details": "A name between angle brackets is a type parameter: it "
                   "stands for a type that the checker finds from the "
                   "arguments of the call. A bound after the name says which "
                   "types the parameter may not leave; 'Num' takes the "
                   "numbers, 'Ord' the numbers and the strings, 'Eq' and "
                   "'Hash' the types that can be compared or used as a key, "
                   "and 'Show' every type. A type parameter may stand for "
                   "the type of the elements of a list, as in 'list<T>'. The "
                   "type of the call is the return type with the type "
                   "arguments in place of the type parameters. The types are "
                   "erased when the program runs: the function is one "
                   "function for every type.",
        "example": "fn first<T>(xs: list<T>) -> T {\n"
                   "    return xs[0]\n"
                   "}\n"
                   "fn total<T: Num>(xs: list<T>) -> T {\n"
                   "    var sum = 0\n"
                   "    for x in xs {\n"
                   "        sum = sum + x\n"
                   "    }\n"
                   "    return sum\n"
                   "}\n"
                   "print(first([1, 2]))\n"
                   "print(total([1, 2, 3]))\n",
    },
    "result": {
        "signature": "fn name(...) -> result { ... }",
        "summary": "Name a value that is either a success or a failure.",
        "details": "A result holds one of two things: a success, made by "
                   "'Ok(value)', or a failure, made by 'Err(error)'. A result "
                   "is data, so it may be put in a list, in a field or in a "
                   "dict. The '?' operator takes the value out of a success "
                   "and passes a failure along: 'expr?' gives the value of "
                   "the success, and when the value is a failure the "
                   "enclosing function returns that failure as it is. The "
                   "function that uses the '?' has to return a result. The "
                   "functions 'is_ok' and 'is_err' tell the two apart.",
        "example": "fn parse(s: string) -> result {\n"
                   "    if s == \"\" {\n"
                   "        return Err(\"the text is empty\")\n"
                   "    }\n"
                   "    return Ok(len(s))\n"
                   "}\n"
                   "fn twice(s: string) -> result {\n"
                   "    let n = parse(s)?\n"
                   "    return Ok(n * 2)\n"
                   "}\n"
                   "let good = twice(\"pano\")\n"
                   "print(is_ok(good))\n"
                   "print(good[\"ok\"])\n"
                   "let bad = twice(\"\")\n"
                   "print(is_err(bad))\n"
                   "print(bad[\"err\"])\n",
    },
    "Ok": {
        "signature": "Ok(value: any) -> result",
        "summary": "Make a result that holds a success.",
        "details": "The result holds the value under the key 'ok'. The '?' "
                   "operator takes that value out of the result.",
        "example": "let r = Ok(42)\nprint(is_ok(r))\nprint(r[\"ok\"])\n",
    },
    "Err": {
        "signature": "Err(error: any) -> result",
        "summary": "Make a result that holds a failure.",
        "details": "The result holds the error under the key 'err'. The '?' "
                   "operator passes that result along to the function that "
                   "called the one that made it.",
        "example": "let r = Err(\"no\")\nprint(is_err(r))\nprint(r[\"err\"])\n",
    },
    "is_ok": {
        "signature": "is_ok(value: any) -> bool",
        "summary": "Tell whether a result holds a success.",
        "details": "The value is a success when it is a dict with the key "
                   "'ok'. Every other value is not a success.",
        "example": "print(is_ok(Ok(1)))\nprint(is_ok(Err(\"no\")))\n",
    },
    "is_err": {
        "signature": "is_err(value: any) -> bool",
        "summary": "Tell whether a result holds a failure.",
        "details": "The value is a failure when it is a dict with the key "
                   "'err' and without the key 'ok'. Every other value is not "
                   "a failure.",
        "example": "print(is_err(Err(\"no\")))\nprint(is_err(Ok(1)))\n",
    },
    "substring": {
        "signature": "substring(text: string, start: int, end: int) -> string",
        "summary": "Return the part of a string between two indexes.",
        "example": "print(substring(\"pano\", 0, 2))\n",
    },
    "task_done": {
        "signature": "task_done(task: dict) -> bool",
        "summary": "Report whether a task has finished.",
    },
    "task_join": {
        "signature": "task_join(task: dict) -> any",
        "summary": "Wait for a task and return its result.",
    },
    "cancel": {
        "signature": "cancel(task: dict)",
        "summary": "Request the cancellation of a task.",
        "example": "let t = spawn(fn() { return 1 })\n"
                   "cancel(t)\n",
    },
    "task_cancelled": {
        "signature": "task_cancelled(task: dict) -> bool",
        "summary": "Report whether a task was asked to stop. Without an "
                   "argument the running task is asked.",
    },
    "sandbox_enter": {
        "signature": "sandbox_enter(manifest: dict)",
        "summary": "Install a capability manifest for the code that follows.",
        "details": "The manifest names what the code may do: the hosts it "
                   "may reach under \"net\", the paths it may touch under "
                   "\"fs\", and the flags \"exec\" and \"clock\". A "
                   "capability that is not named is not allowed.",
    },
    "sandbox_exit": {
        "signature": "sandbox_exit()",
        "summary": "Remove the capability manifest that is in force.",
    },
    "tcp_connect": {
        "signature": "tcp_connect(host: string, port: int) -> dict",
        "summary": "Open a TCP connection to a host and port.",
    },
    "tcp_listen": {
        "signature": "tcp_listen(host: string, port: int) -> dict",
        "summary": "Listen on a port and return the handle of the listener.",
        "details": "The port may be zero, then the system picks a free port. The port "
                   "that was taken is in the port key of the handle.",
    },
    "tcp_accept": {
        "signature": "tcp_accept(listener: dict, timeout: number) -> dict",
        "summary": "Wait for a connection on a listener and return its handle.",
        "details": "The timeout is in seconds. The call gives an error when no "
                   "connection came in time.",
    },
    "tcp_close": {
        "signature": "tcp_close(socket: dict) -> bool",
        "summary": "Close a socket or a listener.",
    },
    "tcp_read": {
        "signature": "tcp_read(socket: dict, count: int) -> list",
        "summary": "Read bytes from a socket as a list of byte values.",
    },
    "tcp_set_timeout": {
        "signature": "tcp_set_timeout(socket: dict, milliseconds: int) -> bool",
        "summary": "Set the timeout of a socket.",
        "details": "A read that waits longer than the timeout gives an error.",
    },
    "tcp_tls_connect": {
        "signature": "tcp_tls_connect(host: string, port: int, alpn: list, sni: string) -> dict",
        "summary": "Open a TLS connection to a host and port.",
        "details": "The alpn and sni arguments are optional. alpn lists the protocols to "
                   "negotiate and sni overrides the server name used for the handshake.",
    },
    "tcp_write": {
        "signature": "tcp_write(socket: dict, data: list) -> bool",
        "summary": "Write bytes to a socket.",
    },
    "h2_connect": {
        "signature": "h2_connect(host: string, port: int, sni: string, alpn: list) -> dict",
        "summary": "Open an HTTP/2 connection over TLS.",
        "details": "The sni and alpn arguments are optional. The connection negotiates "
                   "the h2 protocol by default and returns a handle used by h2_request.",
    },
    "h2_request": {
        "signature": "h2_request(connection: dict, method: string, path: string, payload: any) -> dict",
        "summary": "Send an HTTP/2 request and return the response.",
        "details": "The payload is either a list of bytes to send as the body or a dict "
                   "of extra headers. A dict with a headers or a body key holds both, the "
                   "headers and the body of the request. The result holds the status, the "
                   "headers and the body.",
    },
    "h2_close": {
        "signature": "h2_close(connection: dict) -> bool",
        "summary": "Close an HTTP/2 connection.",
    },
    "read_bytes": {
        "signature": "read_bytes(path: string) -> list",
        "summary": "Read a file and return its bytes as a list of byte values.",
    },
    "write_bytes": {
        "signature": "write_bytes(path: string, data: list) -> int",
        "summary": "Write bytes to a file and return the number of bytes written.",
    },
    "http_get_bytes": {
        "signature": "http_get_bytes(url: string, headers: dict, timeout: int) -> dict",
        "summary": "Perform an HTTP GET request and return the raw body.",
        "details": "The result holds the status and the body as a list of byte values.",
    },
    "http_post_bytes": {
        "signature": "http_post_bytes(url: string, headers: dict, body: string, timeout: int) -> dict",
        "summary": "Perform an HTTP POST request and return the raw body.",
        "details": "The result holds the status and the body as a list of byte values.",
    },
    "bigint_from_bytes": {
        "signature": "bigint_from_bytes(data: list) -> list",
        "summary": "Read a big integer from a little endian byte list.",
        "example": "print(bigint_to_int(bigint_from_bytes([1, 0, 0])))\n",
    },
    "bigint_to_bytes": {
        "signature": "bigint_to_bytes(value: list, size: int) -> list",
        "summary": "Write a big integer as a little endian byte list.",
        "details": "The size argument is optional and pads the result to that many bytes.",
        "example": "print(bigint_to_bytes(bigint_from_int(258), 4))\n",
    },
    "bigint_from_int": {
        "signature": "bigint_from_int(value: int) -> list",
        "summary": "Convert an integer into a big integer byte list.",
        "example": "print(bigint_to_int(bigint_from_int(258)))\n",
    },
    "bigint_to_int": {
        "signature": "bigint_to_int(value: list) -> int",
        "summary": "Convert a small big integer byte list into an integer.",
        "example": "print(bigint_to_int(bigint_from_int(258)))\n",
    },
    "bigint_add": {
        "signature": "bigint_add(left: list, right: list) -> list",
        "summary": "Add two big integers.",
        "example": "print(bigint_to_int(bigint_add(bigint_from_int(20), bigint_from_int(22))))\n",
    },
    "bigint_sub": {
        "signature": "bigint_sub(left: list, right: list) -> list",
        "summary": "Subtract two big integers.",
        "example": "print(bigint_to_int(bigint_sub(bigint_from_int(22), bigint_from_int(20))))\n",
    },
    "bigint_mul": {
        "signature": "bigint_mul(left: list, right: list) -> list",
        "summary": "Multiply two big integers.",
        "example": "print(bigint_to_int(bigint_mul(bigint_from_int(6), bigint_from_int(7))))\n",
    },
    "bigint_mod": {
        "signature": "bigint_mod(value: list, modulus: list) -> list",
        "summary": "Return the remainder of a big integer division.",
        "example": "print(bigint_to_int(bigint_mod(bigint_from_int(22), bigint_from_int(5))))\n",
    },
    "bigint_div": {
        "signature": "bigint_div(value: list, divisor: list) -> list",
        "summary": "Return the quotient of a big integer division.",
        "example": "print(bigint_to_int(bigint_div(bigint_from_int(22), bigint_from_int(5))))\n",
    },
    "bigint_gcd": {
        "signature": "bigint_gcd(left: list, right: list) -> list",
        "summary": "Return the greatest common divisor of two big integers.",
        "example": "print(bigint_to_int(bigint_gcd(bigint_from_int(12), bigint_from_int(18))))\n",
    },
    "bigint_mul_mod": {
        "signature": "bigint_mul_mod(left: int, right: int, modulus: int) -> int",
        "summary": "Multiply two integers modulo a modulus without overflow.",
        "example": "print(bigint_mul_mod(1000000007, 1000000009, 1000000007))\n",
    },
    "bigint_mul_mod_bytes": {
        "signature": "bigint_mul_mod_bytes(left: list, right: list, modulus: list) -> list",
        "summary": "Multiply two big integers modulo a modulus.",
        "example": "print(bigint_mul_mod_bytes(bigint_from_int(3), bigint_from_int(4), bigint_from_int(5)))\n",
    },
    "bigint_cmp": {
        "signature": "bigint_cmp(left: list, right: list) -> int",
        "summary": "Compare two big integers.",
        "example": "print(bigint_cmp(bigint_from_int(1), bigint_from_int(2)))\n",
    },
    "bigint_pow_mod": {
        "signature": "bigint_pow_mod(base: list, exponent: list, modulus: list) -> list",
        "summary": "Raise a big integer to a power modulo another big integer.",
        "example": "print(bigint_to_int(bigint_pow_mod(bigint_from_int(2), bigint_from_int(10), bigint_from_int(1000))))\n",
    },
    "bigint_factorize": {
        "signature": "bigint_factorize(value: list) -> list",
        "summary": "Return the two factors of a semiprime.",
        "example": "print(bigint_to_int(bigint_factorize(bigint_from_int(21))[0]))\n",
    },
    "double_from_bits": {
        "signature": "double_from_bits(bits: int) -> float",
        "summary": "The number that the bits of a double hold.",
        "example": "print(double_from_bits(4607182418800017408))\n",
    },
    "double_to_bits": {
        "signature": "double_to_bits(value: float) -> int",
        "summary": "The bits of a double.",
        "example": "print(double_to_bits(1.5))\n",
    },
    "utf8_bytes": {
        "signature": "utf8_bytes(text: string) -> list",
        "summary": "Encode a string as UTF-8 bytes.",
        "example": "print(utf8_bytes(\"pano\"))\n",
    },
    "utf8_string": {
        "signature": "utf8_string(data: list) -> string",
        "summary": "Decode UTF-8 bytes into a string.",
        "example": "print(utf8_string([98, 117, 110]))\n",
    },
    "trim": {
        "signature": "trim(text: string) -> string",
        "summary": "Remove leading and trailing whitespace.",
        "example": "print(trim(\"  pano  \"))\n",
    },
    "type_of": {
        "signature": "type_of(value: any) -> string",
        "summary": "Return the runtime type name of a value.",
        "example": "print(type_of([1]))\n",
    },
    "bool": {
        "signature": "bool(value: any) -> bool",
        "summary": "Return the truth of a value: an empty list, an empty "
                   "string, a zero and a null are false.",
        "example": "print(bool([]))\n",
    },
    "abs": {
        "signature": "abs(value: number) -> number",
        "summary": "Return the size of a number, without its sign.",
        "example": "print(abs(-3))\n",
    },
    "sum": {
        "signature": "sum(values: list) -> number",
        "summary": "Return the total of a list of numbers.",
        "example": "print(sum([1, 2, 3]))\n",
    },
    "any": {
        "signature": "any(values: list) -> bool",
        "summary": "Return true when at least one value of a list is true.",
        "example": "print(any([0, 1]))\n",
    },
    "all": {
        "signature": "all(values: list) -> bool",
        "summary": "Return true when every value of a list is true.",
        "example": "print(all([1, 1]))\n",
    },
    "min": {
        "signature": "min(values: list) -> number",
        "summary": "Return the smallest value of a list.",
        "example": "print(min([3, 1, 2]))\n",
    },
    "max": {
        "signature": "max(values: list) -> number",
        "summary": "Return the largest value of a list.",
        "example": "print(max([3, 1, 2]))\n",
    },
    "zip": {
        "signature": "zip(left: list, right: list) -> list",
        "summary": "Return the pairs of two lists, as long as the shorter "
                   "one lasts.",
        "example": "print(str(zip([1, 2], [\"a\", \"b\"])))\n",
    },
    "enumerate": {
        "signature": "enumerate(values: list) -> list",
        "summary": "Return the pairs of a list and the numbers of its "
                   "values.",
        "example": "print(str(enumerate([\"a\", \"b\"])))\n",
    },
    "sorted": {
        "signature": "sorted(values: list) -> list",
        "summary": "Return a new list with the values of a list in order.",
        "example": "print(str(sorted([3, 1, 2])))\n",
    },
    "reversed": {
        "signature": "reversed(values: list) -> list",
        "summary": "Return a new list with the values of a list backwards.",
        "example": "print(str(reversed([1, 2, 3])))\n",
    },
    "set": {
        "signature": "set(values: list) -> set",
        "summary": "Return a set of the values that are not equal to each "
                   "other.",
        "details": "A set holds numbers, strings and null. A set has the "
                   "methods \"len\", \"add\", \"remove\", \"contains\", "
                   "\"values\", \"union\", \"intersection\" and "
                   "\"difference\".",
        "example": "let s = set([1, 2, 2])\nprint(s.len())\n",
    },
    "unlock": {
        "signature": "unlock(mutex: dict)",
        "summary": "Release a mutex.",
    },
    "upper": {
        "signature": "upper(text: string) -> string",
        "summary": "Convert a string to upper case.",
        "example": "print(upper(\"pano\"))\n",
    },
    "url_decode": {
        "signature": "url_decode(text: string) -> string",
        "summary": "Decode percent-encoded text.",
        "example": "print(url_decode(\"a%20b\"))\n",
    },
    "url_encode": {
        "signature": "url_encode(text: string) -> string",
        "summary": "Percent-encode text for use in a URL.",
        "example": "print(url_encode(\"a b\"))\n",
    },
    "write_file": {
        "signature": "write_file(path: string, data: string)",
        "summary": "Write text to a file, replacing its contents.",
    },
    "has_builtin": {
        "signature": "has_builtin(name: string) -> bool",
        "summary": "Whether the runtime carries a builtin of this name.",
        "details": "A stack asks this before taking a native path, so the same source\nruns on a runtime that has the path and on one that does not.",
        "example": "print(has_builtin(\"quantum_apply\"))\nprint(has_builtin(\"no_such_builtin\"))",
    },
    "quantum_apply": {
        "signature": "quantum_apply(amplitudes: list, matrix: list, qubit: int) -> list",
        "summary": "One gate on one qubit, with the loop in native code.",
        "details": "The native fast path of pano:quantum. An amplitude is [re, im]; the\nmatrix is 2x2 of the same. The result is a new list of amplitudes.",
        "example": "let m = [[[1.0, 0.0], [0.0, 0.0]], [[0.0, 0.0], [1.0, 0.0]]]\nlet amp = [[1.0, 0.0], [0.0, 0.0]]\nprint(quantum_apply(amp, m, 0))",
    },
    "quantum_controlled": {
        "signature": "quantum_controlled(amplitudes: list, matrix: list, control: int, target: int) -> list",
        "summary": "A controlled gate, with the loop in native code.",
        "example": "let x = [[[0.0, 0.0], [1.0, 0.0]], [[1.0, 0.0], [0.0, 0.0]]]\nlet amp = [[0.0, 0.0], [1.0, 0.0], [0.0, 0.0], [0.0, 0.0]]\nprint(quantum_controlled(amp, x, 0, 1))",
    },
    "quantum_probabilities": {
        "signature": "quantum_probabilities(amplitudes: list) -> list",
        "summary": "The squared length of every amplitude.",
        "example": "print(quantum_probabilities([[0.7071067811865476, 0.0], [0.0, 0.0], [0.0, 0.0], [0.7071067811865476, 0.0]]))",
    },
    "quantum_norm": {
        "signature": "quantum_norm(amplitudes: list) -> float",
        "summary": "The length of the state vector.",
        "example": "print(quantum_norm([[1.0, 0.0], [0.0, 0.0]]))",
    },
    "quantum_sample": {
        "signature": "quantum_sample(amplitudes: list, draw: float) -> int",
        "summary": "One shot: the basis index for a draw between zero and one.",
        "details": "The draw is passed in rather than made here, so a caller can repeat a\nrun exactly.",
        "example": "let amp = [[0.5, 0.0], [0.0, 0.0], [0.0, 0.0], [0.5, 0.0]]\nprint(quantum_sample(amp, 0.1))\nprint(quantum_sample(amp, 0.9))",
    },
    "quantum_measure": {
        "signature": "quantum_measure(amplitudes: list, qubit: int, draw: float) -> dict",
        "summary": "Measure one qubit: the collapsed amplitudes, the outcome and the probability.",
        "example": "let amp = [[0.7071067811865476, 0.0], [0.0, 0.0], [0.0, 0.0], [0.7071067811865476, 0.0]]\nlet m = quantum_measure(amp, 0, 0.1)\nprint(m[\"outcome\"])",
    },
    "quantum_expectation": {
        "signature": "quantum_expectation(amplitudes: list, matrix: list, qubit: int) -> float",
        "summary": "The expectation of a one-qubit observable.",
        "example": "let z = [[[1.0, 0.0], [0.0, 0.0]], [[0.0, 0.0], [-1.0, 0.0]]]\nprint(quantum_expectation([[1.0, 0.0], [0.0, 0.0]], z, 0))",
    },
    "quantum_fidelity": {
        "signature": "quantum_fidelity(left: list, right: list) -> float",
        "summary": "How close two states are: the squared overlap.",
        "example": "print(quantum_fidelity([[1.0, 0.0], [0.0, 0.0]], [[1.0, 0.0], [0.0, 0.0]]))",
    },
    "quantum_flip_sign": {
        "signature": "quantum_flip_sign(amplitudes: list, index: int) -> list",
        "summary": "Multiply one amplitude by minus one.",
        "details": "The oracle of a search and the diffusion operator are both this one\noperation, so it is worth having without a walk through the interpreter.",
        "example": "print(quantum_flip_sign([[1.0, 0.0], [1.0, 0.0]], 1))",
    },
    "quantum_swap": {
        "signature": "quantum_swap(amplitudes: list, first: int, second: int) -> list",
        "summary": "Exchange two qubits.",
        "example": "print(quantum_swap([[1.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]], 0, 1))",
    },    # BEGIN GENERATED MATURITY WAVE 1
    "base64url_decode": {
        "signature": "base64url_decode(arg0: string) -> list",
        "summary": "Decode unpadded base64url text into byte values.",
    },
    "base64url_encode": {
        "signature": "base64url_encode(arg0: any) -> string",
        "summary": "Encode bytes as unpadded base64url text.",
    },
    "bitset_get": {
        "signature": "bitset_get(arg0: dict, arg1: int) -> bool",
        "summary": "Say whether a bit is set.",
        "example": "print(bitset_get(bitset_set(bitset_new(8), 3), 3))\n",
    },
    "bitset_new": {
        "signature": "bitset_new(arg0: int) -> dict",
        "summary": "Make a bitset of a given size.",
    },
    "bitset_set": {
        "signature": "bitset_set(arg0: dict, arg1: int) -> dict",
        "summary": "Set a bit and return the bitset.",
    },
    "blake2b_hex": {
        "signature": "blake2b_hex(arg0: any) -> string",
        "summary": "Return the hex BLAKE2b digest of some bytes.",
    },
    "bytes_concat": {
        "signature": "bytes_concat(arg0: bytes, arg1: bytes) -> bytes",
        "summary": "Join two native bytes values into a new one.",
        "example": "print(bytes_len(bytes_concat(bytes_from_list([1]), bytes_from_list([2, 3]))))\n",
    },
    "bytes_from_list": {
        "signature": "bytes_from_list(arg0: list) -> bytes",
        "summary": "Build a native bytes value from a list of byte values.",
        "example": "print(type_of(bytes_from_list([1, 2, 3])))\n",
    },
    "bytes_len": {
        "signature": "bytes_len(arg0: bytes) -> int",
        "summary": "Return the number of bytes in a native bytes value.",
        "example": "print(bytes_len(bytes_from_list([1, 2, 3])))\n",
    },
    "bytes_to_list": {
        "signature": "bytes_to_list(arg0: bytes) -> list",
        "summary": "Read the byte values of a native bytes value as a list.",
        "example": "print(bytes_to_list(bytes_from_list([1, 2, 3])))\n",
    },
    "center": {
        "signature": "center(arg0: string, arg1: int, arg2: string) -> string",
        "summary": "Centre a string within a width.",
        "example": "print(center(\"a\", 5, \"-\"))\n",
    },
    "cookie_parse": {
        "signature": "cookie_parse(arg0: string) -> dict",
        "summary": "Parse a Cookie header into a dict.",
    },
    "decimal_add": {
        "signature": "decimal_add(arg0: string, arg1: string) -> string",
        "summary": "Add two decimal strings exactly, without float error.",
        "example": "print(decimal_add(\"0.1\", \"0.2\"))\n",
    },
    "error_code": {
        "signature": "error_code(arg0: error) -> string",
        "summary": "Return the code of a typed error value.",
        "example": "print(error_code(fail_with(\"E_NOPE\")))\n",
    },
    "error_message": {
        "signature": "error_message(arg0: error) -> string",
        "summary": "Return the message of a typed error value.",
        "example": "print(error_message(fail_with_message(\"E_X\", \"bad input\")))\n",
    },
    "fail_with": {
        "signature": "fail_with(arg0: string) -> error",
        "summary": "Build a typed error value with a code; `throw` raises it.",
        "example": "print(error_code(fail_with(\"E_NOPE\")))\n",
    },
    "fail_with_message": {
        "signature": "fail_with_message(arg0: string, arg1: string) -> error",
        "summary": "Build a typed error value with a code and a message.",
        "example": "print(error_message(fail_with_message(\"E_X\", \"bad input\")))\n",
    },
    "format": {
        "signature": "format(arg0: string, arg1: dict) -> string",
        "summary": "Substitute {name} placeholders from a dict.",
    },
    "gzip_compress": {
        "signature": "gzip_compress(arg0: any) -> list",
        "summary": "Compress bytes into a deterministic gzip stream.",
        "example": "print(utf8_string(gzip_decompress(gzip_compress(\"hi\"))))\n",
    },
    "header_parse": {
        "signature": "header_parse(arg0: string) -> dict",
        "summary": "Parse a block of HTTP headers into a dict.",
    },
    "hex_decode": {
        "signature": "hex_decode(arg0: string) -> list",
        "summary": "Decode hexadecimal text into byte values.",
        "example": "print(hex_decode(\"4869\"))\n",
    },
    "hex_encode": {
        "signature": "hex_encode(arg0: any) -> string",
        "summary": "Encode bytes as lowercase hexadecimal text.",
        "example": "print(hex_encode([72, 105]))\n",
    },
    "hmac_sha256_hex": {
        "signature": "hmac_sha256_hex(arg0: string, arg1: string) -> string",
        "summary": "Return the hex HMAC-SHA256 of a message under a key.",
        "example": "print(hmac_sha256_hex(\"key\", \"msg\"))\n",
    },
    "hmac_sha512_hex": {
        "signature": "hmac_sha512_hex(arg0: string, arg1: string) -> string",
        "summary": "Return the hex HMAC-SHA512 of a message under a key.",
    },
    "is_error": {
        "signature": "is_error(arg0: any) -> bool",
        "summary": "Report whether a value is a typed error value.",
        "example": "print(is_error(fail_with(\"E_NOPE\")))\n",
    },
    "json_equal": {
        "signature": "json_equal(arg0: any, arg1: any) -> bool",
        "summary": "Compare two parsed JSON values by structure.",
        "example": "print(json_equal(json_parse(\"[1,2]\"), json_parse(\"[1,2]\")))\n",
    },
    "json_pointer": {
        "signature": "json_pointer(arg0: any, arg1: string) -> any",
        "summary": "Follow an RFC-6901 pointer into a parsed JSON value.",
    },
    "levenshtein": {
        "signature": "levenshtein(arg0: string, arg1: string) -> int",
        "summary": "Return the edit distance between two strings.",
        "example": "print(levenshtein(\"kitten\", \"sitting\"))\n",
    },
    "mime_from_path": {
        "signature": "mime_from_path(arg0: string) -> string",
        "summary": "Guess a MIME type from a file name.",
        "example": "print(mime_from_path(\"a.png\"))\n",
    },
    "ordered_dict_keys": {
        "signature": "ordered_dict_keys(arg0: dict) -> list",
        "summary": "Return the keys of a dict in insertion order.",
    },
    "ordered_dict_new": {
        "signature": "ordered_dict_new() -> dict",
        "summary": "Make a dict that keeps insertion order.",
    },
    "pad_left": {
        "signature": "pad_left(arg0: string, arg1: int, arg2: string) -> string",
        "summary": "Pad a string on the left to a width.",
    },
    "pad_right": {
        "signature": "pad_right(arg0: string, arg1: int, arg2: string) -> string",
        "summary": "Pad a string on the right to a width.",
    },
    "percent_encode": {
        "signature": "percent_encode(arg0: string) -> string",
        "summary": "Percent-encode every byte that is not unreserved.",
        "example": "print(percent_encode(\"a b\"))\n",
    },
    "query_build": {
        "signature": "query_build(arg0: dict) -> string",
        "summary": "Build a query string from a dict.",
    },
    "query_parse": {
        "signature": "query_parse(arg0: string) -> dict",
        "summary": "Parse a query string into a dict.",
    },
    "semver_compare": {
        "signature": "semver_compare(arg0: string, arg1: string) -> int",
        "summary": "Compare two semantic versions, returning -1, 0 or 1.",
        "example": "print(semver_compare(\"1.10.0\", \"1.2.0\"))\n",
    },
    "semver_satisfies": {
        "signature": "semver_satisfies(arg0: string, arg1: string) -> bool",
        "summary": "Check a version against a ^, ~, >=, >, <=, < or = range.",
        "example": "print(semver_satisfies(\"1.2.3\", \"^1.0.0\"))\n",
    },
    "sha512_hex": {
        "signature": "sha512_hex(arg0: any) -> string",
        "summary": "Return the hex SHA-512 digest of some bytes.",
        "example": "print(len(sha512_hex(\"abc\")))\n",
    },
    "status_class": {
        "signature": "status_class(arg0: int) -> int",
        "summary": "Return the class of an HTTP status code.",
    },
    "status_text": {
        "signature": "status_text(arg0: int) -> string",
        "summary": "Return the reason phrase of an HTTP status code.",
        "example": "print(status_text(404))\n",
    },
    "struct_pack": {
        "signature": "struct_pack(arg0: string, arg1: int) -> list",
        "summary": "Pack one integer with a struct format into byte values.",
    },
    "struct_unpack": {
        "signature": "struct_unpack(arg0: string, arg1: list) -> int",
        "summary": "Unpack byte values with a struct format into an integer.",
    },
    "swap_case": {
        "signature": "swap_case(arg0: string) -> string",
        "summary": "Swap upper and lower case letters.",
        "example": "print(swap_case(\"AbC\"))\n",
    },
    "time_add": {
        "signature": "time_add(arg0: float, arg1: float) -> float",
        "summary": "Add seconds to an epoch.",
    },
    "time_days_in_month": {
        "signature": "time_days_in_month(arg0: int, arg1: int) -> int",
        "summary": "Return the number of days in a month.",
    },
    "time_diff": {
        "signature": "time_diff(arg0: float, arg1: float) -> float",
        "summary": "Return the number of seconds between two epochs.",
    },
    "time_epoch_ms": {
        "signature": "time_epoch_ms(arg0: float) -> int",
        "summary": "Convert an epoch in seconds into milliseconds.",
    },
    "time_format": {
        "signature": "time_format(arg0: float, arg1: string) -> string",
        "summary": "Format a UTC epoch with a strftime pattern.",
        "example": "print(time_format(0, \"%Y-%m-%d\"))\n",
    },
    "time_is_leap": {
        "signature": "time_is_leap(arg0: int) -> bool",
        "summary": "Say whether a year is a leap year.",
        "example": "print(time_is_leap(2024))\n",
    },
    "time_iso": {
        "signature": "time_iso(arg0: float) -> string",
        "summary": "Format a UTC epoch as an ISO-8601 timestamp.",
        "example": "print(time_iso(0))\n",
    },
    "time_parse_iso": {
        "signature": "time_parse_iso(arg0: string) -> float",
        "summary": "Parse an ISO-8601 timestamp into a UTC epoch.",
    },
    "time_parts": {
        "signature": "time_parts(arg0: float) -> dict",
        "summary": "Break a UTC epoch into year, month, day, hour, minute, second.",
        "example": "print(time_parts(0)[\"year\"])\n",
    },
    "time_weekday": {
        "signature": "time_weekday(arg0: float) -> int",
        "summary": "Return the ISO weekday of a UTC epoch (Monday is 1).",
    },
    "timing_safe_equal": {
        "signature": "timing_safe_equal(arg0: string, arg1: string) -> bool",
        "summary": "Compare two strings in time independent of their content.",
        "example": "print(timing_safe_equal(\"a\", \"a\"))\n",
    },
    "title_case": {
        "signature": "title_case(arg0: string) -> string",
        "summary": "Capitalise the first letter of every word.",
        "example": "print(title_case(\"hello world\"))\n",
    },
    "toml_parse": {
        "signature": "toml_parse(arg0: string) -> dict",
        "summary": "Parse TOML text into a dict.",
    },
    "truncate": {
        "signature": "truncate(arg0: string, arg1: int) -> string",
        "summary": "Shorten a string with an ellipsis.",
    },
    "ulid": {
        "signature": "ulid() -> string",
        "summary": "Generate a sortable 26-character ULID.",
        "example": "print(len(ulid()))\n",
    },
    "unicode_normalize": {
        "signature": "unicode_normalize(arg0: string) -> string",
        "summary": "Normalise a string to Unicode NFC.",
    },
    "url_build": {
        "signature": "url_build(arg0: dict) -> string",
        "summary": "Build a URL from the parts url_parse returns.",
    },
    "url_parse": {
        "signature": "url_parse(arg0: string) -> dict",
        "summary": "Split a URL into scheme, host, port, path, query and fragment.",
        "example": "print(url_parse(\"https://example.com/a\")[\"host\"])\n",
    },
    "uuid_v4": {
        "signature": "uuid_v4() -> string",
        "summary": "Generate a random version-4 UUID.",
        "example": "print(len(uuid_v4()))\n",
    },
    "word_wrap": {
        "signature": "word_wrap(arg0: string, arg1: int) -> string",
        "summary": "Wrap a string at word boundaries.",
    },
    # END GENERATED MATURITY WAVE 1

}


def doc_names():
    """Return the documented symbol names in a stable order."""
    return sorted(DOCS)


def render_doc(name):
    """Render the documentation of one symbol as plain text."""
    entry = DOCS.get(name)
    if entry is None:
        return None
    lines = [entry["signature"], "", entry["summary"]]
    details = entry.get("details")
    if details:
        lines.extend(["", details])
    example = entry.get("example")
    if example:
        lines.extend(["", "Example:", example.rstrip("\n")])
    return "\n".join(lines)


def docs_data():
    """Return the registry as a plain data structure."""
    return {name: dict(entry) for name, entry in DOCS.items()}
