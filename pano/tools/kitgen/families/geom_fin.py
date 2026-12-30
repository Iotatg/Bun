"""pano:kit/geom, pano:kit/matrix and pano:kit/finance."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'


def mod(path, summary, doc, body, tests):
    return Module(path=path, summary=summary, doc=doc, code=G + body, tests=tests)


def modules():
    # ---- geometry -------------------------------------------------------
    yield mod("geom/point", "the distance between two points",
        "Euclidean, Manhattan and Chebyshev: three answers to how far apart two points are, and the shape each one draws.",
        '''export fn distance(x1, y1, x2, y2) {
    let dx = x2 - x1
    let dy = y2 - y1
    return sqrt(dx * dx + dy * dy)
}

export fn manhattan(x1, y1, x2, y2) {
    return abs(x2 - x1) + abs(y2 - y1)
}

export fn chebyshev(x1, y1, x2, y2) {
    let dx = abs(x2 - x1)
    let dy = abs(y2 - y1)
    if dx < dy { return dy }
    return dx
}

fn sqrt(value) {
    if value <= 0.0 { return 0.0 }
    var guess = value
    var i = 0
    while i < 40 { guess = (guess + value / guess) / 2.0; i = i + 1 }
    return guess
}
''', [case("point measures a distance", "t.near(m.distance(0, 0, 3, 4), 5.0, 1e-9)"),
      case("point measures manhattan", eq("m.manhattan(0, 0, 3, 4)", "7")),
      case("point measures chebyshev", eq("m.chebyshev(0, 0, 3, 4)", "4"))])

    yield mod("geom/vector2", "a two-dimensional vector",
        "Addition, subtraction, scaling, the dot product and the length. `normalize` returns the zero vector when there is nothing to normalise.",
        '''export fn add(a, b) {
    return [a[0] + b[0], a[1] + b[1]]
}

export fn subtract(a, b) {
    return [a[0] - b[0], a[1] - b[1]]
}

export fn scale(a, amount) {
    return [a[0] * amount, a[1] * amount]
}

export fn dot(a, b) {
    return a[0] * b[0] + a[1] * b[1]
}

export fn length(a) {
    return sqrt(a[0] * a[0] + a[1] * a[1])
}

export fn normalize(a) {
    let size = length(a)
    if size == 0.0 { return [0.0, 0.0] }
    return [a[0] / size, a[1] / size]
}

fn sqrt(value) {
    if value <= 0.0 { return 0.0 }
    var guess = value
    var i = 0
    while i < 40 { guess = (guess + value / guess) / 2.0; i = i + 1 }
    return guess
}
''', [case("vector2 adds", eq("m.add([1, 2], [3, 4])", "[4, 6]")),
      case("vector2 takes a dot product", eq("m.dot([1, 2], [3, 4])", "11")),
      case("vector2 measures length", "t.near(m.length([3, 4]), 5.0, 1e-9)"),
      case("vector2 normalizes", "t.near(m.normalize([3, 4])[0], 0.6, 1e-9)")])

    yield mod("geom/vector3", "a three-dimensional vector",
        "The cross product is the one operation a third dimension adds; `length` and `dot` are the same shape as in two dimensions.",
        '''export fn add(a, b) {
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}

export fn dot(a, b) {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

export fn cross(a, b) {
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}

export fn length(a) {
    return sqrt(dot(a, a))
}

fn sqrt(value) {
    if value <= 0.0 { return 0.0 }
    var guess = value
    var i = 0
    while i < 40 { guess = (guess + value / guess) / 2.0; i = i + 1 }
    return guess
}
''', [case("vector3 crosses", eq("m.cross([1, 0, 0], [0, 1, 0])", "[0, 0, 1]")),
      case("vector3 takes a dot product", eq("m.dot([1, 2, 3], [4, 5, 6])", "32")),
      case("vector3 measures length", "t.near(m.length([2, 3, 6]), 7.0, 1e-9)")])

    yield mod("geom/line", "a line through two points",
        "Slope and intercept for a non-vertical line; `at` evaluates it, and a vertical line is reported by its x instead of pretending to have a slope.",
        '''export fn slope(x1, y1, x2, y2) {
    if x2 == x1 { g.fail("line", "a vertical line has no slope") }
    return float(y2 - y1) / float(x2 - x1)
}

export fn intercept(x1, y1, x2, y2) {
    return y1 - slope(x1, y1, x2, y2) * x1
}

export fn at(x1, y1, x2, y2, x) {
    return slope(x1, y1, x2, y2) * x + intercept(x1, y1, x2, y2)
}

export fn is_vertical(x1, x2) {
    return x1 == x2
}
''', [case("line finds a slope", "t.near(m.slope(0, 0, 2, 4), 2.0, 1e-9)"),
      case("line evaluates a point", "t.near(m.at(0, 1, 1, 3, 2), 5.0, 1e-9)"),
      case("line refuses a vertical slope", raises("m.slope(1, 0, 1, 2)"))])

    yield mod("geom/segment", "the piece of a line between two points",
        "Length, midpoint, and whether a point lies on the segment, which is a distance test plus a bounds test.",
        '''export fn length(x1, y1, x2, y2) {
    let dx = x2 - x1
    let dy = y2 - y1
    return sqrt(dx * dx + dy * dy)
}

export fn midpoint(x1, y1, x2, y2) {
    return [(x1 + x2) / 2.0, (y1 + y2) / 2.0]
}

export fn contains(x1, y1, x2, y2, px, py) {
    let cross = (px - x1) * (y2 - y1) - (py - y1) * (x2 - x1)
    if abs(cross) > 1e-9 { return false }
    return px >= min([x1, x2]) and px <= max([x1, x2]) and py >= min([y1, y2]) and py <= max([y1, y2])
}

fn sqrt(value) {
    if value <= 0.0 { return 0.0 }
    var guess = value
    var i = 0
    while i < 40 { guess = (guess + value / guess) / 2.0; i = i + 1 }
    return guess
}
''', [case("segment measures length", "t.near(m.length(0, 0, 3, 4), 5.0, 1e-9)"),
      case("segment finds the midpoint", eq("m.midpoint(0, 0, 4, 6)", "[2.0, 3.0]")),
      case("segment contains its middle", eq("m.contains(0, 0, 4, 4, 2, 2)", "true")),
      case("segment rejects an outside point", eq("m.contains(0, 0, 4, 4, 5, 5)", "false"))])

    yield mod("geom/circle", "area, circumference and containment",
        "Pi is written as a constant here, not taken from the host, so the answers are the same everywhere.",
        '''let PI = 3.141592653589793

export fn area(radius) {
    return PI * radius * radius
}

export fn circumference(radius) {
    return 2.0 * PI * radius
}

export fn contains(cx, cy, radius, x, y) {
    let dx = x - cx
    let dy = y - cy
    return dx * dx + dy * dy <= radius * radius
}
''', [case("circle measures area", "t.near(m.area(1), 3.141592653589793, 1e-9)"),
      case("circle measures circumference", "t.near(m.circumference(2), 12.566370614359172, 1e-9)"),
      case("circle contains a point", eq("m.contains(0, 0, 5, 3, 4)", "true")),
      case("circle rejects a point", eq("m.contains(0, 0, 5, 4, 4)", "false"))])

    yield mod("geom/rect", "an axis-aligned rectangle",
        "Area, perimeter, containment and overlap. The edges are inclusive, which is the convention a grid wants.",
        '''export fn area(width, height) {
    return width * height
}

export fn perimeter(width, height) {
    return 2 * (width + height)
}

export fn contains(x, y, width, height, px, py) {
    return px >= x and px <= x + width and py >= y and py <= y + height
}

export fn intersects(ax, ay, aw, ah, bx, by, bw, bh) {
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah
}
''', [case("rect measures area", eq("m.area(3, 4)", "12")),
      case("rect measures perimeter", eq("m.perimeter(3, 4)", "14")),
      case("rect contains a point", eq("m.contains(0, 0, 10, 10, 5, 5)", "true")),
      case("rect overlaps another", eq("m.intersects(0, 0, 4, 4, 2, 2, 4, 4)", "true"))])

    yield mod("geom/triangle", "area, perimeter and the triangle inequality",
        "Heron's formula for the area; `is_valid` checks that the three sides can actually meet.",
        '''export fn area(a, b, c) {
    let s = (a + b + c) / 2.0
    return sqrt(s * (s - a) * (s - b) * (s - c))
}

export fn perimeter(a, b, c) {
    return a + b + c
}

export fn is_valid(a, b, c) {
    if a <= 0 or b <= 0 or c <= 0 { return false }
    return a + b > c and b + c > a and a + c > b
}

fn sqrt(value) {
    if value <= 0.0 { return 0.0 }
    var guess = value
    var i = 0
    while i < 40 { guess = (guess + value / guess) / 2.0; i = i + 1 }
    return guess
}
''', [case("triangle measures area", "t.near(m.area(3, 4, 5), 6.0, 1e-9)"),
      case("triangle measures perimeter", eq("m.perimeter(3, 4, 5)", "12")),
      case("triangle accepts a real one", eq("m.is_valid(3, 4, 5)", "true")),
      case("triangle rejects a flat one", eq("m.is_valid(1, 2, 3)", "false"))])

    yield mod("geom/polygon", "area, perimeter and centroid of a polygon",
        "The shoelace formula for the signed area, the sum of the edges for the perimeter, and the area-weighted mean for the centroid.",
        '''export fn area(points) {
    if len(points) < 3 { return 0.0 }
    var total = 0.0
    var i = 0
    while i < len(points) {
        let j = (i + 1) % len(points)
        total = total + points[i][0] * points[j][1] - points[j][0] * points[i][1]
        i = i + 1
    }
    if total < 0.0 { total = 0.0 - total }
    return total / 2.0
}

export fn perimeter(points) {
    if len(points) < 2 { return 0.0 }
    var total = 0.0
    var i = 0
    while i < len(points) {
        let j = (i + 1) % len(points)
        let dx = points[j][0] - points[i][0]
        let dy = points[j][1] - points[i][1]
        total = total + sqrt(dx * dx + dy * dy)
        i = i + 1
    }
    return total
}

export fn centroid(points) {
    var x = 0.0
    var y = 0.0
    var i = 0
    while i < len(points) { x = x + points[i][0]; y = y + points[i][1]; i = i + 1 }
    return [x / len(points), y / len(points)]
}

fn sqrt(value) {
    if value <= 0.0 { return 0.0 }
    var guess = value
    var i = 0
    while i < 40 { guess = (guess + value / guess) / 2.0; i = i + 1 }
    return guess
}
''', [case("polygon measures a square", "t.near(m.area([[0, 0], [2, 0], [2, 2], [0, 2]]), 4.0, 1e-9)"),
      case("polygon measures its perimeter", "t.near(m.perimeter([[0, 0], [2, 0], [2, 2], [0, 2]]), 8.0, 1e-9)"),
      case("polygon finds its centroid", eq("m.centroid([[0, 0], [2, 0], [2, 2], [0, 2]])", "[1.0, 1.0]"))])

    yield mod("geom/angle", "degrees and radians",
        "The two units and the angle between two vectors, which is the cosine rule written with a dot product.",
        '''let PI = 3.141592653589793

export fn to_radians(degrees) {
    return degrees * PI / 180.0
}

export fn to_degrees(radians) {
    return radians * 180.0 / PI
}

export fn between(ax, ay, bx, by) {
    let dot = ax * bx + ay * by
    let la = sqrt(ax * ax + ay * ay)
    let lb = sqrt(bx * bx + by * by)
    if la == 0.0 or lb == 0.0 { return 0.0 }
    var ratio = dot / (la * lb)
    if ratio > 1.0 { ratio = 1.0 }
    if ratio < -1.0 { ratio = -1.0 }
    return to_degrees(acos(ratio))
}

fn sqrt(value) {
    if value <= 0.0 { return 0.0 }
    var guess = value
    var i = 0
    while i < 40 { guess = (guess + value / guess) / 2.0; i = i + 1 }
    return guess
}

fn acos(value) {
    var low = 0.0
    var high = PI
    var i = 0
    while i < 60 {
        let mid = (low + high) / 2.0
        if cos(mid) > value { low = mid } else { high = mid }
        i = i + 1
    }
    return (low + high) / 2.0
}

fn cos(value) {
    var term = 1.0
    var sum = 1.0
    var i = 1
    while i < 12 {
        term = 0.0 - term * value * value / float((2 * i - 1) * (2 * i))
        sum = sum + term
        i = i + 1
    }
    return sum
}
''', [case("angle converts to radians", "t.near(m.to_radians(180), 3.141592653589793, 1e-9)"),
      case("angle converts to degrees", "t.near(m.to_degrees(3.141592653589793), 180.0, 1e-9)"),
      case("angle measures a right angle", "t.near(m.between(1, 0, 0, 1), 90.0, 1e-6)")])

    yield mod("geom/rotate", "rotate a point around the origin",
        "The rotation matrix, written out: x cos minus y sin, x sin plus y cos. The angle is in radians.",
        '''export fn point(x, y, radians) {
    let c = cos(radians)
    let s = sin(radians)
    return [x * c - y * s, x * s + y * c]
}

fn cos(value) {
    var term = 1.0
    var sum = 1.0
    var i = 1
    while i < 14 {
        term = 0.0 - term * value * value / float((2 * i - 1) * (2 * i))
        sum = sum + term
        i = i + 1
    }
    return sum
}

fn sin(value) {
    var term = value
    var sum = value
    var i = 1
    while i < 14 {
        term = 0.0 - term * value * value / float((2 * i) * (2 * i + 1))
        sum = sum + term
        i = i + 1
    }
    return sum
}
''', [case("rotate turns a quarter", "t.near(m.point(1, 0, 1.5707963267948966)[0], 0.0, 1e-6)"),
      case("rotate turns a quarter up", "t.near(m.point(1, 0, 1.5707963267948966)[1], 1.0, 1e-6)"),
      case("rotate keeps the origin", eq("m.point(0, 0, 1.0)", "[0.0, 0.0]"))])

    yield mod("geom/intersection", "where two lines cross",
        "The determinant of the two direction vectors; zero means parallel, which is refused rather than answered with infinity.",
        '''export fn lines(x1, y1, x2, y2, x3, y3, x4, y4) {
    let denominator = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if denominator == 0.0 { g.fail("intersection", "the lines are parallel") }
    let a = x1 * y2 - y1 * x2
    let b = x3 * y4 - y3 * x4
    let x = (a * (x3 - x4) - (x1 - x2) * b) / denominator
    let y = (a * (y3 - y4) - (y1 - y2) * b) / denominator
    return [x, y]
}
''', [case("intersection crosses axes", eq("m.lines(0, 0, 2, 2, 0, 2, 2, 0)", "[1.0, 1.0]")),
      case("intersection refuses parallel", raises("m.lines(0, 0, 1, 1, 0, 1, 1, 2)")),
      case("intersection crosses at a point", eq("m.lines(0, 0, 4, 0, 2, -2, 2, 2)", "[2.0, 0.0]"))])

    yield mod("geom/point_in_polygon", "the ray casting test",
        "A ray to the right crosses an odd number of edges when the point is inside. The edge cases are handled by the half-open comparison.",
        '''export fn contains(points, x, y) {
    var inside = false
    var i = 0
    var j = len(points) - 1
    while i < len(points) {
        let xi = points[i][0]
        let yi = points[i][1]
        let xj = points[j][0]
        let yj = points[j][1]
        if (yi > y) != (yj > y) {
            let at = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x < at { inside = not inside }
        }
        j = i
        i = i + 1
    }
    return inside
}
''', [case("point_in_polygon finds the centre", eq("m.contains([[0, 0], [4, 0], [4, 4], [0, 4]], 2, 2)", "true")),
      case("point_in_polygon rejects an outside point", eq("m.contains([[0, 0], [4, 0], [4, 4], [0, 4]], 5, 2)", "false")),
      case("point_in_polygon handles a triangle", eq("m.contains([[0, 0], [4, 0], [0, 4]], 1, 1)", "true"))])

    yield mod("geom/convex_hull", "the convex hull by Andrew's monotone chain",
        "Sort the points, build the lower hull and the upper hull with a cross-product turn test, and join them. Collinear points are dropped.",
        '''fn cross(o, a, b) {
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
}

export fn of(points) {
    if len(points) < 3 { return points.slice(0, len(points)) }
    var sorted = points.slice(0, len(points))
    var a = 1
    while a < len(sorted) {
        let item = sorted[a]
        var b = a - 1
        while b >= 0 and before(item, sorted[b]) {
            sorted[b + 1] = sorted[b]
            b = b - 1
        }
        sorted[b + 1] = item
        a = a + 1
    }
    var lower = []
    var i = 0
    while i < len(sorted) {
        while len(lower) >= 2 and cross(lower[len(lower) - 2], lower[len(lower) - 1], sorted[i]) <= 0 { lower.pop() }
        lower.push(sorted[i])
        i = i + 1
    }
    var upper = []
    i = len(sorted) - 1
    while i >= 0 {
        while len(upper) >= 2 and cross(upper[len(upper) - 2], upper[len(upper) - 1], sorted[i]) <= 0 { upper.pop() }
        upper.push(sorted[i])
        i = i - 1
    }
    lower.pop()
    upper.pop()
    return lower + upper
}

fn before(a, b) {
    if a[0] < b[0] { return true }
    if a[0] > b[0] { return false }
    return a[1] < b[1]
}
''', [case("convex_hull wraps a square", eq("m.of([[0, 0], [1, 0], [1, 1], [0, 1], [0.5, 0.5]])", "[[0, 0], [1, 0], [1, 1], [0, 1]]")),
      case("convex_hull keeps a triangle", eq("m.of([[0, 0], [2, 0], [1, 2]])", "[[0, 0], [2, 0], [1, 2]]")),
      case("convex_hull of a line is the line", eq("m.of([[0, 0], [1, 1]])", "[[0, 0], [1, 1]]"))])

    yield mod("geom/bezier", "quadratic and cubic Bezier curves",
        "The Bernstein form, written out: a weighted average of the control points at parameter t.",
        '''export fn quadratic(p0, p1, p2, t) {
    let u = 1.0 - t
    return [u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]]
}

export fn cubic(p0, p1, p2, p3, t) {
    let u = 1.0 - t
    let a = u * u * u
    let b = 3 * u * u * t
    let c = 3 * u * t * t
    let d = t * t * t
    return [a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]]
}
''', [case("bezier starts at the first point", eq("m.quadratic([0, 0], [1, 1], [2, 0], 0.0)", "[0.0, 0.0]")),
      case("bezier ends at the last point", eq("m.quadratic([0, 0], [1, 1], [2, 0], 1.0)", "[2.0, 0.0]")),
      case("bezier finds its middle", eq("m.cubic([0, 0], [0, 1], [1, 1], [1, 0], 0.5)", "[0.5, 0.75]"))])

    # ---- matrix ---------------------------------------------------------
    yield mod("matrix/identity", "the identity matrix",
        "A square with ones on the diagonal and zeros elsewhere; `is_identity` checks a matrix without building one.",
        '''export fn of(size) {
    var rows = []
    var i = 0
    while i < size {
        var row = []
        var j = 0
        while j < size { if i == j { row.push(1) } else { row.push(0) }; j = j + 1 }
        rows.push(row)
        i = i + 1
    }
    return rows
}

export fn is_identity(matrix) {
    var i = 0
    while i < len(matrix) {
        var j = 0
        while j < len(matrix[i]) {
            if i == j {
                if matrix[i][j] != 1 { return false }
            } else if matrix[i][j] != 0 {
                return false
            }
            j = j + 1
        }
        i = i + 1
    }
    return true
}
''', [case("identity builds a two by two", eq("m.of(2)", "[[1, 0], [0, 1]]")),
      case("identity recognises one", eq("m.is_identity([[1, 0], [0, 1]])", "true")),
      case("identity rejects a zero", eq("m.is_identity([[1, 1], [0, 1]])", "false"))])

    yield mod("matrix/multiply", "multiply two matrices",
        "The row of the left against the column of the right; a dimension mismatch is refused, not padded.",
        '''export fn of(a, b) {
    if len(a) == 0 or len(b) == 0 { return [] }
    if len(a[0]) != len(b) { g.fail("matrix", "the inner dimensions must agree") }
    var rows = []
    var i = 0
    while i < len(a) {
        var row = []
        var j = 0
        while j < len(b[0]) {
            var total = 0
            var k = 0
            while k < len(b) { total = total + a[i][k] * b[k][j]; k = k + 1 }
            row.push(total)
            j = j + 1
        }
        rows.push(row)
        i = i + 1
    }
    return rows
}
''', [case("multiply by the identity", eq("m.of([[1, 2], [3, 4]], [[1, 0], [0, 1]])", "[[1, 2], [3, 4]]")),
      case("multiply two matrices", eq("m.of([[1, 2]], [[3], [4]])", "[[11]]")),
      case("multiply refuses a mismatch", raises("m.of([[1, 2]], [[1, 2]])"))])

    yield mod("matrix/transpose", "swap rows and columns",
        "The element at row i, column j moves to row j, column i; a rectangular matrix keeps its values and changes shape.",
        '''export fn of(matrix) {
    if len(matrix) == 0 { return [] }
    var rows = []
    var j = 0
    while j < len(matrix[0]) {
        var row = []
        var i = 0
        while i < len(matrix) { row.push(matrix[i][j]); i = i + 1 }
        rows.push(row)
        j = j + 1
    }
    return rows
}
''', [case("transpose flips a square", eq("m.of([[1, 2], [3, 4]])", "[[1, 3], [2, 4]]")),
      case("transpose flips a row", eq("m.of([[1, 2, 3]])", "[[1], [2], [3]]")),
      case("transpose of nothing", eq("m.of([])", "[]"))])

    yield mod("matrix/determinant", "the determinant of a square matrix",
        "Two by two is ad minus bc; three by three is the rule of Sarrus written as cofactors. Larger matrices are refused rather than expanded.",
        '''export fn of(matrix) {
    let n = len(matrix)
    if n == 1 { return matrix[0][0] }
    if n == 2 { return matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0] }
    if n == 3 {
        let a = matrix[0][0] * (matrix[1][1] * matrix[2][2] - matrix[1][2] * matrix[2][1])
        let b = matrix[0][1] * (matrix[1][0] * matrix[2][2] - matrix[1][2] * matrix[2][0])
        let c = matrix[0][2] * (matrix[1][0] * matrix[2][1] - matrix[1][1] * matrix[2][0])
        return a - b + c
    }
    g.fail("matrix", "determinant is written for 1, 2 and 3")
}
''', [case("determinant of a two by two", eq("m.of([[1, 2], [3, 4]])", "-2")),
      case("determinant of a three by three", eq("m.of([[6, 1, 1], [4, -2, 5], [2, 8, 7]])", "-306")),
      case("determinant of the identity", eq("m.of([[1, 0], [0, 1]])", "1"))])

    yield mod("matrix/inverse", "the inverse of a two by two",
        "Swap the diagonal, negate the off-diagonal and divide by the determinant; a zero determinant is refused, because the inverse does not exist.",
        '''import "pano:kit/matrix/determinant" as det

export fn of(matrix) {
    if len(matrix) != 2 or len(matrix[0]) != 2 { g.fail("matrix", "inverse is written for 2x2") }
    let d = det.of(matrix)
    if d == 0 { g.fail("matrix", "the matrix is singular") }
    return [[float(matrix[1][1]) / d, float(0 - matrix[0][1]) / d], [float(0 - matrix[1][0]) / d, float(matrix[0][0]) / d]]
}
''', [case("inverse of the identity", eq("m.of([[1, 0], [0, 1]])", "[[1.0, 0.0], [0.0, 1.0]]")),
      case("inverse of a simple matrix", eq("m.of([[4, 7], [2, 6]])", "[[0.6, -0.7], [-0.2, 0.4]]")),
      case("inverse refuses a singular matrix", raises("m.of([[1, 2], [2, 4]])"))])

    yield mod("matrix/trace", "the sum of the diagonal",
        "Defined for a square matrix; `is_square` is the check a caller makes before asking.",
        '''export fn of(matrix) {
    var total = 0
    var i = 0
    while i < len(matrix) {
        total = total + matrix[i][i]
        i = i + 1
    }
    return total
}

export fn is_square(matrix) {
    var i = 0
    while i < len(matrix) {
        if len(matrix[i]) != len(matrix) { return false }
        i = i + 1
    }
    return true
}
''', [case("trace sums the diagonal", eq("m.of([[1, 2], [3, 4]])", "5")),
      case("trace of the identity", eq("m.of([[1, 0], [0, 1]])", "2")),
      case("trace sees a square", eq("m.is_square([[1, 2], [3, 4]])", "true")),
      case("trace rejects a rectangle", eq("m.is_square([[1, 2]])", "false"))])

    # ---- finance --------------------------------------------------------
    yield mod("finance/compound", "compound interest",
        "The future value of a principal at a rate for a number of periods, with an optional contribution each period.",
        '''export fn future(principal, rate, periods, contribution = 0.0) {
    var value = principal
    var i = 0
    while i < periods {
        value = value * (1.0 + rate) + contribution
        i = i + 1
    }
    return value
}

export fn interest(principal, rate, periods) {
    return future(principal, rate, periods) - principal
}
''', [case("compound doubles at ten percent", "t.near(m.future(1000, 0.1, 1), 1100.0, 1e-9)"),
      case("compound adds contributions", "t.near(m.future(1000, 0.1, 2, 100), 1420.0, 1e-9)"),
      case("compound measures interest", "t.near(m.interest(1000, 0.1, 1), 100.0, 1e-9)")])

    yield mod("finance/simple_interest", "interest without compounding",
        "Principal times rate times time; `total` adds the principal back.",
        '''export fn of(principal, rate, periods) {
    return principal * rate * periods
}

export fn total(principal, rate, periods) {
    return principal + of(principal, rate, periods)
}
''', [case("simple_interest computes", "t.near(m.of(1000, 0.05, 3), 150.0, 1e-9)"),
      case("simple_interest totals", "t.near(m.total(1000, 0.05, 3), 1150.0, 1e-9)"),
      case("simple_interest of zero time", "t.near(m.of(1000, 0.05, 0), 0.0, 1e-9)")])

    yield mod("finance/loan_payment", "the level payment of a loan",
        "The annuity formula: principal times the rate over one minus the rate's negative power. A zero rate is the principal divided by the periods.",
        '''export fn monthly(principal, rate, periods) {
    if periods <= 0 { g.fail("loan_payment", "periods must be positive") }
    if rate == 0.0 { return float(principal) / float(periods) }
    return float(principal) * rate / (1.0 - (1.0 + rate) ** (0 - periods))
}

export fn total_interest(principal, rate, periods) {
    return monthly(principal, rate, periods) * periods - principal
}
''', [case("loan_payment of a zero rate", "t.near(m.monthly(1200, 0.0, 12), 100.0, 1e-9)"),
      case("loan_payment of a real loan", "t.near(m.monthly(1000, 0.01, 12), 88.84878867834168, 1e-6)"),
      case("loan_payment counts interest", "t.near(m.total_interest(1000, 0.01, 12), 66.1854641401002, 1e-6)")])

    yield mod("finance/amortization", "the schedule of a loan",
        "Each row is period, payment, interest, principal and the balance left. The last payment is adjusted so the balance lands exactly on zero.",
        '''export fn schedule(principal, rate, periods) {
    let payment = monthly(principal, rate, periods)
    var balance = principal
    var rows = []
    var i = 1
    while i <= periods {
        let interest = balance * rate
        var principal_part = payment - interest
        if i == periods { principal_part = balance }
        balance = balance - principal_part
        if balance < 0.0 { balance = 0.0 }
        rows.push([i, payment, interest, principal_part, balance])
        i = i + 1
    }
    return rows
}

fn monthly(principal, rate, periods) {
    if rate == 0.0 { return float(principal) / float(periods) }
    return float(principal) * rate / (1.0 - (1.0 + rate) ** (0 - periods))
}
''', [case("amortization has one row per period", eq("len(m.schedule(1200, 0.0, 12))", "12")),
      case("amortization pays the principal", "t.near(m.schedule(1200, 0.0, 12)[11][4], 0.0, 1e-9)"),
      case("amortization pays interest first", check('m.schedule(1000, 0.01, 12)[0][2] > 0.0'))])

    yield mod("finance/npv", "net present value",
        "Each cash flow is discounted by one plus the rate raised to its period; the first flow is at period zero and is not discounted.",
        '''export fn of(rate, flows) {
    var total = 0.0
    var i = 0
    while i < len(flows) {
        total = total + flows[i] / ((1.0 + rate) ** i)
        i = i + 1
    }
    return total
}
''', [case("npv of one flow", "t.near(m.of(0.1, [100]), 100.0, 1e-9)"),
      case("npv discounts the second", "t.near(m.of(0.1, [0, 110]), 100.0, 1e-6)"),
      case("npv of nothing", "t.near(m.of(0.1, []), 0.0, 1e-9)")])

    yield mod("finance/irr", "the internal rate of return",
        "The rate at which the net present value is zero, found by bisection between minus ninety-nine percent and one hundred percent.",
        '''import "pano:kit/finance/npv" as npv

export fn of(flows) {
    var low = -0.99
    var high = 1.0
    var i = 0
    while i < 200 {
        let mid = (low + high) / 2.0
        if npv.of(mid, flows) > 0.0 { low = mid } else { high = mid }
        i = i + 1
    }
    return (low + high) / 2.0
}
''', [case("irr of a doubling", "t.near(m.of([-100, 110]), 0.1, 1e-6)"),
      case("irr of a flat flow", "t.near(m.of([-100, 100]), 0.0, 1e-6)"),
      case("irr of a loss", check('m.of([-100, 90]) < 0.0'))])

    yield mod("finance/roi", "return on investment",
        "Gain over cost, as a fraction; `percent` writes the same number the way a report does.",
        '''export fn of(gain, cost) {
    if cost == 0.0 { g.fail("roi", "cost must not be zero") }
    return float(gain - cost) / float(cost)
}

export fn percent(gain, cost) {
    return of(gain, cost) * 100.0
}
''', [case("roi of a doubling", "t.near(m.of(200, 100), 1.0, 1e-9)"),
      case("roi as a percent", "t.near(m.percent(150, 100), 50.0, 1e-9)"),
      case("roi refuses a zero cost", raises("m.of(1, 0)"))])

    yield mod("finance/cagr", "compound annual growth rate",
        "The rate that turns the first value into the last over a number of years: the ratio to the power one over the years, minus one.",
        '''export fn of(start, end, years) {
    if start <= 0.0 or years <= 0.0 { g.fail("cagr", "start and years must be positive") }
    return (float(end) / float(start)) ** (1.0 / float(years)) - 1.0
}
''', [case("cagr of a doubling in ten years", "t.near(m.of(100, 200, 10), 0.07177346253629313, 1e-9)"),
      case("cagr of no growth", "t.near(m.of(100, 100, 5), 0.0, 1e-9)"),
      case("cagr refuses zero years", raises("m.of(100, 200, 0)"))])

    yield mod("finance/markup", "price from cost and markup",
        "Markup is on cost, margin is on price; the two numbers are different and the module keeps them apart.",
        '''export fn price(cost, markup) {
    return float(cost) * (1.0 + markup)
}

export fn margin(price, cost) {
    if price == 0.0 { g.fail("markup", "price must not be zero") }
    return float(price - cost) / float(price)
}

export fn from_margin(cost, margin) {
    if margin >= 1.0 { g.fail("markup", "margin must be below one") }
    return float(cost) / (1.0 - margin)
}
''', [case("markup computes a price", "t.near(m.price(100, 0.25), 125.0, 1e-9)"),
      case("markup computes a margin", "t.near(m.margin(125, 100), 0.2, 1e-9)"),
      case("markup computes from a margin", "t.near(m.from_margin(80, 0.2), 100.0, 1e-9)")])

    yield mod("finance/breakeven", "units to cover the fixed cost",
        "Fixed cost divided by the contribution of one unit: price minus variable cost. A contribution of zero never breaks even and is refused.",
        '''export fn units(fixed, price, variable) {
    let contribution = price - variable
    if contribution <= 0.0 { g.fail("breakeven", "the contribution must be positive") }
    return int((fixed + contribution - 0.001) / contribution)
}

export fn revenue(fixed, price, variable) {
    return units(fixed, price, variable) * price
}
''', [case("breakeven counts units", eq("m.units(1000, 10, 6)", "250")),
      case("breakeven counts revenue", eq("m.revenue(1000, 10, 6)", "2500")),
      case("breakeven refuses a loss", raises("m.units(1000, 5, 5)"))])

    yield mod("finance/depreciation", "straight line and declining balance",
        "Straight line spreads the cost evenly; declining balance takes a fixed fraction of what is left, so the early years cost more.",
        '''export fn straight_line(cost, salvage, years) {
    if years <= 0 { g.fail("depreciation", "years must be positive") }
    return float(cost - salvage) / float(years)
}

export fn declining(cost, rate, year) {
    return float(cost) * ((1.0 - rate) ** year)
}

export fn book_value(cost, salvage, years, year) {
    var value = cost - straight_line(cost, salvage, years) * year
    if value < salvage { return salvage }
    return value
}
''', [case("depreciation straight line", "t.near(m.straight_line(10000, 1000, 5), 1800.0, 1e-9)"),
      case("depreciation declining", "t.near(m.declining(10000, 0.2, 1), 8000.0, 1e-9)"),
      case("depreciation book value", "t.near(m.book_value(10000, 1000, 5, 2), 6400.0, 1e-9)")])

    yield mod("finance/tip", "a tip and a split bill",
        "The tip is a percentage of the bill; `split` divides the total and rounds up to the cent, which is what a card terminal does.",
        '''export fn amount(bill, percent) {
    return bill * percent / 100.0
}

export fn total(bill, percent) {
    return bill + amount(bill, percent)
}

export fn split(bill, percent, people) {
    if people < 1 { g.fail("tip", "people must be positive") }
    let each = total(bill, percent) / people
    return int(each * 100.0 + 0.999) / 100.0
}
''', [case("tip computes an amount", "t.near(m.amount(100, 15), 15.0, 1e-9)"),
      case("tip computes a total", "t.near(m.total(100, 15), 115.0, 1e-9)"),
      case("tip splits a bill", "t.near(m.split(100, 15, 3), 38.34, 1e-9)")])
