"""pano:kit/time — the civil calendar, counted in days."""
from common import Module, case, eq, check, raises

G = 'import "pano:kit/core/guard" as g\n\n'

EPOCH = '''fn days_from_civil(year, month, day) {
    var y = year
    if month <= 2 { y = y - 1 }
    let era = int(y / 400)
    let yoe = y - era * 400
    var mp = month - 3
    if month <= 2 { mp = month + 9 }
    let doy = int((153 * mp + 2) / 5) + day - 1
    let doe = yoe * 365 + int(yoe / 4) - int(yoe / 100) + doy
    return era * 146097 + doe - 719468
}

fn civil_from_days(days) {
    var z = days + 719468
    let era = int(z / 146097)
    let doe = z - era * 146097
    let yoe = int((doe - int(doe / 1460) + int(doe / 36524) - int(doe / 146096)) / 365)
    var y = yoe + era * 400
    let doy = doe - (365 * yoe + int(yoe / 4) - int(yoe / 100))
    let mp = int((5 * doy + 2) / 153)
    let d = doy - int((153 * mp + 2) / 5) + 1
    var m = mp + 3
    if mp >= 10 { m = mp - 9; y = y + 1 }
    return [y, m, d]
}
'''

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def mod(name, summary, doc, body, tests, imports=G):
    return Module(path="time/" + name, summary=summary, doc=doc, code=imports + body, tests=tests)


def modules():
    yield mod("leap_year", "whether February has twenty-nine days",
        "A year is a leap year when it is divisible by four, except centuries, except multiples of four hundred. The Gregorian rule, exactly.",
        '''export fn is_leap(year) {
    g.need_int("leap_year", "year", year)
    if year % 4 != 0 { return false }
    if year % 100 != 0 { return true }
    return year % 400 == 0
}

export fn days_in_year(year) {
    if is_leap(year) { return 366 }
    return 365
}
''', [case("leap_year accepts 2024", eq("m.is_leap(2024)", "true")),
      case("leap_year rejects 1900", eq("m.is_leap(1900)", "false")),
      case("leap_year accepts 2000", eq("m.is_leap(2000)", "true")),
      case("leap_year counts a year", eq("m.days_in_year(2023)", "365"))])

    yield mod("days_in_month", "the length of a month",
        "Thirty days has September, April, June and November; February is the one that depends on the year.",
        '''import "pano:kit/time/leap_year" as leap

export fn of(year, month) {
    if month < 1 or month > 12 { g.fail("days_in_month", "month must be 1..12") }
    if month == 2 {
        if leap.is_leap(year) { return 29 }
        return 28
    }
    if month == 4 or month == 6 or month == 9 or month == 11 { return 30 }
    return 31
}
''', [case("days_in_month knows February", eq("m.of(2024, 2)", "29")),
      case("days_in_month knows April", eq("m.of(2023, 4)", "30")),
      case("days_in_month knows January", eq("m.of(2023, 1)", "31")),
      case("days_in_month refuses month thirteen", raises("m.of(2023, 13)"))])

    yield mod("civil_days", "a date as a day number",
        "Days since 1970-01-01, so date arithmetic is integer arithmetic. The conversion is Howard Hinnant's civil-from-days, valid for the Gregorian calendar.",
        EPOCH + '''
export fn to_number(year, month, day) {
    return days_from_civil(year, month, day)
}

export fn from_number(days) {
    return civil_from_days(days)
}

export fn is_valid(year, month, day) {
    if month < 1 or month > 12 { return false }
    if day < 1 or day > 31 { return false }
    let round = civil_from_days(days_from_civil(year, month, day))
    return round[0] == year and round[1] == month and round[2] == day
}
''', [case("civil_days counts from the epoch", eq("m.to_number(1970, 1, 1)", "0")),
      case("civil_days reads a date back", eq("m.from_number(0)", "[1970, 1, 1]")),
      case("civil_days round-trips", eq("m.from_number(m.to_number(2024, 2, 29))", "[2024, 2, 29]")),
      case("civil_days rejects 31 April", eq("m.is_valid(2023, 4, 31)", "false"))])

    yield mod("weekday", "the day of the week",
        "ISO numbering: Monday is one and Sunday is seven. The epoch, 1970-01-01, was a Thursday.",
        EPOCH + '''
export fn iso(year, month, day) {
    let days = days_from_civil(year, month, day)
    return (days + 3) % 7 + 1
}

export fn name_of(year, month, day) {
    let names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return names[iso(year, month, day) - 1]
}

export fn is_weekend(year, month, day) {
    let at = iso(year, month, day)
    return at == 6 or at == 7
}
''', [case("weekday knows the epoch", eq("m.iso(1970, 1, 1)", "4")),
      case("weekday names a day", eq('m.name_of(2024, 1, 1)', '"Monday"')),
      case("weekday sees a weekend", eq("m.is_weekend(2024, 1, 6)", "true")),
      case("weekday sees a weekday", eq("m.is_weekend(2024, 1, 8)", "false"))])

    yield mod("day_of_year", "the position of a date in its year",
        "January the first is one; December the thirty-first is 365 or 366. `from` reads the date back from the number.",
        EPOCH + '''import "pano:kit/time/leap_year" as leap

export fn of(year, month, day) {
    return days_from_civil(year, month, day) - days_from_civil(year, 1, 1) + 1
}

export fn date_of(year, number) {
    let total = days_in_year(year)
    if number < 1 or number > total { g.fail("day_of_year", "the day is outside the year") }
    return civil_from_days(days_from_civil(year, 1, 1) + number - 1)
}

fn days_in_year(year) {
    if leap.is_leap(year) { return 366 }
    return 365
}
''', [case("day_of_year counts January", eq("m.of(2024, 1, 1)", "1")),
      case("day_of_year counts December", eq("m.of(2023, 12, 31)", "365")),
      case("day_of_year reads back", eq("m.date_of(2024, 60)", "[2024, 2, 29]")),
      case("day_of_year refuses 400", raises("m.date_of(2023, 400)"))])

    yield mod("iso_week", "the ISO week number",
        "Weeks start on Monday and belong to the year that holds their Thursday. A date in early January can be in week 52 of the year before.",
        EPOCH + '''
export fn of(year, month, day) {
    let days = days_from_civil(year, month, day)
    let weekday = (days + 3) % 7 + 1
    let thursday = days + (4 - weekday)
    let thursday_year = civil_from_days(thursday)[0]
    let jan1 = days_from_civil(thursday_year, 1, 1)
    return int((thursday - jan1) / 7) + 1
}

export fn year_of(year, month, day) {
    let days = days_from_civil(year, month, day)
    let weekday = (days + 3) % 7 + 1
    return civil_from_days(days + (4 - weekday))[0]
}
''', [case("iso_week counts a week", eq("m.of(2024, 1, 4)", "1")),
      case("iso_week ends a year", eq("m.of(2023, 12, 31)", "52")),
      case("iso_week crosses into the next year", eq("m.year_of(2023, 12, 31)", "2023")),
      case("iso_week of new year", eq("m.of(2022, 1, 1)", "52"))])

    yield mod("add_days", "move a date by whole days",
        "The day number is the arithmetic: add, then convert back. No month lengths and no leap years are involved in the middle.",
        EPOCH + '''
export fn to(year, month, day, amount) {
    return civil_from_days(days_from_civil(year, month, day) + amount)
}
''', [case("add_days crosses a month", eq("m.to(2024, 1, 31, 1)", "[2024, 2, 1]")),
      case("add_days crosses a leap day", eq("m.to(2024, 2, 28, 1)", "[2024, 2, 29]")),
      case("add_days goes backwards", eq("m.to(2024, 1, 1, -1)", "[2023, 12, 31]")),
      case("add_days adds a year", eq("m.to(2023, 1, 1, 365)", "[2024, 1, 1]"))])

    yield mod("add_months", "move a date by whole months",
        "The month is incremented, the year carries, and the day is clamped to the length of the month it lands in: January 31 plus one month is February 28 or 29.",
        '''import "pano:kit/time/days_in_month" as dim

export fn to(year, month, day, amount) {
    var index = year * 12 + (month - 1) + amount
    var y = int(index / 12)
    var m = index % 12 + 1
    if m < 1 { m = m + 12; y = y - 1 }
    var d = day
    let limit = dim.of(y, m)
    if d > limit { d = limit }
    return [y, m, d]
}
''', [case("add_months moves a month", eq("m.to(2024, 1, 15, 1)", "[2024, 2, 15]")),
      case("add_months carries a year", eq("m.to(2024, 12, 1, 1)", "[2025, 1, 1]")),
      case("add_months clamps the day", eq("m.to(2024, 1, 31, 1)", "[2024, 2, 29]")),
      case("add_months goes backwards", eq("m.to(2024, 1, 1, -1)", "[2023, 12, 1]"))])

    yield mod("diff_days", "the distance between two dates",
        "The signed number of days from the first date to the second: positive when the second is later.",
        EPOCH + '''
export fn between(y1, m1, d1, y2, m2, d2) {
    return days_from_civil(y2, m2, d2) - days_from_civil(y1, m1, d1)
}

export fn absolute(y1, m1, d1, y2, m2, d2) {
    let gap = between(y1, m1, d1, y2, m2, d2)
    if gap < 0 { return 0 - gap }
    return gap
}
''', [case("diff_days counts a year", eq("m.between(2023, 1, 1, 2024, 1, 1)", "365")),
      case("diff_days counts a leap year", eq("m.between(2024, 1, 1, 2025, 1, 1)", "366")),
      case("diff_days is signed", eq("m.between(2024, 1, 2, 2024, 1, 1)", "-1")),
      case("diff_days is absolute", eq("m.absolute(2024, 1, 2, 2024, 1, 1)", "1"))])

    yield mod("age", "full years between a birth date and a date",
        "A birthday that has not happened yet this year does not count; the month and the day decide, not the day number alone.",
        '''export fn on(birth_year, birth_month, birth_day, year, month, day) {
    var total = year - birth_year
    if month < birth_month { return total - 1 }
    if month == birth_month and day < birth_day { return total - 1 }
    return total
}
''', [case("age counts a birthday", eq("m.on(1990, 6, 15, 2024, 6, 15)", "34")),
      case("age before the birthday", eq("m.on(1990, 6, 15, 2024, 6, 14)", "33")),
      case("age after the birthday", eq("m.on(1990, 6, 15, 2024, 7, 1)", "34")),
      case("age on the day before", eq("m.on(2000, 1, 1, 2024, 12, 31)", "24"))])

    yield mod("quarter", "the quarter of a year",
        "January to March is the first quarter; `start` and `end` give the dates that bound it.",
        '''export fn of(month) {
    if month < 1 or month > 12 { g.fail("quarter", "month must be 1..12") }
    return int((month - 1) / 3) + 1
}

export fn start(quarter) {
    if quarter < 1 or quarter > 4 { g.fail("quarter", "quarter must be 1..4") }
    return (quarter - 1) * 3 + 1
}

export fn end(quarter) {
    return start(quarter) + 2
}
''', [case("quarter of February", eq("m.of(2)", "1")),
      case("quarter of December", eq("m.of(12)", "4")),
      case("quarter starts", eq("m.start(3)", "7")),
      case("quarter ends", eq("m.end(2)", "6"))])

    yield mod("easter", "the date of Easter",
        "The anonymous Gregorian algorithm: the epact and the golden number, then the Sunday after the first full moon after the equinox.",
        '''export fn gregorian(year) {
    let a = year % 19
    let b = int(year / 100)
    let c = year % 100
    let d = int(b / 4)
    let e = b % 4
    let f = int((b + 8) / 25)
    let g = int((b - f + 1) / 3)
    let h = (19 * a + b - d - g + 15) % 30
    let i = int(c / 4)
    let k = c % 4
    let l = (32 + 2 * e + 2 * i - h - k) % 7
    let m = int((a + 11 * h + 22 * l) / 451)
    let month = int((h + l - 7 * m + 114) / 31)
    let day = (h + l - 7 * m + 114) % 31 + 1
    return [year, month, day]
}
''', [case("easter 2024", eq("m.gregorian(2024)", "[2024, 3, 31]")),
      case("easter 2025", eq("m.gregorian(2025)", "[2025, 4, 20]")),
      case("easter 2023", eq("m.gregorian(2023)", "[2023, 4, 9]"))])

    yield mod("julian_day", "the astronomical day number",
        "Julian Day zero began at noon on 4713 BC; the integer part changes at noon, which is why the formula adds a half.",
        EPOCH + '''
export fn of(year, month, day) {
    return days_from_civil(year, month, day) + 2440588
}

export fn date_of(number) {
    return civil_from_days(number - 2440588)
}
''', [case("julian_day of the epoch", eq("m.of(1970, 1, 1)", "2440588")),
      case("julian_day of 2000", eq("m.of(2000, 1, 1)", "2451545")),
      case("julian_day reads back", eq("m.date_of(2451545)", "[2000, 1, 1]"))])

    yield mod("date_parse", "read and write YYYY-MM-DD",
        "The only format here is the one that sorts: four digits, two, two. `parse` refuses anything else instead of guessing.",
        '''export fn parse(text) {
    let src = str(text).trim()
    let parts = src.split("-")
    if len(parts) != 3 { g.fail("date_parse", "expected YYYY-MM-DD") }
    if len(parts[0]) != 4 or len(parts[1]) != 2 or len(parts[2]) != 2 { g.fail("date_parse", "expected YYYY-MM-DD") }
    let year = int(parts[0])
    let month = int(parts[1])
    let day = int(parts[2])
    if month < 1 or month > 12 or day < 1 or day > 31 { g.fail("date_parse", "not a date") }
    return [year, month, day]
}

export fn format(year, month, day) {
    return pad(year, 4) + "-" + pad(month, 2) + "-" + pad(day, 2)
}

fn pad(value, width) {
    var out = str(value)
    while len(out) < width { out = "0" + out }
    return out
}
''', [case("date_parse reads a date", eq('m.parse("2024-02-29")', "[2024, 2, 29]")),
      case("date_parse writes a date", eq("m.format(2024, 2, 29)", '"2024-02-29"')),
      case("date_parse refuses a short form", raises('m.parse("24-2-9")'))])

    yield mod("time_parse", "read and write HH:MM:SS",
        "Twenty-four hour time with optional seconds; `parse` returns hours, minutes and seconds and refuses a value out of range.",
        '''export fn parse(text) {
    let parts = str(text).trim().split(":")
    if len(parts) < 2 or len(parts) > 3 { g.fail("time_parse", "expected HH:MM or HH:MM:SS") }
    let hour = int(parts[0])
    let minute = int(parts[1])
    var second = 0
    if len(parts) == 3 { second = int(parts[2]) }
    if hour < 0 or hour > 23 or minute < 0 or minute > 59 or second < 0 or second > 59 {
        g.fail("time_parse", "not a time")
    }
    return [hour, minute, second]
}

export fn format(hour, minute, second) {
    return pad(hour) + ":" + pad(minute) + ":" + pad(second)
}

fn pad(value) {
    if value < 10 { return "0" + str(value) }
    return str(value)
}
''', [case("time_parse reads a time", eq('m.parse("13:45:07")', "[13, 45, 7]")),
      case("time_parse reads without seconds", eq('m.parse("09:05")', "[9, 5, 0]")),
      case("time_parse writes a time", eq("m.format(9, 5, 0)", '"09:05:00"')),
      case("time_parse refuses 24:00", raises('m.parse("24:00")'))])

    yield mod("timestamp", "Unix seconds and a civil date",
        "Midnight UTC on 1970-01-01 is zero. `of` multiplies the day number by 86400 and adds the time of day; `to_date` divides back.",
        EPOCH + '''
export fn of(year, month, day, hour = 0, minute = 0, second = 0) {
    return days_from_civil(year, month, day) * 86400 + hour * 3600 + minute * 60 + second
}

export fn to_date(seconds) {
    var rest = seconds
    var days = int(rest / 86400)
    if rest < 0 and rest % 86400 != 0 { days = days - 1 }
    rest = rest - days * 86400
    let date = civil_from_days(days)
    return [date[0], date[1], date[2], int(rest / 3600), int((rest % 3600) / 60), rest % 60]
}
''', [case("timestamp of the epoch", eq("m.of(1970, 1, 1)", "0")),
      case("timestamp of a known date", eq("m.of(2000, 1, 1)", "946684800")),
      case("timestamp reads a date", eq("m.to_date(0)", "[1970, 1, 1, 0, 0, 0]")),
      case("timestamp round-trips", eq("m.to_date(m.of(2024, 2, 29, 12, 30, 5))", "[2024, 2, 29, 12, 30, 5]"))])

    yield mod("month_names", "the names of the months",
        "English month names and their three-letter forms; `of` is one-based, because a month is not an index.",
        '''let NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

export fn of(month) {
    if month < 1 or month > 12 { g.fail("month_names", "month must be 1..12") }
    return NAMES[month - 1]
}

export fn short(month) {
    return of(month).slice(0, 3)
}

export fn from_name(text) {
    let src = str(text).lower()
    var i = 0
    while i < 12 {
        if NAMES[i].lower() == src or NAMES[i].slice(0, 3).lower() == src { return i + 1 }
        i = i + 1
    }
    return 0
}
''', [case("month_names names a month", eq("m.of(1)", '"January"')),
      case("month_names shortens it", eq("m.short(9)", '"Sep"')),
      case("month_names reads a name", eq('m.from_name("December")', "12")),
      case("month_names refuses thirteen", raises("m.of(13)"))])

    yield mod("weekday_names", "the names of the days",
        "ISO order, Monday first, with three-letter forms and a lookup that accepts either.",
        '''let NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

export fn of(index) {
    if index < 1 or index > 7 { g.fail("weekday_names", "index must be 1..7") }
    return NAMES[index - 1]
}

export fn short(index) {
    return of(index).slice(0, 3)
}

export fn from_name(text) {
    let src = str(text).lower()
    var i = 0
    while i < 7 {
        if NAMES[i].lower() == src or NAMES[i].slice(0, 3).lower() == src { return i + 1 }
        i = i + 1
    }
    return 0
}
''', [case("weekday_names names Monday", eq("m.of(1)", '"Monday"')),
      case("weekday_names shortens Sunday", eq("m.short(7)", '"Sun"')),
      case("weekday_names reads a name", eq('m.from_name("Wed")', "3")),
      case("weekday_names refuses eight", raises("m.of(8)"))])

    yield mod("relative_time", "a distance in words",
        "Seconds become a phrase: just now, five minutes ago, in two days. The sign decides whether the phrase points back or forward.",
        '''export fn of(seconds) {
    var gap = int(seconds)
    var past = true
    if gap < 0 { past = false; gap = 0 - gap }
    var amount = 0
    var unit = ""
    if gap < 45 { return "just now" }
    if gap < 90 { amount = 1; unit = "minute" }
    else if gap < 2700 { amount = int((gap + 30) / 60); unit = "minute" }
    else if gap < 5400 { amount = 1; unit = "hour" }
    else if gap < 79200 { amount = int((gap + 1800) / 3600); unit = "hour" }
    else if gap < 129600 { amount = 1; unit = "day" }
    else if gap < 2160000 { amount = int((gap + 43200) / 86400); unit = "day" }
    else if gap < 3888000 { amount = 1; unit = "month" }
    else if gap < 29808000 { amount = int((gap + 1296000) / 2592000); unit = "month" }
    else { amount = int((gap + 15552000) / 31104000); unit = "year" }
    var phrase = str(amount) + " " + unit
    if amount != 1 { phrase = phrase + "s" }
    if past { return phrase + " ago" }
    return "in " + phrase
}
''', [case("relative_time says just now", eq("m.of(10)", '"just now"')),
      case("relative_time counts minutes", eq("m.of(300)", '"5 minutes ago"')),
      case("relative_time points forward", eq("m.of(-7200)", '"in 2 hours"')),
      case("relative_time counts days", eq("m.of(172800)", '"2 days ago"'))])

    yield mod("business_days", "working days between two dates",
        "Saturday and Sunday are skipped. `add` moves forward by a number of working days, which is what a delivery estimate needs.",
        EPOCH + '''
export fn between(y1, m1, d1, y2, m2, d2) {
    let start = days_from_civil(y1, m1, d1)
    let end = days_from_civil(y2, m2, d2)
    if end < start { return 0 - between(y2, m2, d2, y1, m1, d1) }
    var total = 0
    var at = start
    while at < end {
        let weekday = (at + 3) % 7 + 1
        if weekday <= 5 { total = total + 1 }
        at = at + 1
    }
    return total
}

export fn add(year, month, day, amount) {
    var at = days_from_civil(year, month, day)
    var left = amount
    var step = 1
    if left < 0 { step = -1; left = 0 - left }
    while left > 0 {
        at = at + step
        let weekday = (at + 3) % 7 + 1
        if weekday <= 5 { left = left - 1 }
    }
    return civil_from_days(at)
}
''', [case("business_days counts a week", eq("m.between(2024, 1, 1, 2024, 1, 8)", "5")),
      case("business_days skips a weekend", eq("m.between(2024, 1, 5, 2024, 1, 8)", "1")),
      case("business_days adds a week", eq("m.add(2024, 1, 1, 5)", "[2024, 1, 8]")),
      case("business_days goes backwards", eq("m.add(2024, 1, 8, -5)", "[2024, 1, 1]"))])

    yield mod("start_of_week", "the Monday of a date's week",
        "Weeks start on Monday here, so the start is the date minus its ISO weekday minus one.",
        EPOCH + '''
export fn of(year, month, day) {
    let days = days_from_civil(year, month, day)
    let weekday = (days + 3) % 7 + 1
    return civil_from_days(days - (weekday - 1))
}
''', [case("start_of_week of a Monday", eq("m.of(2024, 1, 1)", "[2024, 1, 1]")),
      case("start_of_week of a Wednesday", eq("m.of(2024, 1, 3)", "[2024, 1, 1]")),
      case("start_of_week of a Sunday", eq("m.of(2024, 1, 7)", "[2024, 1, 1]")),
      case("start_of_week across a year", eq("m.of(2023, 1, 1)", "[2022, 12, 26]"))])

    yield mod("end_of_month", "the last day of a month",
        "The month length is the answer; `of` returns the whole date, which is what a report period wants.",
        '''import "pano:kit/time/days_in_month" as dim

export fn of(year, month) {
    return [year, month, dim.of(year, month)]
}
''', [case("end_of_month of February", eq("m.of(2024, 2)", "[2024, 2, 29]")),
      case("end_of_month of April", eq("m.of(2023, 4)", "[2023, 4, 30]")),
      case("end_of_month of December", eq("m.of(2023, 12)", "[2023, 12, 31]"))])

    yield mod("season", "the meteorological season",
        "December to February is winter in the northern hemisphere; `southern` shifts the names by half a year.",
        '''export fn of(month) {
    if month < 1 or month > 12 { g.fail("season", "month must be 1..12") }
    if month == 12 or month <= 2 { return "winter" }
    if month <= 5 { return "spring" }
    if month <= 8 { return "summer" }
    return "autumn"
}

export fn southern(month) {
    let north = of(month)
    if north == "winter" { return "summer" }
    if north == "summer" { return "winter" }
    if north == "spring" { return "autumn" }
    return "spring"
}
''', [case("season of January", eq("m.of(1)", '"winter"')),
      case("season of July", eq("m.of(7)", '"summer"')),
      case("season in the south", eq("m.southern(1)", '"summer"')),
      case("season of October", eq("m.of(10)", '"autumn"'))])

    yield mod("duration_between", "the gap between two clock times",
        "Two times on the same day, in seconds; `text` writes the gap with the largest units first.",
        '''export fn seconds(h1, m1, s1, h2, m2, s2) {
    let first = h1 * 3600 + m1 * 60 + s1
    let second = h2 * 3600 + m2 * 60 + s2
    return second - first
}

export fn text(seconds) {
    var total = seconds
    var sign = ""
    if total < 0 { sign = "-"; total = 0 - total }
    let hours = int(total / 3600)
    let minutes = int((total % 3600) / 60)
    let rest = total % 60
    var parts = []
    if hours > 0 { parts.push(str(hours) + "h") }
    if minutes > 0 { parts.push(str(minutes) + "m") }
    if rest > 0 or len(parts) == 0 { parts.push(str(rest) + "s") }
    return sign + join(parts, " ")
}
''', [case("duration_between counts seconds", eq("m.seconds(9, 0, 0, 10, 30, 0)", "5400")),
      case("duration_between writes hours", eq("m.text(5400)", '"1h 30m"')),
      case("duration_between writes a negative", eq("m.text(-65)", '"-1m 5s"')),
      case("duration_between writes zero", eq("m.text(0)", '"0s"'))])
