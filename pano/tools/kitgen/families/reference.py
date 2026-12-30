"""pano:kit reference data: countries and chemical elements.

Each entry is one module with the facts as constants and a few functions that
read them. The data is written here once; the modules are the same shape, so
a program can look a country up by code without a table of its own.
"""
from common import Module, case, eq, check

G = 'import "pano:kit/core/guard" as g\n\n'

COUNTRIES = [
    ("IN", "IND", "India", "New Delhi", "INR", "91", ".in"),
    ("US", "USA", "United States", "Washington, D.C.", "USD", "1", ".us"),
    ("GB", "GBR", "United Kingdom", "London", "GBP", "44", ".uk"),
    ("CN", "CHN", "China", "Beijing", "CNY", "86", ".cn"),
    ("JP", "JPN", "Japan", "Tokyo", "JPY", "81", ".jp"),
    ("DE", "DEU", "Germany", "Berlin", "EUR", "49", ".de"),
    ("FR", "FRA", "France", "Paris", "EUR", "33", ".fr"),
    ("IT", "ITA", "Italy", "Rome", "EUR", "39", ".it"),
    ("ES", "ESP", "Spain", "Madrid", "EUR", "34", ".es"),
    ("PT", "PRT", "Portugal", "Lisbon", "EUR", "351", ".pt"),
    ("NL", "NLD", "Netherlands", "Amsterdam", "EUR", "31", ".nl"),
    ("BE", "BEL", "Belgium", "Brussels", "EUR", "32", ".be"),
    ("CH", "CHE", "Switzerland", "Bern", "CHF", "41", ".ch"),
    ("AT", "AUT", "Austria", "Vienna", "EUR", "43", ".at"),
    ("SE", "SWE", "Sweden", "Stockholm", "SEK", "46", ".se"),
    ("NO", "NOR", "Norway", "Oslo", "NOK", "47", ".no"),
    ("DK", "DNK", "Denmark", "Copenhagen", "DKK", "45", ".dk"),
    ("FI", "FIN", "Finland", "Helsinki", "EUR", "358", ".fi"),
    ("IE", "IRL", "Ireland", "Dublin", "EUR", "353", ".ie"),
    ("PL", "POL", "Poland", "Warsaw", "PLN", "48", ".pl"),
    ("CZ", "CZE", "Czechia", "Prague", "CZK", "420", ".cz"),
    ("SK", "SVK", "Slovakia", "Bratislava", "EUR", "421", ".sk"),
    ("HU", "HUN", "Hungary", "Budapest", "HUF", "36", ".hu"),
    ("RO", "ROU", "Romania", "Bucharest", "RON", "40", ".ro"),
    ("BG", "BGR", "Bulgaria", "Sofia", "BGN", "359", ".bg"),
    ("GR", "GRC", "Greece", "Athens", "EUR", "30", ".gr"),
    ("TR", "TUR", "Turkey", "Ankara", "TRY", "90", ".tr"),
    ("RU", "RUS", "Russia", "Moscow", "RUB", "7", ".ru"),
    ("UA", "UKR", "Ukraine", "Kyiv", "UAH", "380", ".ua"),
    ("CA", "CAN", "Canada", "Ottawa", "CAD", "1", ".ca"),
    ("MX", "MEX", "Mexico", "Mexico City", "MXN", "52", ".mx"),
    ("BR", "BRA", "Brazil", "Brasilia", "BRL", "55", ".br"),
    ("AR", "ARG", "Argentina", "Buenos Aires", "ARS", "54", ".ar"),
    ("CL", "CHL", "Chile", "Santiago", "CLP", "56", ".cl"),
    ("CO", "COL", "Colombia", "Bogota", "COP", "57", ".co"),
    ("PE", "PER", "Peru", "Lima", "PEN", "51", ".pe"),
    ("ZA", "ZAF", "South Africa", "Pretoria", "ZAR", "27", ".za"),
    ("EG", "EGY", "Egypt", "Cairo", "EGP", "20", ".eg"),
    ("NG", "NGA", "Nigeria", "Abuja", "NGN", "234", ".ng"),
    ("KE", "KEN", "Kenya", "Nairobi", "KES", "254", ".ke"),
    ("ET", "ETH", "Ethiopia", "Addis Ababa", "ETB", "251", ".et"),
    ("MA", "MAR", "Morocco", "Rabat", "MAD", "212", ".ma"),
    ("SA", "SAU", "Saudi Arabia", "Riyadh", "SAR", "966", ".sa"),
    ("AE", "ARE", "United Arab Emirates", "Abu Dhabi", "AED", "971", ".ae"),
    ("IL", "ISR", "Israel", "Jerusalem", "ILS", "972", ".il"),
    ("IR", "IRN", "Iran", "Tehran", "IRR", "98", ".ir"),
    ("PK", "PAK", "Pakistan", "Islamabad", "PKR", "92", ".pk"),
    ("BD", "BGD", "Bangladesh", "Dhaka", "BDT", "880", ".bd"),
    ("LK", "LKA", "Sri Lanka", "Colombo", "LKR", "94", ".lk"),
    ("NP", "NPL", "Nepal", "Kathmandu", "NPR", "977", ".np"),
    ("TH", "THA", "Thailand", "Bangkok", "THB", "66", ".th"),
    ("VN", "VNM", "Vietnam", "Hanoi", "VND", "84", ".vn"),
    ("ID", "IDN", "Indonesia", "Jakarta", "IDR", "62", ".id"),
    ("MY", "MYS", "Malaysia", "Kuala Lumpur", "MYR", "60", ".my"),
    ("SG", "SGP", "Singapore", "Singapore", "SGD", "65", ".sg"),
    ("PH", "PHL", "Philippines", "Manila", "PHP", "63", ".ph"),
    ("KR", "KOR", "South Korea", "Seoul", "KRW", "82", ".kr"),
    ("AU", "AUS", "Australia", "Canberra", "AUD", "61", ".au"),
    ("NZ", "NZL", "New Zealand", "Wellington", "NZD", "64", ".nz"),
]

ELEMENTS = [
    ("H", "Hydrogen", 1, 1.008, "nonmetal"), ("He", "Helium", 2, 4.0026, "noble gas"),
    ("Li", "Lithium", 3, 6.94, "alkali metal"), ("Be", "Beryllium", 4, 9.0122, "alkaline earth metal"),
    ("B", "Boron", 5, 10.81, "metalloid"), ("C", "Carbon", 6, 12.011, "nonmetal"),
    ("N", "Nitrogen", 7, 14.007, "nonmetal"), ("O", "Oxygen", 8, 15.999, "nonmetal"),
    ("F", "Fluorine", 9, 18.998, "halogen"), ("Ne", "Neon", 10, 20.180, "noble gas"),
    ("Na", "Sodium", 11, 22.990, "alkali metal"), ("Mg", "Magnesium", 12, 24.305, "alkaline earth metal"),
    ("Al", "Aluminium", 13, 26.982, "post-transition metal"), ("Si", "Silicon", 14, 28.085, "metalloid"),
    ("P", "Phosphorus", 15, 30.974, "nonmetal"), ("S", "Sulfur", 16, 32.06, "nonmetal"),
    ("Cl", "Chlorine", 17, 35.45, "halogen"), ("Ar", "Argon", 18, 39.948, "noble gas"),
    ("K", "Potassium", 19, 39.098, "alkali metal"), ("Ca", "Calcium", 20, 40.078, "alkaline earth metal"),
    ("Sc", "Scandium", 21, 44.956, "transition metal"), ("Ti", "Titanium", 22, 47.867, "transition metal"),
    ("V", "Vanadium", 23, 50.942, "transition metal"), ("Cr", "Chromium", 24, 51.996, "transition metal"),
    ("Mn", "Manganese", 25, 54.938, "transition metal"), ("Fe", "Iron", 26, 55.845, "transition metal"),
    ("Co", "Cobalt", 27, 58.933, "transition metal"), ("Ni", "Nickel", 28, 58.693, "transition metal"),
    ("Cu", "Copper", 29, 63.546, "transition metal"), ("Zn", "Zinc", 30, 65.38, "transition metal"),
    ("Ga", "Gallium", 31, 69.723, "post-transition metal"), ("Ge", "Germanium", 32, 72.630, "metalloid"),
    ("As", "Arsenic", 33, 74.922, "metalloid"), ("Se", "Selenium", 34, 78.971, "nonmetal"),
    ("Br", "Bromine", 35, 79.904, "halogen"), ("Kr", "Krypton", 36, 83.798, "noble gas"),
    ("Rb", "Rubidium", 37, 85.468, "alkali metal"), ("Sr", "Strontium", 38, 87.62, "alkaline earth metal"),
    ("Y", "Yttrium", 39, 88.906, "transition metal"), ("Zr", "Zirconium", 40, 91.224, "transition metal"),
    ("Nb", "Niobium", 41, 92.906, "transition metal"), ("Mo", "Molybdenum", 42, 95.95, "transition metal"),
    ("Tc", "Technetium", 43, 98.0, "transition metal"), ("Ru", "Ruthenium", 44, 101.07, "transition metal"),
    ("Rh", "Rhodium", 45, 102.91, "transition metal"), ("Pd", "Palladium", 46, 106.42, "transition metal"),
    ("Ag", "Silver", 47, 107.87, "transition metal"), ("Cd", "Cadmium", 48, 112.41, "transition metal"),
    ("In", "Indium", 49, 114.82, "post-transition metal"), ("Sn", "Tin", 50, 118.71, "post-transition metal"),
    ("Sb", "Antimony", 51, 121.76, "metalloid"), ("Te", "Tellurium", 52, 127.60, "metalloid"),
    ("I", "Iodine", 53, 126.90, "halogen"), ("Xe", "Xenon", 54, 131.29, "noble gas"),
    ("Cs", "Caesium", 55, 132.91, "alkali metal"), ("Ba", "Barium", 56, 137.33, "alkaline earth metal"),
    ("La", "Lanthanum", 57, 138.91, "lanthanide"), ("Ce", "Cerium", 58, 140.12, "lanthanide"),
    ("Pr", "Praseodymium", 59, 140.91, "lanthanide"), ("Nd", "Neodymium", 60, 144.24, "lanthanide"),
]


def country_module(iso2, iso3, name, capital, currency, calling, tld):
    path = "countries/" + iso2.lower()
    body = '''export let code = "%s"
export let code3 = "%s"
export let name = "%s"
export let capital = "%s"
export let currency = "%s"
export let calling_code = "%s"
export let tld = "%s"

export fn matches(value) {
    let text = str(value).upper()
    return text == code or text == code3
}

export fn describe() {
    return name + " (" + code + "), capital " + capital + ", currency " + currency
}

export fn phone_prefix() {
    return "+" + calling_code
}
''' % (iso2, iso3, name, capital, currency, calling, tld)
    tests = [
        case("%s carries its ISO codes" % name, eq("m.code", '"%s"' % iso2), eq("m.code3", '"%s"' % iso3)),
        case("%s knows its capital" % name, eq("m.capital", '"%s"' % capital)),
        case("%s matches either code" % name, check('m.matches("%s")' % iso3)),
        case("%s builds a phone prefix" % name, eq("m.phone_prefix()", '"+%s"' % calling)),
        case("%s describes itself" % name, check('m.describe().contains("%s")' % name)),
    ]
    return Module(path=path, summary="%s (%s)" % (name, iso2),
                  doc="""The country as data: both ISO codes, the capital, the currency,
the calling code and the top-level domain. `matches` accepts either code
and is case-insensitive.""",
                  code=G + body, tests=tests)


def element_module(symbol, name, number, mass, category):
    path = "elements/" + symbol.lower()
    body = '''export let symbol = "%s"
export let name = "%s"
export let number = %d
export let mass = %r
export let category = "%s"

export fn is_metal() {
    return category.contains("metal") and category != "metalloid"
}

export fn moles(grams) {
    g.need_number("elements", "grams", grams)
    return grams / mass
}

export fn describe() {
    return str(number) + " " + name + " (" + symbol + "), " + str(mass) + " g/mol"
}
''' % (symbol, name, number, float(mass), category)
    tests = [
        case("%s has its atomic number" % name, eq("m.number", str(number))),
        case("%s has its symbol" % name, eq("m.symbol", '"%s"' % symbol)),
        case("%s has its atomic mass" % name, "t.near(m.mass, %r, 1e-6)" % float(mass)),
        case("%s counts moles" % name, "t.near(m.moles(%r), 1.0, 1e-9)" % float(mass)),
        case("%s knows its category" % name, eq("m.category", '"%s"' % category)),
    ]
    return Module(path=path, summary="%s (%s), element %d" % (name, symbol, number),
                  doc="""One chemical element: symbol, atomic number, standard atomic
weight and category. `moles` turns grams into moles, which is the one
calculation every chemistry exercise starts with.""",
                  code=G + body, tests=tests)


def modules():
    for entry in COUNTRIES:
        yield country_module(*entry)
    for entry in ELEMENTS:
        yield element_module(*entry)
