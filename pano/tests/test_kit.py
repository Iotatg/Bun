"""Tests of the toolkit wave: `pano:kit` and the command line that shows it.

The toolkit is a thousand modules and a suite that runs on the virtual
machine, so the cheap checks here are the ones that keep it honest between
releases: the index in `lib/pano/kit.pn` must still describe the files, the
suite must still pass, every module must open with the line that names it,
and `pano kit` must be able to say all of that without a module being
imported.

The suite itself is run once for this file; the rest of the tests are the
kind of thing a release script should never have to check by hand.
"""

import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(ROOT, "lib", "pano", "kit")
TESTS = os.path.join(ROOT, "tests", "kit")

sys.path.insert(0, ROOT)


def cli(*args, timeout=600):
    return subprocess.run(
        [sys.executable, "-m", "pano"] + list(args),
        cwd=ROOT, capture_output=True, text=True, timeout=timeout)


def index_text():
    with open(os.path.join(ROOT, "lib", "pano", "kit.pn"), encoding="utf-8") as handle:
        return handle.read()


def named_modules():
    return sorted(name[:-4] for name in os.listdir(KIT) if name.endswith(".pn"))


def families():
    return sorted(name for name in os.listdir(KIT)
                  if os.path.isdir(os.path.join(KIT, name)))


def modules_below(family):
    """Every `.pn` file below a family, relative to the toolkit root."""
    found = []
    for dirpath, _dirnames, filenames in os.walk(os.path.join(KIT, family)):
        for name in filenames:
            if name.endswith(".pn"):
                found.append(os.path.relpath(os.path.join(dirpath, name), KIT))
    return sorted(found)


@pytest.fixture(scope="module")
def suite():
    """The whole toolkit suite, run once on the virtual machine."""
    result = cli("tests/kit/run.pn", timeout=900)
    return result


def test_the_suite_passes(suite):
    assert suite.returncode == 0, suite.stdout[-3000:] + suite.stderr[-3000:]
    assert "# pass " in suite.stdout
    passed = int(re.search(r"# pass (\d+)", suite.stdout).group(1))
    failed = int(re.search(r"# pass \d+, fail (\d+)", suite.stdout).group(1))
    assert failed == 0
    assert passed > 4300


def test_the_suite_covers_every_module():
    """A module without a case directory is a module nobody ran.

    Two modules are tested by a hand-written file instead of a directory,
    because they are the ones the generated modules open with: `guard` and
    the word splitter the case converters share. They are named here so
    that the exception is written down rather than inferred.
    """
    covered_by_hand = {"core/guard": "guard_test.pn",
                       "text/words": "words_test.pn"}
    missing = []
    for family in families():
        for path in modules_below(family):
            module = path[:-4]
            directory = os.path.join(TESTS, module)
            if os.path.isdir(directory) and any(
                    name.endswith("_test.pn") for name in os.listdir(directory)):
                continue
            hand = covered_by_hand.get(module)
            if hand and os.path.exists(os.path.join(TESTS, hand)):
                continue
            missing.append(module)
    assert missing == []


def test_the_index_lists_the_named_modules():
    text = index_text()
    block = text.split("export let MODULES = [", 1)[1].split("]", 1)[0]
    listed = re.findall(r'"name": "([a-z_0-9]+)"', block)
    assert sorted(listed) == named_modules()


def test_the_index_counts_every_family():
    text = index_text()
    listed = dict(
        (name, int(count)) for name, count in
        re.findall(r'\{"name": "([a-z_0-9]+)", "summary": "[^"]*", "modules": (\d+)\}', text))
    assert sorted(listed) == families()
    for family, count in listed.items():
        assert count == len(modules_below(family)), family


def test_every_module_opens_with_its_name():
    """The first line is the contract: `// pano:kit/<path> — <one sentence>`."""
    bad = []
    for family in families():
        for path in modules_below(family):
            full = os.path.join(KIT, path)
            module = path[:-4]
            with open(full, encoding="utf-8") as handle:
                first = handle.readline().rstrip("\n")
            if not first.startswith("// pano:kit/" + module):
                bad.append(module)
            elif "\u2014" not in first:
                bad.append(module)
    for name in named_modules():
        with open(os.path.join(KIT, name + ".pn"), encoding="utf-8") as handle:
            first = handle.readline().rstrip("\n")
        if not first.startswith("// pano:kit/" + name) or "\u2014" not in first:
            bad.append(name)
    assert bad == []


def unit_modules():
    """Every unit module, with the shape it declares.

    Two shapes exist. A factor unit says how big it is in the category's
    base unit (`kilogram` is 1000 grams), and converts by one
    multiplication. An affine unit cannot: a temperature scale is a factor
    *and* an offset, so those modules expose `to_kelvin`/`from_kelvin`
    instead. The test insists the two are not mixed inside one category.
    """
    root = os.path.join(KIT, "units")
    found = []
    for category in sorted(os.listdir(root)):
        directory = os.path.join(root, category)
        if not os.path.isdir(directory):
            continue
        for name in sorted(os.listdir(directory)):
            if not name.endswith(".pn"):
                continue
            with open(os.path.join(directory, name), encoding="utf-8") as handle:
                text = handle.read()
            base = re.search(r'^export let base_unit = "([a-z_0-9]+)"$', text, re.M)
            factor = re.search(r'^export let factor = ([0-9.eE+-]+)$', text, re.M)
            shape = "factor" if factor else "affine"
            found.append((category, name[:-4], shape,
                          base.group(1) if base else None,
                          float(factor.group(1)) if factor else None,
                          text))
    return found


def test_the_units_agree_on_a_base_unit():
    """173 units, one base per category, and the base is the factor of one.

    A generated table drifts by copy and paste, not by design: this is the
    check that every unit names a base, that a category names exactly one,
    that the base unit itself is the unit whose factor is 1.0, and that no
    factor is zero or negative.
    """
    problems = []
    by_category = {}
    for category, unit, shape, base, factor, text in unit_modules():
        if base is None:
            problems.append("%s/%s names no base unit" % (category, unit))
            continue
        by_category.setdefault(category, {}).setdefault(shape, []).append(
            (unit, base, factor))
    for category, shapes in sorted(by_category.items()):
        if len(shapes) != 1:
            problems.append("%s mixes the shapes %s" % (category, sorted(shapes)))
            continue
        shape = list(shapes)[0]
        units = shapes[shape]
        bases = sorted({base for _unit, base, _factor in units})
        if len(bases) != 1:
            problems.append("%s names %d base units: %s" % (category, len(bases), bases))
            continue
        base = bases[0]
        if shape == "factor":
            factor_of = {unit: factor for unit, _base, factor in units}
            if base not in factor_of:
                problems.append("%s: base %s is not a unit of the category" % (category, base))
            elif factor_of[base] != 1.0:
                problems.append("%s: base %s has factor %s" % (category, base, factor_of[base]))
            for unit, factor in factor_of.items():
                if factor <= 0.0:
                    problems.append("%s/%s has factor %s" % (category, unit, factor))
    assert problems == []


def test_every_unit_converts_back_to_itself(tmp_path):
    """`from_base(to_base(x))` is `x` for all 173 units, in one program.

    The modules are generated one file at a time, so nothing else checks
    that a factor and its inverse agree across the whole table. The
    program is written to a temporary file and run once: 173 modules, one
    start of the machine.
    """
    units = unit_modules()
    lines = []
    for index, (category, unit, shape, _base, _factor, _text) in enumerate(units):
        lines.append('import "pano:kit/units/%s/%s" as u%d' % (category, unit, index))
    lines.append("")
    for index, (category, unit, shape, _base, _factor, _text) in enumerate(units):
        if shape == "factor":
            lines.append('print(u%d.from_base(u%d.to_base(7.5)))' % (index, index))
        else:
            lines.append('print(u%d.from_kelvin(u%d.to_kelvin(7.5)))' % (index, index))
    source = tmp_path / "roundtrip.pn"
    source.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pano", str(source)],
        cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stderr[-3000:]
    values = [float(line) for line in result.stdout.split()]
    assert len(values) == len(units)
    wrong = [(units[i][1], value) for i, value in enumerate(values)
             if abs(value - 7.5) > 1e-9]
    assert wrong == []


def _table(family, field):
    """`{file name: value}` for one scalar field of every module in a family."""
    root = os.path.join(KIT, family)
    found = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            if not name.endswith(".pn"):
                continue
            with open(os.path.join(dirpath, name), encoding="utf-8") as handle:
                text = handle.read()
            match = re.search(r'^export let %s = (.+)$' % field, text, re.M)
            if match:
                found[os.path.relpath(os.path.join(dirpath, name), root)[:-4]] = match.group(1)
    return found


def test_a_table_row_matches_its_file_name():
    """A row that disagrees with its own path is a copy-paste, not a datum.

    Four families are tables, and the file name is the key: `404.pn` is
    HTTP 404, `ae.pn` is AE, `fe.pn` is Fe, `aliceblue.pn` is
    aliceblue. Checking the key against the path catches the one mistake a
    generator makes at scale.
    """
    status = _table("http/status", "code")
    assert len(status) == 61
    assert [name for name, code in status.items() if name != str(code)] == []

    countries = _table("countries", "code")
    assert len(countries) == 59
    assert [name for name, code in countries.items()
            if name.upper() != code.strip('"')] == []

    elements = _table("elements", "symbol")
    assert len(elements) == 60
    assert [name for name, symbol in elements.items()
            if name != symbol.strip('"').lower()] == []

    colors = _table("colors", "name")
    assert len(colors) == 59
    assert [name for name, colour in colors.items()
            if name != colour.strip('"')] == []


def test_a_table_has_no_duplicate_keys():
    """Two files with the same code would shadow each other silently."""
    numbers = _table("elements", "number")
    assert len(set(numbers.values())) == len(numbers)
    codes = _table("http/status", "code")
    assert len(set(codes.values())) == len(codes)
    zones = _table("timezones", "offset_minutes")
    assert len(set(zones.values())) == len(zones)


def test_pano_kit_lists_the_toolkit():
    result = cli("kit")
    assert result.returncode == 0
    out = result.stdout
    assert "18 modules," in out
    assert "24 families," in out
    assert "the toolkit: 1016 modules" in out
    for family in families():
        assert family in out


def test_pano_kit_shows_one_family():
    result = cli("kit", "geom")
    assert result.returncode == 0
    assert "geom/point" in result.stdout
    assert "15 modules in geom" in result.stdout


def test_pano_kit_shows_one_module():
    result = cli("kit", "geom/point")
    assert result.returncode == 0
    assert "pano:kit/geom/point" in result.stdout
    assert "distance, manhattan, chebyshev" in result.stdout


def test_pano_kit_refuses_an_unknown_name():
    result = cli("kit", "no_such_module")
    assert result.returncode == 2
    assert "no toolkit module" in result.stderr
    assert "families:" in result.stderr


def test_pano_kit_demo_runs():
    result = cli("kit", "demo")
    assert result.returncode == 0, result.stderr
    assert "pano:kit \u2014 1016 modules" in result.stdout


def test_the_index_is_data_not_imports():
    """The index describes the toolkit without loading any of it."""
    text = index_text()
    assert "import " not in text


def test_the_example_imports_the_toolkit():
    with open(os.path.join(ROOT, "examples", "kit.pn"), encoding="utf-8") as handle:
        text = handle.read()
    assert 'import "pano:kit' in text
