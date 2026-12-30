from .dict import PanoDict, DICT_METHODS
from .errors import PanoRuntimeError
from .generators import is_generator
from .ints import check as check_int
from .methods import LIST_METHODS, SECRET_METHODS, STRING_METHODS
from .set import PanoSet, SET_METHODS
from .values import (
    Builtin, PanoBytes, PanoErrorValue, PanoFunction, PanoSecret, PanoStruct,
    copy_value, is_number, is_truthy, stringify, values_equal,
)

STRUCT_METHODS = {}


def make_struct(type_name, field_names, field_values):
    """Build a struct value from the values of its fields.

    A struct is a value type, so the values of its fields are copied.
    The copy happens here and not at the call of the constructor, so
    that every engine builds the same value.
    """
    fields = {}
    for name, value in zip(field_names, field_values):
        fields[name] = copy_value(value)
    return PanoStruct(type_name, fields, list(field_names))


def get_field(obj, name):
    """Read one field of a struct, or one key of a dictionary."""
    if isinstance(obj, PanoDict):
        # A dictionary can carry named fields too, the way a JavaScript
        # object does; a missing key reads as null.
        return obj.get(name)
    if not isinstance(obj, PanoStruct):
        raise PanoRuntimeError(
            "type '%s' has no field '%s'" % (type_name(obj), name))
    if name not in obj.fields:
        raise PanoRuntimeError(
            "unknown field '%s' on %s" % (name, obj.type_name))
    return obj.fields[name]


def unpack_import(arg):
    """The operand of an import instruction.

    Both the Python compiler and the self-hosted compiler now emit the
    three-element form ``(path, names, alias)``, where ``alias`` is the
    namespace name or ``None`` for a plain import. The two-element form
    ``(path, names)`` is the original one, kept here so that code compiled
    before namespace imports still runs.
    """
    if len(arg) >= 3:
        return arg[0], arg[1], arg[2]
    return arg[0], arg[1], None


class NamespaceMethod:
    """An exported function reached through ``ns.name(...)``.

    A namespace is a struct, so in the grammar ``ns.name(...)`` is a
    method call. Every engine passes ``method_call`` a callback that runs
    a function value; this handler uses that callback, with no receiver
    prepended, so no engine needs a special case and all four keep the
    same semantics.
    """

    needs_call = True

    def __init__(self, function):
        self.function = function

    def __call__(self, receiver, args, call):
        return call(self.function, args)


def module_namespace(exports, path):
    """Bind the exports of a module as one read-only struct value.

    The type name carries the module path, so two modules with an export
    of the same name never share a method table. A namespace is a struct,
    so ``ns.name`` uses exactly the same field read as any other struct
    and every engine builds the same value. Fields are copied for the
    same reason a struct constructor copies its fields: a value type
    must not alias the module's own bindings.
    """
    fields = {name: copy_value(value) for name, value in exports.items()}
    type_name = "module:" + path
    table = STRUCT_METHODS.setdefault(type_name, {})
    table.clear()
    for name, value in fields.items():
        if isinstance(value, (PanoFunction, Builtin)):
            table[name] = NamespaceMethod(value)
    # The dispatch cache is keyed by (type, method); a fresh import may
    # bring fresh function values, so old entries must not survive.
    for key in [key for key in _METHOD_DISPATCH if key[0] == type_name]:
        del _METHOD_DISPATCH[key]
    return PanoStruct(type_name, fields, list(fields.keys()))


def set_field(obj, name, value):
    """Write one field of a struct."""
    if not isinstance(obj, PanoStruct):
        raise PanoRuntimeError(
            "type '%s' has no field '%s'" % (type_name(obj), name))
    if name not in obj.fields:
        raise PanoRuntimeError(
            "unknown field '%s' on %s" % (name, obj.type_name))
    obj.fields[name] = value


def register_impl(type_name, method, function):
    """Record the implementation of a method of a struct type."""
    table = STRUCT_METHODS.setdefault(type_name, {})
    table[method] = function
    _METHOD_DISPATCH.pop((type_name, method), None)


def struct_method(type_name, method):
    """Find the implementation of a method of a struct type."""
    table = STRUCT_METHODS.get(type_name, {})
    if method not in table:
        raise PanoRuntimeError(
            "unknown method '%s' on %s" % (method, type_name))
    return table[method]


def has_next(value):
    """Whether a value answers a `next` method.

    A value of a struct is an iterator when its type declares the
    method, the way a type is a part of a protocol in the type system.
    """
    return (isinstance(value, PanoStruct)
            and "next" in STRUCT_METHODS.get(value.type_name, {}))


def protocol_iterator(value, call):
    """The items a value gives one at a time through `next`.

    A value may answer with an option: `some(item)` is the next item and
    `none()` is the end of the sequence, so the answers themselves say
    when the loop is over. `call` runs the `next` method of the value
    and is given by the engine that walks the loop, because a method of
    a struct borrows its receiver and only the engine may borrow.
    """
    while True:
        step = call()
        if not isinstance(step, PanoDict):
            raise PanoRuntimeError(
                "the 'next' method of %s has to answer with an option"
                % value.type_name)
        if step.has("some"):
            yield step.get("some")
            continue
        if step.has("none"):
            return
        raise PanoRuntimeError(
            "the 'next' method of %s has to answer with an option"
            % value.type_name)


def iterate(value):
    """The iterator of the items of a value.

    A dict gives its keys, a set gives its values, and a list and a
    string give their items, the way they always did. A generator
    gives its own values one at a time. A value of another kind is
    not iterable here: an engine that wants the `next` of a struct
    asks for `protocol_iterator` with its own way of calling a method.
    """
    if isinstance(value, (list, str)):
        return iter(value)
    if isinstance(value, PanoDict):
        return iter(value.keys())
    if isinstance(value, PanoSet):
        return iter(value.values())
    if is_generator(value):
        return iter(value)
    raise PanoRuntimeError("value is not iterable")


def binary_op(op, left, right):
    if op == "+":
        if isinstance(left, str) and isinstance(right, str):
            return left + right
        if isinstance(left, list) and isinstance(right, list):
            return left + right
        if isinstance(left, PanoBytes) and isinstance(right, PanoBytes):
            return PanoBytes(bytes(left.data) + bytes(right.data))
        if is_number(left) and is_number(right):
            if type(left) is int and type(right) is int:
                return check_int(left + right)
            return left + right
        if isinstance(left, str) or isinstance(right, str):
            return stringify(left) + stringify(right)
        raise PanoRuntimeError("unsupported operands for '+'")
    if op in ("-", "*", "%"):
        if isinstance(left, PanoSet) and isinstance(right, PanoSet):
            if op == "-":
                return left.difference(right)
        if op == "*":
            # A string repeated by a count is its own operation, not a
            # multiplication of two numbers.  Either operand order works;
            # a negative or non-integral count is not a repetition.
            if isinstance(left, str) and type(right) is int:
                if right < 0:
                    raise PanoRuntimeError("string repeat count is negative")
                if right >= 100000:
                    raise PanoRuntimeError("string repeat count is too large")
                if left and len(left) * right > 10_000_000:
                    raise PanoRuntimeError("string repeat result is too large")
                return left * right
            if isinstance(right, str) and type(left) is int:
                if left < 0:
                    raise PanoRuntimeError("string repeat count is negative")
                if left >= 100000:
                    raise PanoRuntimeError("string repeat count is too large")
                if right and len(right) * left > 10_000_000:
                    raise PanoRuntimeError("string repeat result is too large")
                return right * left
        if not (is_number(left) and is_number(right)):
            raise PanoRuntimeError("unsupported operands for '%s'" % op)
        if op == "%":
            if right == 0:
                raise PanoRuntimeError("division by zero")
            return left % right
        if type(left) is int and type(right) is int:
            return check_int(left - right if op == "-" else left * right)
        return left - right if op == "-" else left * right
    if op == "/":
        if not (is_number(left) and is_number(right)):
            raise PanoRuntimeError("unsupported operands for '/'")
        if right == 0:
            raise PanoRuntimeError("division by zero")
        if isinstance(left, int) and isinstance(right, int):
            return check_int(left // right)
        return left / right
    if op == "//":
        # The word operator `div`: explicit floor division.  `/` already
        # floors two integers, but `div` says the intent out loud and also
        # works when one operand is a float.
        if not (is_number(left) and is_number(right)):
            raise PanoRuntimeError("unsupported operands for 'div'")
        if right == 0:
            raise PanoRuntimeError("division by zero")
        if isinstance(left, int) and isinstance(right, int):
            return check_int(left // right)
        return left // right
    if op == "**":
        return power(left, right)
    if op in ("&", "|", "^", "<<", ">>"):
        if isinstance(left, PanoSet) and isinstance(right, PanoSet):
            if op == "|":
                return left.union(right)
            if op == "&":
                return left.intersection(right)
            if op == "^":
                return left.difference(right).union(
                    right.difference(left))
        if type(left) is not int or type(right) is not int:
            raise PanoRuntimeError("unsupported operands for '%s'" % op)
        if op == "&":
            return left & right
        if op == "|":
            return left | right
        if op == "^":
            return left ^ right
        if right < 0:
            raise PanoRuntimeError("negative shift count")
        if op == "<<":
            return check_int(left << right)
        return left >> right
    if op in ("<", "<=", ">", ">="):
        if (is_number(left) and is_number(right)) or (
                isinstance(left, str) and isinstance(right, str)):
            if op == "<":
                return left < right
            if op == "<=":
                return left <= right
            if op == ">":
                return left > right
            return left >= right
        raise PanoRuntimeError("unsupported operands for '%s'" % op)
    if op == "==":
        return values_equal(left, right)
    if op == "!=":
        return not values_equal(left, right)
    raise PanoRuntimeError("unknown operator '%s'" % op)


def unary_op(op, operand):
    if op == "-":
        if not is_number(operand):
            raise PanoRuntimeError("unary '-' expects a number")
        if type(operand) is int:
            return check_int(-operand)
        return -operand
    if op == "~":
        if type(operand) is not int:
            raise PanoRuntimeError("unary '~' expects an integer")
        return check_int(~operand)
    if op == "!":
        return not is_truthy(operand)
    raise PanoRuntimeError("unknown unary operator '%s'" % op)


def power(left, right):
    """Raise `left` to the power of `right`, the way Python does.

    Two integers give an integer, and an integer that leaves the 64 bit
    range is an error.  A negative exponent gives a float, and a negative
    base with a fractional exponent is an error, because Pano has no
    complex numbers.
    """
    if not (is_number(left) and is_number(right)):
        raise PanoRuntimeError("unsupported operands for '**'")
    if isinstance(left, bool) or isinstance(right, bool):
        raise PanoRuntimeError("unsupported operands for '**'")
    if type(left) is int and type(right) is int:
        if right >= 0:
            return check_int(left ** right)
        return float(left) ** right
    base = float(left)
    exponent = float(right)
    if base < 0 and exponent != int(exponent):
        raise PanoRuntimeError(
            "cannot raise a negative number to a fractional power")
    return base ** exponent


def index_value(obj, index):
    if isinstance(obj, (list, str, PanoBytes)):
        if not isinstance(index, int) or isinstance(index, bool):
            raise PanoRuntimeError("index must be an integer")
        if index < 0 or index >= len(obj):
            raise PanoRuntimeError("index %d out of range" % index)
        return obj[index] if not isinstance(obj, PanoBytes) else obj.data[index]
    if isinstance(obj, PanoDict):
        # JavaScript object semantics: reading a missing key yields
        # undefined (represented as null here), it does not throw.
        return obj.get(index)
    raise PanoRuntimeError("value is not indexable")


def slice_indices(length, start, stop, step):
    """Resolve slice bounds the way Python's `slice.indices()` does.

    Missing bounds are reported as `None` by the caller and filled in
    here. Negative indices count from the end of the sequence and
    out-of-range values are clamped.
    """
    if step is None:
        step = 1
    if step > 0:
        lower, upper = 0, length
    else:
        lower, upper = -1, length - 1
    if start is None:
        start = upper if step < 0 else lower
    else:
        if start < 0:
            start += length
            if start < lower:
                start = lower
            if start > upper:
                start = upper
        elif start > upper:
            start = upper
    if stop is None:
        stop = lower if step < 0 else upper
    else:
        if stop < 0:
            stop += length
            if stop < lower:
                stop = lower
            if stop > upper:
                stop = upper
        elif stop > upper:
            stop = upper
    return start, stop, step


def slice_value(obj, start, stop, step):
    """Return `obj[start:stop:step]` with Python slicing semantics."""
    if not isinstance(obj, (list, str, PanoBytes)):
        raise PanoRuntimeError("value is not sliceable")
    for name, value in (("start", start), ("stop", stop), ("step", step)):
        if value is None:
            continue
        if not isinstance(value, int) or isinstance(value, bool):
            raise PanoRuntimeError("slice %s must be an integer" % name)
    if step is not None and step == 0:
        raise PanoRuntimeError("slice step cannot be zero")
    if isinstance(obj, PanoBytes):
        if step is None or step == 1:
            return PanoBytes(obj.data[start:stop:step])
        return PanoBytes(bytes(obj.data[start:stop:step]))
    first, last, stride = slice_indices(len(obj), start, stop, step)
    positions = list(range(first, last, stride))
    if isinstance(obj, str):
        return "".join(obj[position] for position in positions)
    return [obj[position] for position in positions]


def assign_slice(obj, start, stop, step, value):
    """Replace `obj[start:stop:step]` with `value`."""
    if not isinstance(obj, list):
        raise PanoRuntimeError("value is not sliceable")
    if not isinstance(value, list):
        raise PanoRuntimeError("can only assign a list to a slice")
    for name, bound in (("start", start), ("stop", stop), ("step", step)):
        if bound is None:
            continue
        if not isinstance(bound, int) or isinstance(bound, bool):
            raise PanoRuntimeError("slice %s must be an integer" % name)
    if step is not None and step == 0:
        raise PanoRuntimeError("slice step cannot be zero")
    first, last, stride = slice_indices(len(obj), start, stop, step)
    if stride == 1:
        obj[first:last] = value
        return
    positions = list(range(first, last, stride))
    if len(positions) != len(value):
        raise PanoRuntimeError(
            "attempt to assign sequence of size %d to extended slice of size %d"
            % (len(value), len(positions)))
    for position, item in zip(positions, value):
        obj[position] = item


def assign_index(obj, index, value):
    if isinstance(obj, PanoDict):
        obj.set(index, value)
        return
    if not isinstance(obj, list):
        raise PanoRuntimeError("can only assign into a list")
    if not isinstance(index, int) or isinstance(index, bool):
        raise PanoRuntimeError("list index must be an integer")
    if index < 0 or index >= len(obj):
        raise PanoRuntimeError("list index %d out of range" % index)
    obj[index] = value


def delete_index(obj, index):
    """Remove an item from a dict or a list, the way `del` does."""
    if isinstance(obj, PanoDict):
        obj.remove(index)
        return
    if not isinstance(obj, list):
        raise PanoRuntimeError("can only delete from a list or a dict")
    if not isinstance(index, int) or isinstance(index, bool):
        raise PanoRuntimeError("list index must be an integer")
    if index < 0 or index >= len(obj):
        raise PanoRuntimeError("list index %d out of range" % index)
    del obj[index]


def type_name(value):
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "string"
    if value is None:
        return "null"
    if isinstance(value, list):
        return "list"
    if isinstance(value, PanoDict):
        return "dict"
    if isinstance(value, PanoSet):
        return "set"
    if isinstance(value, PanoSecret):
        return "secret"
    if isinstance(value, PanoBytes):
        return "bytes"
    if isinstance(value, PanoErrorValue):
        return "error"
    if isinstance(value, PanoStruct):
        return value.type_name
    return type(value).__name__


_METHOD_DISPATCH = {}


def _resolve_method(method, receiver):
    """Find the implementation of `method` for `receiver`."""
    if isinstance(receiver, str):
        table = STRING_METHODS
        name = "string"
    elif isinstance(receiver, list):
        table = LIST_METHODS
        name = "list"
    elif isinstance(receiver, PanoDict):
        table = DICT_METHODS
        name = "dict"
    elif isinstance(receiver, PanoSet):
        table = SET_METHODS
        name = "set"
    elif isinstance(receiver, PanoSecret):
        table = SECRET_METHODS
        name = "secret"
    elif isinstance(receiver, PanoStruct):
        table = STRUCT_METHODS.get(receiver.type_name, {})
        name = receiver.type_name
    else:
        raise PanoRuntimeError(
            "'%s' is not a method on %s" % (method, type_name(receiver)))
    if method not in table:
        raise PanoRuntimeError(
            "unknown method '%s' on %s" % (method, name))
    return table[method]


def method_call(method, receiver, args, call=None):
    """Run a method of a container.

    The `call` callback runs a function value that was given to a
    method, the way `map` and `filter` need it.  It is given by the
    engine that walks the program, because only an engine may run a
    function of the program.

    A dictionary may carry its own methods: a key whose value is a
    function is called when `obj.key(...)` is written, before the
    dictionary's built-in method of that name.  A function marked with
    `__method` receives the dictionary as its first argument, which is
    how a JavaScript object method gets its `this`.
    """
    if isinstance(receiver, PanoDict) and ("s", method) in receiver.items:
        value = receiver.items[("s", method)]
        if call is not None and isinstance(value, (PanoFunction, Builtin)):
            if getattr(value, "is_method", False):
                return call(value, [receiver] + list(args))
            return call(value, list(args))
    # The method tables are static, so the lookup result only depends on the
    # concrete type of the receiver and the method name. Caching it removes
    # the isinstance chain and the table lookup from every method call.
    if isinstance(receiver, PanoStruct):
        key = (receiver.type_name, method)
    else:
        key = (type(receiver), method)
    handler = _METHOD_DISPATCH.get(key)
    if handler is None:
        handler = _resolve_method(method, receiver)
        _METHOD_DISPATCH[key] = handler
    if getattr(handler, "needs_call", False):
        return handler(receiver, args, call)
    return handler(receiver, args)


def param_spec(param):
    """Normalise a parameter description into a plain dictionary."""
    if isinstance(param, dict):
        return param
    return {
        "name": param.name,
        "param_kind": param.param_kind,
        "type_name": param.type_name,
        "default": param.default,
    }


def bind_arguments(name, specs, args, kwargs):
    """Map call arguments onto the parameters of a function.

    `specs` is a list of parameter descriptions with "name", "param_kind"
    and "default" keys. The result is an ordered list of
    `(spec, source, payload)` steps where `source` is one of "value",
    "default", "vararg" or "kwarg".
    """
    positional = []
    vararg = None
    kwarg = None
    kwonly = []
    for spec in specs:
        kind = spec["param_kind"]
        if kind == "positional":
            positional.append(spec)
        elif kind == "vararg":
            vararg = spec
        elif kind == "kwarg":
            kwarg = spec
        else:
            kwonly.append(spec)

    known = {}
    for spec in positional + kwonly:
        known[spec["name"]] = spec
    values = {}
    leftover = {}
    for key, value in kwargs.items():
        if key in known:
            values[key] = value
        else:
            leftover[key] = value

    if len(args) > len(positional) and vararg is None:
        raise PanoRuntimeError(
            "function '%s' expects %d argument(s), got %d"
            % (name, len(positional), len(args)))

    steps = []
    for index, spec in enumerate(positional):
        if index < len(args):
            if spec["name"] in values:
                raise PanoRuntimeError(
                    "function '%s' got multiple values for argument '%s'"
                    % (name, spec["name"]))
            steps.append((spec, "value", args[index]))
        elif spec["name"] in values:
            steps.append((spec, "value", values.pop(spec["name"])))
        elif spec["default"] is not None:
            steps.append((spec, "default", spec["default"]))
        else:
            raise PanoRuntimeError(
                "function '%s' missing required argument '%s'"
                % (name, spec["name"]))
    for spec in kwonly:
        if spec["name"] in values:
            steps.append((spec, "value", values.pop(spec["name"])))
        elif spec["default"] is not None:
            steps.append((spec, "default", spec["default"]))
        else:
            raise PanoRuntimeError(
                "function '%s' missing required argument '%s'"
                % (name, spec["name"]))
    if vararg is not None:
        steps.append((vararg, "vararg", list(args[len(positional):])))
    if kwarg is not None:
        steps.append((kwarg, "kwarg", leftover))
    elif leftover:
        key = sorted(leftover)[0]
        raise PanoRuntimeError(
            "function '%s' got an unexpected keyword argument '%s'"
            % (name, key))
    return steps


def unpack_items(value):
    """Return the individual items of a value that can be unpacked."""
    if isinstance(value, list):
        return list(value)
    if isinstance(value, str):
        return list(value)
    raise PanoRuntimeError("cannot unpack %s" % _type_label(value))


def _type_label(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "value"


def build_unpack_plan(targets):
    """Build an unpacking plan from a list of assignment targets.

    The plan is a plain nested list so that it can travel through the
    bytecode unchanged:

    - ``["leaf"]`` binds a single value
    - ``["star"]`` binds the remaining values as a list
    - ``["list", plan, ...]`` unpacks a nested sequence
    - ``["seq", plan, ...]`` is the root of the plan

    A single enclosing pattern at the root is transparent: its children
    are the ones that receive the values.
    """
    if len(targets) == 1:
        kind = getattr(targets[0], "target_kind", None)
        if kind in ("list", "tuple"):
            targets = targets[0].targets
    plan = ["seq"]
    for target in targets:
        plan.append(target_plan(target))
    return plan


def target_plan(target):
    kind = getattr(target, "target_kind", None)
    if kind == "star":
        return ["star"]
    if kind in ("list", "tuple"):
        plan = [kind]
        for item in target.targets:
            plan.append(target_plan(item))
        return plan
    return ["leaf"]


def plan_leaf_count(plan):
    kind = plan[0]
    if kind == "leaf":
        return 1
    if kind == "star":
        return 0
    total = 0
    for sub in plan[1:]:
        total += plan_leaf_count(sub)
    return total


def plan_value_count(plan):
    """The number of values an unpacking plan binds.

    A star binds the rest of the values as one list, so it counts as one
    value even though it has no name.
    """
    kind = plan[0]
    if kind in ("leaf", "star"):
        return 1
    total = 0
    for sub in plan[1:]:
        total += plan_value_count(sub)
    return total


def plan_leaves(targets):
    """Return the leaf targets of an unpacking pattern, in plan order."""
    leaves = []
    _collect_leaves(targets, leaves)
    return leaves


def _collect_leaves(targets, leaves):
    for target in targets:
        kind = getattr(target, "target_kind", None)
        if kind == "star":
            leaves.append(target)
        elif kind in ("list", "tuple"):
            _collect_leaves(target.targets, leaves)
        else:
            leaves.append(target)


def unpack_plan(plan, items):
    """Apply an unpacking plan to `items` and return the bound values."""
    values = []
    _unpack_seq(plan[1:], items, values)
    return values


def _unpack_seq(plans, items, values):
    """Unpack a sequence of plans against `items`."""
    required = 0
    for sub in plans:
        if sub[0] != "star":
            required += 1
    star_at = -1
    for position, sub in enumerate(plans):
        if sub[0] == "star":
            star_at = position
            break
    if star_at < 0:
        if len(items) < required:
            raise PanoRuntimeError(
                "not enough values to unpack (expected %d, got %d)"
                % (required, len(items)))
        if len(items) > required:
            raise PanoRuntimeError(
                "too many values to unpack (expected %d)" % required)
        trailing = 0
    else:
        trailing = 0
        for later in plans[star_at + 1:]:
            if later[0] != "star":
                trailing += 1
        if len(items) < required:
            raise PanoRuntimeError(
                "not enough values to unpack (expected %d, got %d)"
                % (required, len(items)))
    count = 0
    for sub in plans:
        kind = sub[0]
        if kind == "star":
            end = len(items) - trailing
            values.append(items[count:end])
            count = end
        elif kind in ("list", "tuple"):
            if count >= len(items):
                raise PanoRuntimeError(
                    "not enough values to unpack (expected %d, got %d)"
                    % (required, len(items)))
            sub_items = unpack_items(items[count])
            count += 1
            sub_values = []
            _unpack_seq(sub[1:], sub_items, sub_values)
            values.extend(sub_values)
        else:
            if count >= len(items):
                raise PanoRuntimeError(
                    "not enough values to unpack (expected %d, got %d)"
                    % (required, len(items)))
            values.append(items[count])
            count += 1
    return count


def unwrap_result(value):
    """Take the payload of a Result or of an option, or hand it back.

    A Result is a dict with an `ok` key or an `err` key, and an option
    is a dict with a `some` key or a `none` key. The payload key wins
    when the dict has one, so `Ok` wins over `Err` and `some` wins over
    `none`. A value that is neither is an error.

    The return is `(ok, payload)`: `ok` is true when the payload is the
    unwrapped value, and false when the payload is the value the
    enclosing function has to return, so a `?` on a value that carries
    nothing gives the value back to the caller.
    """
    if not isinstance(value, PanoDict):
        raise PanoRuntimeError(
            "'?' expects a Result or an option value, got %s"
            % type_name(value))
    if value.has("ok"):
        return True, value.get("ok")
    if value.has("some"):
        return True, value.get("some")
    if value.has("err"):
        return False, value
    if value.has("none"):
        return False, value
    raise PanoRuntimeError("'?' expects a Result or an option value")

