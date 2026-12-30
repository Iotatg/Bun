"""pano:kit/units — one module per unit, each with the same three verbs.

Every module answers the same question in the same shape: `to_base(value)`
turns this unit into the category's base unit, `from_base(value)` turns the
base unit back, and `convert(value, target_factor)` goes from here to a unit
whose `factor` you pass. A factor is a number, not a module, so a converter
stays a pure function and a table of units stays a table.
"""
from common import Module, case, eq

G = 'import "pano:kit/core/guard" as g\n\n'

LENGTH = [
    ("millimetre", "mm", 0.001), ("centimetre", "cm", 0.01), ("decimetre", "dm", 0.1),
    ("metre", "m", 1.0), ("kilometre", "km", 1000.0), ("inch", "in", 0.0254),
    ("foot", "ft", 0.3048), ("yard", "yd", 0.9144), ("mile", "mi", 1609.344),
    ("nautical_mile", "nmi", 1852.0), ("thou", "th", 0.0000254), ("furlong", "fur", 201.168),
    ("chain", "ch", 20.1168), ("rod", "rd", 5.0292), ("angstrom", "A", 1e-10),
]
MASS = [
    ("milligram", "mg", 0.001), ("gram", "g", 1.0), ("kilogram", "kg", 1000.0),
    ("tonne", "t", 1000000.0), ("ounce", "oz", 28.349523125), ("pound", "lb", 453.59237),
    ("stone", "st", 6350.29318), ("short_ton", "ton_us", 907184.74),
    ("long_ton", "ton_uk", 1016046.9088), ("carat", "ct", 0.2), ("grain", "gr", 0.06479891),
    ("dram", "dr", 1.7718451953125), ("slug", "slug", 14593.90294),
    ("quintal", "q", 100000.0), ("atomic_mass_unit", "u", 1.66053906660e-24),
]
VOLUME = [
    ("millilitre", "ml", 0.001), ("litre", "l", 1.0), ("cubic_metre", "m3", 1000.0),
    ("cubic_centimetre", "cm3", 0.001), ("gallon_us", "gal_us", 3.785411784),
    ("quart_us", "qt_us", 0.946352946), ("pint_us", "pt_us", 0.473176473),
    ("cup_us", "cup", 0.2365882365), ("fluid_ounce_us", "floz_us", 0.0295735295625),
    ("tablespoon", "tbsp", 0.01478676478125), ("teaspoon", "tsp", 0.00492892159375),
    ("gallon_uk", "gal_uk", 4.54609), ("quart_uk", "qt_uk", 1.1365225),
    ("pint_uk", "pt_uk", 0.56826125), ("barrel_oil", "bbl", 158.987294928),
]
AREA = [
    ("square_millimetre", "mm2", 1e-6), ("square_centimetre", "cm2", 1e-4),
    ("square_metre", "m2", 1.0), ("square_kilometre", "km2", 1000000.0),
    ("hectare", "ha", 10000.0), ("acre", "ac", 4046.8564224),
    ("square_foot", "ft2", 0.09290304), ("square_inch", "in2", 0.00064516),
    ("square_yard", "yd2", 0.83612736), ("square_mile", "mi2", 2589988.110336),
    ("are", "a", 100.0), ("barn", "b", 1e-28), ("rood", "ro", 1011.7141056),
    ("township", "twp", 93239571.9721), ("square_rod", "rd2", 25.29285264),
]
TIME = [
    ("nanosecond", "ns", 1e-9), ("microsecond", "us", 1e-6), ("millisecond", "ms", 0.001),
    ("second", "s", 1.0), ("minute", "min", 60.0), ("hour", "h", 3600.0),
    ("day", "d", 86400.0), ("week", "wk", 604800.0), ("fortnight", "fn", 1209600.0),
    ("month", "mo", 2629746.0), ("year", "yr", 31556952.0), ("decade", "dec", 315569520.0),
    ("century", "c", 3155695200.0), ("shake", "sh", 1e-8), ("jiffy", "jf", 0.01),
]
SPEED = [
    ("metre_per_second", "m/s", 1.0), ("kilometre_per_hour", "km/h", 0.2777777777777778),
    ("mile_per_hour", "mph", 0.44704), ("knot", "kn", 0.5144444444444445),
    ("foot_per_second", "ft/s", 0.3048), ("foot_per_minute", "ft/min", 0.00508),
    ("inch_per_second", "in/s", 0.0254), ("speed_of_light", "c", 299792458.0),
    ("mach", "Ma", 340.29), ("revolution_per_minute", "rpm", 0.10471975511965977),
    ("knot_uk", "kn_uk", 0.5147733333333333), ("mile_per_minute", "mi/min", 26.8224),
    ("furlong_per_fortnight", "fur/fn", 0.0001663095238095238),
    ("metre_per_hour", "m/h", 0.0002777777777777778),
    ("centimetre_per_second", "cm/s", 0.01),
]
PRESSURE = [
    ("pascal", "Pa", 1.0), ("kilopascal", "kPa", 1000.0), ("megapascal", "MPa", 1000000.0),
    ("gigapascal", "GPa", 1e9), ("bar", "bar", 100000.0), ("millibar", "mbar", 100.0),
    ("atmosphere", "atm", 101325.0), ("pound_per_square_inch", "psi", 6894.757293168),
    ("torr", "Torr", 133.32236842105263), ("millimetre_of_mercury", "mmHg", 133.322387415),
    ("inch_of_mercury", "inHg", 3386.389), ("kilogram_per_square_centimetre", "kgf/cm2", 98066.5),
    ("dyne_per_square_centimetre", "dyn/cm2", 0.1), ("hectopascal", "hPa", 100.0),
    ("kip_per_square_inch", "ksi", 6894757.293168),
]
ENERGY = [
    ("joule", "J", 1.0), ("kilojoule", "kJ", 1000.0), ("calorie", "cal", 4.184),
    ("kilocalorie", "kcal", 4184.0), ("watt_hour", "Wh", 3600.0),
    ("kilowatt_hour", "kWh", 3600000.0), ("electronvolt", "eV", 1.602176634e-19),
    ("british_thermal_unit", "BTU", 1055.05585262), ("erg", "erg", 1e-7),
    ("foot_pound", "ft·lb", 1.3558179483314004), ("therm", "thm", 105505585.262),
    ("ton_of_tnt", "tTNT", 4.184e9), ("quad", "quad", 1.05505585262e18),
    ("rydberg", "Ry", 2.1798723611035e-18), ("hartree", "Eh", 4.3597447222071e-18),
]
POWER = [
    ("watt", "W", 1.0), ("kilowatt", "kW", 1000.0), ("megawatt", "MW", 1000000.0),
    ("gigawatt", "GW", 1e9), ("horsepower", "hp", 745.6998715822702),
    ("metric_horsepower", "PS", 735.49875), ("btu_per_hour", "BTU/h", 0.2930710701722222),
    ("calorie_per_second", "cal/s", 4.184), ("foot_pound_per_second", "ft·lb/s", 1.3558179483314004),
    ("erg_per_second", "erg/s", 1e-7), ("ton_of_refrigeration", "TR", 3516.8528420667),
    ("volt_ampere", "VA", 1.0), ("volt_ampere_reactive", "var", 1.0),
    ("kilocalorie_per_hour", "kcal/h", 1.163),
    ("horsepower_electric", "hp(E)", 746.0),
]
DATA = [
    ("bit", "b", 0.125), ("byte", "B", 1.0), ("kilobyte", "kB", 1000.0),
    ("kibibyte", "KiB", 1024.0), ("megabyte", "MB", 1000000.0),
    ("mebibyte", "MiB", 1048576.0), ("gigabyte", "GB", 1e9),
    ("gibibyte", "GiB", 1073741824.0), ("terabyte", "TB", 1e12),
    ("tebibyte", "TiB", 1099511627776.0), ("petabyte", "PB", 1e15),
    ("pebibyte", "PiB", 1125899906842624.0), ("word", "word", 2.0),
    ("block", "block", 512.0), ("sector", "sector", 512.0),
]
ANGLE = [
    ("radian", "rad", 1.0), ("degree", "deg", 0.017453292519943295),
    ("gradian", "grad", 0.015707963267948967), ("turn", "turn", 6.283185307179586),
    ("arcminute", "arcmin", 0.0002908882086657216),
    ("arcsecond", "arcsec", 4.84813681109536e-06), ("milliradian", "mrad", 0.001),
    ("microradian", "urad", 1e-6), ("mil", "mil", 0.0009817477042468103),
    ("quadrant", "quad", 1.5707963267948966), ("sextant", "sextant", 1.0471975511965976),
    ("octant", "octant", 0.7853981633974483), ("gon", "gon", 0.015707963267948967),
    ("revolution", "rev", 6.283185307179586), ("circle", "circle", 6.283185307179586),
]

CATEGORIES = [
    ("length", "metre", LENGTH), ("mass", "gram", MASS), ("volume", "litre", VOLUME),
    ("area", "square_metre", AREA), ("time", "second", TIME), ("speed", "metre_per_second", SPEED),
    ("pressure", "pascal", PRESSURE), ("energy", "joule", ENERGY), ("power", "watt", POWER),
    ("data", "byte", DATA), ("angle", "radian", ANGLE),
]

TEMP = [
    ("celsius", "°C", "value + 273.15", "value - 273.15", "0", "273.15", "100", "373.15"),
    ("fahrenheit", "°F", "(value - 32.0) * 5.0 / 9.0 + 273.15", "(value - 273.15) * 9.0 / 5.0 + 32.0", "32", "273.15", "212", "373.15"),
    ("kelvin", "K", "value", "value", "0", "0", "273.15", "273.15"),
    ("rankine", "°R", "value * 5.0 / 9.0", "value * 9.0 / 5.0", "0", "0", "491.67", "273.15"),
    ("reaumur", "°Ré", "value * 1.25 + 273.15", "(value - 273.15) * 0.8", "0", "273.15", "80", "373.15"),
    ("newton", "°N", "value * 100.0 / 33.0 + 273.15", "(value - 273.15) * 33.0 / 100.0", "0", "273.15", "33", "373.15"),
    ("romer", "°Rø", "(value - 7.5) * 40.0 / 21.0 + 273.15", "(value - 273.15) * 21.0 / 40.0 + 7.5", "7.5", "273.15", "60", "373.15"),
    ("delisle", "°De", "373.15 - value * 2.0 / 3.0", "(373.15 - value) * 1.5", "150", "273.15", "0", "373.15"),
]


def unit_module(category, base, name, symbol, factor):
    path = "units/%s/%s" % (category, name)
    doc = """One %s, counted in %ss. The factor is the size of this unit in the
category's base unit (%s), so a conversion is one multiplication and the
module holds no table of its own.""" % (name.replace("_", " "), base, base)
    body = '''export let symbol = "%s"
export let factor = %r
export let base_unit = "%s"

export fn to_base(value) {
    g.need_number("units", "value", value)
    return value * factor
}

export fn from_base(value) {
    g.need_number("units", "value", value)
    return value / factor
}

export fn convert(value, target_factor) {
    g.need_number("units", "target_factor", target_factor)
    return to_base(value) / target_factor
}

export fn describe(value) {
    return str(value) + " " + symbol
}
''' % (symbol, float(factor), base)
    tests = [
        case("%s is %s in the base unit" % (name, factor), "t.near(m.to_base(1), %r, 1e-9)" % float(factor)),
        case("%s comes back from the base unit" % name, "t.near(m.from_base(%r), 1.0, 1e-9)" % float(factor)),
        case("%s converts to twice its own size" % name, "t.near(m.convert(1, m.factor * 2.0), 0.5, 1e-9)"),
        case("%s describes a value" % name, eq('m.describe(3)', '"3 %s"' % symbol)),
    ]
    return Module(path=path, summary="the %s (%s)" % (name.replace("_", " "), symbol), doc=doc, code=G + body, tests=tests)


def modules():
    for category, base, units in CATEGORIES:
        for name, symbol, factor in units:
            yield unit_module(category, base, name, symbol, factor)
    for name, symbol, to_body, from_body, a, b, c, d in TEMP:
        path = "units/temperature/" + name
        body = '''export let symbol = "%s"
export let base_unit = "kelvin"

export fn to_kelvin(value) {
    g.need_number("units", "value", value)
    return %s
}

export fn from_kelvin(value) {
    g.need_number("units", "value", value)
    return %s
}
''' % (symbol, to_body, from_body)
        tests = [
            case("%s converts its lower fixed point" % name, "t.near(m.to_kelvin(%s), %s, 1e-9)" % (a, b)),
            case("%s converts its upper fixed point" % name, "t.near(m.to_kelvin(%s), %s, 1e-9)" % (c, d)),
            case("%s returns from kelvin" % name, "t.near(m.from_kelvin(%s), %s, 1e-9)" % (b, a)),
        ]
        yield Module(path=path, summary="temperature in %s (%s)" % (name, symbol),
                     doc="""A temperature scale is an affine map, not a factor: the module
therefore exposes `to_kelvin` and `from_kelvin` instead of the factor pair
the other unit modules share.""",
                     code=G + body, tests=tests)
