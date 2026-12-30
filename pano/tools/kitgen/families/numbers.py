"""pano:kit/num — the arithmetic a program does on integers and ratios."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'


def mod(name, summary, doc, body, tests):
    return Module(path="num/" + name, summary=summary, doc=doc, code=G + body, tests=tests)


def modules():
    yield mod("digits", "the decimal digits of a non-negative integer",
        "Digits are returned most significant first. A negative number is refused: the sign is not a digit.",
        '''export fn digits(value) {
    g.need_int("digits", "value", value)
    if value < 0 { g.fail("digits", "value must not be negative") }
    if value == 0 { return [0] }
    var out = []
    var v = value
    while v > 0 {
        out.push(v % 10)
        v = int(v / 10)
    }
    var flipped = []
    var i = len(out) - 1
    while i >= 0 {
        flipped.push(out[i])
        i = i - 1
    }
    return flipped
}

export fn from_digits(items) {
    var value = 0
    var i = 0
    while i < len(items) {
        let digit = items[i]
        if digit < 0 or digit > 9 { g.fail("digits", "a digit must be 0..9") }
        value = value * 10 + digit
        i = i + 1
    }
    return value
}

export fn count_of(value) {
    return len(digits(value))
}
''', [case("digits splits a number", eq("m.digits(1234)", "[1, 2, 3, 4]")),
      case("digits of zero", eq("m.digits(0)", "[0]")),
      case("digits refuses a negative", raises("m.digits(-1)")),
      case("digits rebuilds a number", eq("m.from_digits([1, 2, 3])", "123"))])

    yield mod("digit_sum", "the sum of the decimal digits",
        "Also called the digital root's first step; `root` repeats the sum until one digit remains.",
        '''export fn sum_of(value) {
    g.need_int("digit_sum", "value", value)
    var v = value
    if v < 0 { v = 0 - v }
    var total = 0
    while v > 0 {
        total = total + v % 10
        v = int(v / 10)
    }
    return total
}

export fn root(value) {
    var v = sum_of(value)
    while v > 9 { v = sum_of(v) }
    return v
}
''', [case("digit_sum adds the digits", eq("m.sum_of(1234)", "10")),
      case("digit_sum ignores the sign", eq("m.sum_of(-42)", "6")),
      case("digit_sum reduces to a root", eq("m.root(9875)", "2"))])

    yield mod("digit_product", "the product of the decimal digits",
        "A zero digit makes the product zero, which is the case a multiplicative persistence loop stops on.",
        '''export fn product_of(value) {
    g.need_int("digit_product", "value", value)
    var v = value
    if v < 0 { v = 0 - v }
    if v == 0 { return 0 }
    var total = 1
    while v > 0 {
        total = total * (v % 10)
        v = int(v / 10)
    }
    return total
}

export fn persistence(value) {
    var v = value
    var steps = 0
    while v > 9 {
        v = product_of(v)
        steps = steps + 1
    }
    return steps
}
''', [case("digit_product multiplies", eq("m.product_of(234)", "24")),
      case("digit_product sees a zero", eq("m.product_of(101)", "0")),
      case("digit_product counts persistence", eq("m.persistence(39)", "3"))])

    yield mod("reverse_digits", "the digits backwards",
        "The number is read as digits and rebuilt, so leading zeros disappear: 120 becomes 21.",
        '''export fn of(value) {
    g.need_int("reverse_digits", "value", value)
    var v = value
    var sign = 1
    if v < 0 { sign = -1; v = 0 - v }
    var out = 0
    while v > 0 {
        out = out * 10 + v % 10
        v = int(v / 10)
    }
    return sign * out
}

export fn is_palindrome(value) {
    return of(value) == value
}
''', [case("reverse_digits reverses", eq("m.of(1234)", "4321")),
      case("reverse_digits drops a zero", eq("m.of(120)", "21")),
      case("reverse_digits keeps a sign", eq("m.of(-42)", "-24")),
      case("reverse_digits recognises a palindrome", eq("m.is_palindrome(121)", "true"))])

    yield mod("armstrong", "narcissistic numbers",
        "A number is an Armstrong number when the sum of its digits, each raised to the number of digits, is the number itself.",
        '''export fn is_armstrong(value) {
    g.need_int("armstrong", "value", value)
    if value < 0 { return false }
    let digits = []
    var v = value
    if v == 0 { digits.push(0) }
    while v > 0 { digits.push(v % 10); v = int(v / 10) }
    let power = len(digits)
    var total = 0
    var i = 0
    while i < len(digits) {
        var term = 1
        var k = 0
        while k < power { term = term * digits[i]; k = k + 1 }
        total = total + term
        i = i + 1
    }
    return total == value
}
''', [case("armstrong accepts 153", eq("m.is_armstrong(153)", "true")),
      case("armstrong accepts 9474", eq("m.is_armstrong(9474)", "true")),
      case("armstrong rejects 100", eq("m.is_armstrong(100)", "false"))])

    yield mod("gcd_lcm", "the greatest common divisor and the least common multiple",
        "Both walk Euclid's algorithm, and `of_all` folds a list. `lcm` divides before it multiplies so a large pair does not overflow sooner than it must.",
        '''export fn gcd_of(left, right) {
    var a = left
    var b = right
    if a < 0 { a = 0 - a }
    if b < 0 { b = 0 - b }
    while b != 0 {
        let next = a % b
        a = b
        b = next
    }
    return a
}

export fn lcm_of(left, right) {
    if left == 0 or right == 0 { return 0 }
    return int((left / gcd_of(left, right)) * right)
}

export fn gcd_all(values) {
    if len(values) == 0 { return 0 }
    var out = values[0]
    var i = 1
    while i < len(values) { out = gcd_of(out, values[i]); i = i + 1 }
    return out
}

export fn lcm_all(values) {
    if len(values) == 0 { return 0 }
    var out = values[0]
    var i = 1
    while i < len(values) { out = lcm_of(out, values[i]); i = i + 1 }
    return out
}
''', [case("gcd finds the divisor", eq("m.gcd_of(12, 18)", "6")),
      case("gcd handles zero", eq("m.gcd_of(0, 5)", "5")),
      case("lcm finds the multiple", eq("m.lcm_of(4, 6)", "12")),
      case("gcd folds a list", eq("m.gcd_all([12, 18, 24])", "6"))])

    yield mod("primes", "primality and the primes below a bound",
        "Trial division by six-k plus or minus one: every prime above three has that shape, so the loop skips two thirds of the candidates.",
        '''export fn is_prime(value) {
    if value < 2 { return false }
    if value < 4 { return true }
    if value % 2 == 0 or value % 3 == 0 { return false }
    var at = 5
    while at * at <= value {
        if value % at == 0 or value % (at + 2) == 0 { return false }
        at = at + 6
    }
    return true
}

export fn below(limit) {
    var out = []
    var i = 2
    while i < limit {
        if is_prime(i) { out.push(i) }
        i = i + 1
    }
    return out
}

export fn next_prime(value) {
    var at = value + 1
    while not is_prime(at) { at = at + 1 }
    return at
}

export fn count_below(limit) {
    return len(below(limit))
}
''', [case("primes accepts 97", eq("m.is_prime(97)", "true")),
      case("primes rejects 91", eq("m.is_prime(91)", "false")),
      case("primes lists below ten", eq("m.below(10)", "[2, 3, 5, 7]")),
      case("primes finds the next", eq("m.next_prime(10)", "11"))])

    yield mod("prime_factors", "the prime factorisation",
        "Trial division from two, with the square-root bound; `factorise` returns pairs of prime and exponent.",
        '''export fn of(value) {
    g.need_int("prime_factors", "value", value)
    if value < 2 { return [] }
    var out = []
    var v = value
    var at = 2
    while at * at <= v {
        while v % at == 0 {
            out.push(at)
            v = int(v / at)
        }
        at = at + 1
    }
    if v > 1 { out.push(v) }
    return out
}

export fn factorise(value) {
    let factors = of(value)
    var out = []
    var i = 0
    while i < len(factors) {
        let prime = factors[i]
        var power = 0
        while i < len(factors) and factors[i] == prime {
            power = power + 1
            i = i + 1
        }
        out.push([prime, power])
    }
    return out
}
''', [case("prime_factors splits 12", eq("m.of(12)", "[2, 2, 3]")),
      case("prime_factors of a prime", eq("m.of(97)", "[97]")),
      case("prime_factors groups powers", eq("m.factorise(360)", "[[2, 3], [3, 2], [5, 1]]"))])

    yield mod("divisors", "the divisors of an integer",
        "Every divisor below the square root comes with its partner; a perfect square contributes its root once.",
        '''export fn of(value) {
    g.need_int("divisors", "value", value)
    if value == 0 { return [] }
    var v = value
    if v < 0 { v = 0 - v }
    var out = []
    var at = 1
    while at * at <= v {
        if v % at == 0 {
            out.push(at)
            if at != int(v / at) { out.push(int(v / at)) }
        }
        at = at + 1
    }
    out.sort()
    return out
}

export fn count_of(value) {
    return len(of(value))
}

export fn sum_of(value) {
    let items = of(value)
    var total = 0
    var i = 0
    while i < len(items) { total = total + items[i]; i = i + 1 }
    return total
}
''', [case("divisors lists 12", eq("m.of(12)", "[1, 2, 3, 4, 6, 12]")),
      case("divisors counts 12", eq("m.count_of(12)", "6")),
      case("divisors sums 12", eq("m.sum_of(12)", "28")),
      case("divisors of a square list the root once", eq("m.of(9)", "[1, 3, 9]"))])

    yield mod("totient", "Euler's totient",
        "The count of numbers below n that are coprime with n, computed from the prime factorisation: n times the product of (1 - 1/p).",
        '''import "pano:kit/num/prime_factors" as pf

export fn of(value) {
    g.need_int("totient", "value", value)
    if value < 1 { return 0 }
    var result = value
    let factors = pf.factorise(value)
    var i = 0
    while i < len(factors) {
        let prime = factors[i][0]
        result = int(result / prime) * (prime - 1)
        i = i + 1
    }
    return result
}
''', [case("totient of 9", eq("m.of(9)", "6")),
      case("totient of a prime", eq("m.of(7)", "6")),
      case("totient of one", eq("m.of(1)", "1"))])

    yield mod("mobius", "the Mobius function",
        "Zero when a square divides n, otherwise minus one to the number of distinct prime factors.",
        '''import "pano:kit/num/prime_factors" as pf

export fn of(value) {
    g.need_int("mobius", "value", value)
    if value < 1 { return 0 }
    if value == 1 { return 1 }
    let factors = pf.factorise(value)
    var i = 0
    while i < len(factors) {
        if factors[i][1] > 1 { return 0 }
        i = i + 1
    }
    if len(factors) % 2 == 0 { return 1 }
    return -1
}
''', [case("mobius of a square is zero", eq("m.of(12)", "0")),
      case("mobius of a prime is minus one", eq("m.of(7)", "-1")),
      case("mobius of 30 is minus one", eq("m.of(30)", "-1")),
      case("mobius of 210 is plus one", eq("m.of(210)", "1"))])

    yield mod("perfect_numbers", "perfect, abundant and deficient",
        "Compare the sum of the proper divisors with the number: equal is perfect, larger is abundant, smaller is deficient.",
        '''import "pano:kit/num/divisors" as d

export fn classify(value) {
    let total = d.sum_of(value) - value
    if total == value { return "perfect" }
    if total > value { return "abundant" }
    return "deficient"
}

export fn is_perfect(value) {
    return classify(value) == "perfect"
}
''', [case("perfect_numbers finds six", eq("m.classify(6)", '"perfect"')),
      case("perfect_numbers finds twelve", eq("m.classify(12)", '"abundant"')),
      case("perfect_numbers finds eight", eq("m.classify(8)", '"deficient"')),
      case("perfect_numbers checks twenty eight", eq("m.is_perfect(28)", "true"))])

    yield mod("collatz", "the Collatz sequence",
        "Halve an even number, triple and add one to an odd one, and count the steps to one. The conjecture is that every start reaches one.",
        '''export fn sequence(start) {
    g.need_int("collatz", "start", start)
    if start < 1 { g.fail("collatz", "start must be positive") }
    var out = [start]
    var value = start
    while value != 1 {
        if value % 2 == 0 { value = int(value / 2) } else { value = value * 3 + 1 }
        out.push(value)
    }
    return out
}

export fn length_of(start) {
    return len(sequence(start)) - 1
}

export fn peak(start) {
    let values = sequence(start)
    var high = values[0]
    var i = 1
    while i < len(values) {
        if high < values[i] { high = values[i] }
        i = i + 1
    }
    return high
}
''', [case("collatz walks to one", eq("m.sequence(6)", "[6, 3, 10, 5, 16, 8, 4, 2, 1]")),
      case("collatz counts its steps", eq("m.length_of(6)", "8")),
      case("collatz finds its peak", eq("m.peak(6)", "16")),
      case("collatz refuses zero", raises("m.sequence(0)"))])

    yield mod("fibonacci", "the Fibonacci numbers",
        "Two values carried forward: `at` is iterative and cheap, `list` is the first n, and `is_fibonacci` tests membership by a square.",
        '''export fn at(index) {
    g.need_int("fibonacci", "index", index)
    if index < 0 { g.fail("fibonacci", "index must not be negative") }
    var a = 0
    var b = 1
    var i = 0
    while i < index {
        let next = a + b
        a = b
        b = next
        i = i + 1
    }
    return a
}

export fn list(count) {
    var out = []
    var a = 0
    var b = 1
    var i = 0
    while i < count {
        out.push(a)
        let next = a + b
        a = b
        b = next
        i = i + 1
    }
    return out
}

export fn is_fibonacci(value) {
    if value < 0 { return false }
    let a = 5 * value * value + 4
    let b = 5 * value * value - 4
    return is_square(a) or is_square(b)
}

fn is_square(value) {
    var at = 0
    while at * at < value { at = at + 1 }
    return at * at == value
}
''', [case("fibonacci at ten", eq("m.at(10)", "55")),
      case("fibonacci lists the first values", eq("m.list(7)", "[0, 1, 1, 2, 3, 5, 8]")),
      case("fibonacci recognises 21", eq("m.is_fibonacci(21)", "true")),
      case("fibonacci rejects 22", eq("m.is_fibonacci(22)", "false"))])

    yield mod("catalan", "the Catalan numbers",
        "The number of ways to nest n pairs of parentheses, counted by the recurrence C(n+1) = C(n) * 2(2n+1)/(n+2).",
        '''export fn at(index) {
    g.need_int("catalan", "index", index)
    if index < 0 { g.fail("catalan", "index must not be negative") }
    var value = 1
    var i = 0
    while i < index {
        value = int(value * 2 * (2 * i + 1) / (i + 2))
        i = i + 1
    }
    return value
}

export fn list(count) {
    var out = []
    var i = 0
    while i < count { out.push(at(i)); i = i + 1 }
    return out
}
''', [case("catalan at five", eq("m.at(5)", "42")),
      case("catalan at zero", eq("m.at(0)", "1")),
      case("catalan lists five", eq("m.list(5)", "[1, 1, 2, 5, 14]"))])

    yield mod("combinatorics", "factorials, binomials and permutations",
        "All three are products written as loops, so a large answer stays exact instead of becoming a float.",
        '''export fn factorial(value) {
    g.need_int("combinatorics", "value", value)
    if value < 0 { g.fail("combinatorics", "value must not be negative") }
    var out = 1
    var i = 2
    while i <= value { out = out * i; i = i + 1 }
    return out
}

export fn binomial(n, k) {
    if k < 0 or n < k { return 0 }
    var out = 1
    var i = 0
    while i < k {
        out = out * (n - i)
        out = int(out / (i + 1))
        i = i + 1
    }
    return out
}

export fn permutations(n, k) {
    if k < 0 or n < k { return 0 }
    var out = 1
    var i = 0
    while i < k { out = out * (n - i); i = i + 1 }
    return out
}

export fn falling(n, k) {
    return permutations(n, k)
}
''', [case("combinatorics computes a factorial", eq("m.factorial(5)", "120")),
      case("combinatorics computes a binomial", eq("m.binomial(5, 2)", "10")),
      case("combinatorics computes permutations", eq("m.permutations(5, 2)", "20")),
      case("combinatorics refuses a negative factorial", raises("m.factorial(-1)"))])

    yield mod("modular", "powers and inverses modulo n",
        "`power` is square-and-multiply, `inverse` is the extended Euclidean algorithm, and `crt` joins two congruences.",
        '''export fn power(base, exponent, modulus) {
    if modulus == 0 { g.fail("modular", "modulus must not be zero") }
    var result = 1
    var b = base % modulus
    var e = exponent
    if e < 0 { g.fail("modular", "exponent must not be negative") }
    while e > 0 {
        if e % 2 == 1 { result = (result * b) % modulus }
        b = (b * b) % modulus
        e = int(e / 2)
    }
    return result
}

export fn inverse(value, modulus) {
    var old_r = value
    var r = modulus
    var old_s = 1
    var s = 0
    while r != 0 {
        let q = int(old_r / r)
        let next_r = old_r - q * r
        old_r = r
        r = next_r
        let next_s = old_s - q * s
        old_s = s
        s = next_s
    }
    if old_r != 1 { g.fail("modular", "the value has no inverse") }
    var out = old_s % modulus
    if out < 0 { out = out + modulus }
    return out
}

export fn crt(a, m, b, n) {
    let g0 = gcd(m, n)
    if (b - a) % g0 != 0 { g.fail("modular", "the congruences do not agree") }
    let lcm = int(m / g0) * n
    var at = a % lcm
    while at % n != b % n { at = at + m }
    return at
}

fn gcd(left, right) {
    var a = left
    var b = right
    while b != 0 { let next = a % b; a = b; b = next }
    return a
}
''', [case("modular power", eq("m.power(2, 10, 1000)", "24")),
      case("modular inverse", eq("m.inverse(3, 11)", "4")),
      case("modular refuses a missing inverse", raises("m.inverse(2, 4)")),
      case("modular joins congruences", eq("m.crt(2, 3, 3, 5)", "8"))])

    yield mod("integer_roots", "integer square and cube roots",
        "A binary search for the largest integer whose power does not exceed the value; no floating point is involved, so large values stay exact.",
        '''export fn sqrt(value) {
    g.need_int("integer_roots", "value", value)
    if value < 0 { g.fail("integer_roots", "value must not be negative") }
    if value < 2 { return value }
    var low = 1
    var high = value
    while low <= high {
        let mid = low + int((high - low) / 2)
        if mid * mid <= value { low = mid + 1 } else { high = mid - 1 }
    }
    return high
}

export fn cbrt(value) {
    g.need_int("integer_roots", "value", value)
    if value < 0 { g.fail("integer_roots", "value must not be negative") }
    var low = 0
    var high = value
    while low <= high {
        let mid = low + int((high - low) / 2)
        if mid * mid * mid <= value { low = mid + 1 } else { high = mid - 1 }
    }
    return high
}

export fn is_square(value) {
    if value < 0 { return false }
    let root = sqrt(value)
    return root * root == value
}

export fn is_cube(value) {
    if value < 0 { return false }
    let root = cbrt(value)
    return root * root * root == value
}
''', [case("integer_roots takes a square root", eq("m.sqrt(99)", "9")),
      case("integer_roots takes a cube root", eq("m.cbrt(30)", "3")),
      case("integer_roots recognises a square", eq("m.is_square(144)", "true")),
      case("integer_roots rejects a negative", raises("m.sqrt(-1)"))])

    yield mod("rounding", "round to a step, not just to an integer",
        "`to` rounds half away from zero, `floor_to` and `ceil_to` pick a direction, and `truncate_to` drops the remainder.",
        '''export fn to(value, step) {
    if step <= 0 { g.fail("rounding", "step must be positive") }
    var scaled = value / step
    if scaled < 0 { return 0 - int(0 - scaled + 0.5) * step }
    return int(scaled + 0.5) * step
}

export fn floor_to(value, step) {
    if step <= 0 { g.fail("rounding", "step must be positive") }
    var scaled = value / step
    if scaled < 0 { return 0 - (int(0 - scaled) + 1) * step }
    return int(scaled) * step
}

export fn ceil_to(value, step) {
    if step <= 0 { g.fail("rounding", "step must be positive") }
    var scaled = value / step
    if scaled < 0 { return 0 - int(0 - scaled) * step }
    return (int(scaled) + 1) * step
}

export fn truncate_to(value, step) {
    if step <= 0 { g.fail("rounding", "step must be positive") }
    return int(value / step) * step
}
''', [case("rounding rounds to a step", "t.near(m.to(17, 5), 15.0, 1e-9)"),
      case("rounding floors to a step", "t.near(m.floor_to(17, 5), 15.0, 1e-9)"),
      case("rounding ceils to a step", "t.near(m.ceil_to(17, 5), 20.0, 1e-9)"),
      case("rounding refuses a zero step", raises("m.to(1, 0)"))])

    yield mod("percent", "parts of a hundred",
        "`of` is a percentage of a value, `change` is the signed change between two values, and `points` is a difference of percentages.",
        '''export fn of(value, percent) {
    return value * percent / 100.0
}

export fn change(before, after) {
    if before == 0 { g.fail("percent", "the starting value must not be zero") }
    return float(after - before) / float(before) * 100.0
}

export fn points(before, after) {
    return after - before
}

export fn apply(value, percent) {
    return value + value * percent / 100.0
}
''', [case("percent takes a part", "t.near(m.of(200, 15), 30.0, 1e-9)"),
      case("percent measures a change", "t.near(m.change(50, 75), 50.0, 1e-9)"),
      case("percent applies a rate", "t.near(m.apply(200, 10), 220.0, 1e-9)"),
      case("percent refuses a zero base", raises("m.change(0, 1)"))])

    yield mod("ratio", "scale one value to another",
        "`scale` maps a value from one range to another, `lerp` walks between two values, and `inverse_lerp` says where a value sits.",
        '''export fn scale(value, from_low, from_high, to_low, to_high) {
    if from_high == from_low { g.fail("ratio", "the source range must not be empty") }
    return to_low + (value - from_low) * (to_high - to_low) / (from_high - from_low)
}

export fn lerp(low, high, amount) {
    return low + (high - low) * amount
}

export fn inverse_lerp(low, high, value) {
    if high == low { g.fail("ratio", "the range must not be empty") }
    return (value - low) / (high - low)
}

export fn clamp(value, low, high) {
    if high < low { g.fail("ratio", "the range is upside down") }
    if value < low { return low }
    if high < value { return high }
    return value
}
''', [case("ratio scales a value", "t.near(m.scale(5, 0, 10, 0, 100), 50.0, 1e-9)"),
      case("ratio interpolates", "t.near(m.lerp(10, 20, 0.25), 12.5, 1e-9)"),
      case("ratio finds a position", "t.near(m.inverse_lerp(0, 10, 2.5), 0.25, 1e-9)"),
      case("ratio clamps a value", eq("m.clamp(15, 0, 10)", "10"))])

    yield mod("parity", "even, odd and the sign",
        "`is_even` and `is_odd` are defined for negative integers too, because the remainder in Pano keeps the sign of the divisor.",
        '''export fn is_even(value) {
    g.need_int("parity", "value", value)
    return value % 2 == 0
}

export fn is_odd(value) {
    return not is_even(value)
}

export fn sign_of(value) {
    if value < 0 { return -1 }
    if value > 0 { return 1 }
    return 0
}

export fn abs_of(value) {
    if value < 0 { return 0 - value }
    return value
}
''', [case("parity sees an even number", eq("m.is_even(4)", "true")),
      case("parity sees an odd number", eq("m.is_odd(-3)", "true")),
      case("parity gives a sign", eq("m.sign_of(-7)", "-1")),
      case("parity takes an absolute value", eq("m.abs_of(-7)", "7"))])

    yield mod("bits", "count, test and reverse the bits of an integer",
        "A non-negative integer is read as a binary word; `count` is the population count and `reverse` mirrors a fixed width.",
        '''export fn count(value) {
    g.need_int("bits", "value", value)
    var v = value
    if v < 0 { g.fail("bits", "value must not be negative") }
    var total = 0
    while v > 0 {
        total = total + (v & 1)
        v = v >> 1
    }
    return total
}

export fn is_power_of_two(value) {
    if value < 1 { return false }
    return (value & (value - 1)) == 0
}

export fn next_power_of_two(value) {
    if value < 1 { return 1 }
    var out = 1
    while out < value { out = out << 1 }
    return out
}

export fn reverse(value, width) {
    var out = 0
    var v = value
    var i = 0
    while i < width {
        out = (out << 1) | (v & 1)
        v = v >> 1
        i = i + 1
    }
    return out
}

export fn gap(value) {
    var v = value
    var best = 0
    var run = 0
    while v > 0 {
        if v & 1 == 1 {
            if best < run { best = run }
            run = 0
        } else {
            run = run + 1
        }
        v = v >> 1
    }
    return best
}
''', [case("bits counts ones", eq("m.count(13)", "3")),
      case("bits recognises a power of two", eq("m.is_power_of_two(16)", "true")),
      case("bits finds the next power", eq("m.next_power_of_two(17)", "32")),
      case("bits reverses a byte", eq("m.reverse(1, 8)", "128")),
      case("bits measures a gap", eq("m.gap(9)", "2"))])

    yield mod("gray_code", "binary reflected Gray code",
        "The nth Gray code is n xor (n >> 1); decoding folds the bits back down. Consecutive codes differ in one bit.",
        '''export fn encode(value) {
    g.need_int("gray_code", "value", value)
    if value < 0 { g.fail("gray_code", "value must not be negative") }
    return value ^ (value >> 1)
}

export fn decode(value) {
    var out = value
    var shift = 1
    while (value >> shift) > 0 {
        out = out ^ (value >> shift)
        shift = shift + 1
    }
    return out
}

export fn sequence(count) {
    var out = []
    var i = 0
    while i < count { out.push(encode(i)); i = i + 1 }
    return out
}
''', [case("gray_code encodes", eq("m.encode(3)", "2")),
      case("gray_code decodes", eq("m.decode(2)", "3")),
      case("gray_code round-trips", eq("m.decode(m.encode(42))", "42")),
      case("gray_code lists a sequence", eq("m.sequence(4)", "[0, 1, 3, 2]"))])
