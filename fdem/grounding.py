"""Source check: can the value the model answered be found in the original text? Standard library only.

Rules:
- Dates count when year, month and day are all written. Western years must have 4 digits; ROC (Republic of China) years and Japanese era years
  (Reiwa/Heisei/Showa) count as their converted Western year (the conversion is deterministic, and Taiwanese and Japanese documents use
  them constantly). An all-numeric English date whose month/day order is unclear (05/03/2026) does not count.
  A YYYY-MM-DD answer also counts when its month and day are written and its year is written elsewhere in the text (a heading,
  the start of a range). Which year applies is the model's job; this check only rules out an invented one.
- A number may carry a multiplier unit (Chinese/Japanese thousand, ten-thousand, and hundred-million units, or thousand/million/billion/k); the converted value also counts as sourced (monthly salary of 4.5 ten-thousands → 45000).
- 0 counts when the text says there is none or it is free/waived (same rule as list → []).
- A date answer that is not YYYY-MM-DD is the text's own incomplete date expression ("August 5", "next Friday"); it must appear verbatim.
  resolve_date() turns such an expression into a date when the caller gives a reference date.
Only checks for "values that came from nowhere"; it cannot catch a value copied from the wrong place.
"""

import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal, DecimalException, InvalidOperation
from functools import lru_cache
from itertools import chain

YMD = re.compile(r"(\d{4})\s*[/\-.年]\s*(\d{1,2})\s*[/\-.月]\s*(\d{1,2})")
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
MDY_WORDS = re.compile(_MONTH + r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", re.I)
DMY_WORDS = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH + r",?\s+(\d{4})", re.I)
NUMERIC_DATE = re.compile(r"(?<!\d)(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})(?!\d)")
# ROC year 114, May 3, or simplified-Chinese ROC year 99, etc.; without an explicit ROC marker, accept only 3-digit years (114/5/3, 114.5.3, ROC year 114 with month/day suffixes); 2 digits are too ambiguous
ROC = re.compile(r"(?:民國|民国)\s*(\d{1,3})\s*[年/.\-]\s*(\d{1,2})\s*[月/.\-]\s*(\d{1,2})|(?<!\d)(1\d{2})\s*[年/.\-]\s*(\d{1,2})\s*[月/.\-]\s*(\d{1,2})")
ERAS = {"令和": 2018, "平成": 1988, "昭和": 1925, "R": 2018, "H": 1988, "S": 1925}
ERA = re.compile(r"(令和|平成|昭和)\s*(元|\d{1,2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})|(?<![A-Za-z])([RHS])\s?(\d{1,2})[./](\d{1,2})[./](\d{1,2})")
MULTIPLIERS = {"千": 10**3, "萬": 10**4, "万": 10**4, "億": 10**8, "亿": 10**8,
               "thousand": 10**3, "million": 10**6, "billion": 10**9, "k": 10**3}
# Absent/waived wording provides evidence for 0. Limitation: the Chinese absence character also matches words such as "accessible"; coarse check, so the model must avoid false zeros
ZERO_WORDS = re.compile(r"免|無|沒有|没有|不收|不用|零|なし|無料|\b(?:free|waived|no|none|nil|n/a)\b", re.I)
ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
YEARLESS = re.compile(r"--(\d{2})-(\d{2})")  # general-v8-en: a date whose year the material does not state
YEAR_MONTH = re.compile(r"(\d{4})-(\d{2})")  # general-v8-en: a date whose day the material does not state
DOT_THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+")
NUMBER = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(千|萬|万|億|亿|thousand|million|billion|k(?![a-z]))?", re.I)
# Keep NUMBER unchanged: duration checks and legacy component readings use it too.
NUMBER_SOURCE = re.compile(
    r"(?P<number>(?P<digits>\d[\d,]*(?:\.\d+)?)"
    r"(?:e(?P<exponent>[+−－-]?\d+)|\s*[×x]\s*10(?:\^(?P<power>[+−－-]?\d+)|(?P<superscript>[⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)))?)"
    r"\s*(?P<unit>千|萬|万|億|亿|thousand|million|billion|k(?![a-z]))?", re.I)
# At most 6 groups after the first (21 digits), and none may follow: a longer run of 3-digit groups (a number grid,
# an OCR dump) gives no reading, so each start position does bounded work instead of scanning to the end of the run.
_SPACE_THOUSANDS = r"\d{1,3}(?:[ \u00a0\u202f\u2009]\d{3}){1,6}(?![ \u00a0\u202f\u2009]\d{3}(?!\d))"
# Look ahead so a separate numeric suffix can also be read ("Lot 2 500 000").
# Greedy groups and the final digit boundary keep each reading's groups complete. A decimal after the run is not cut
# off: "12 500,50" reads 12500.50 (below), never 12500.
SPACE_NUMBER_SOURCE = re.compile(
    rf"(?<!(?-i:[A-Za-z0-9.,]))(?=(?P<number>(?P<digits>{_SPACE_THOUSANDS}))(?!\d)(?![.,]\d)"
    r"\s*(?P<unit>千|萬|万|億|亿|thousand|million|billion|k(?![a-z]))?)", re.I)
COMMA_NUMBER_SOURCE = re.compile(
    rf"(?<!(?-i:[A-Za-z0-9.,]))(?=(?P<number>(?P<digits>(?:{_SPACE_THOUSANDS}"
    r"|\d{1,3}(?:\.\d{3})+|\d+),\d{1,2}))(?!\d)"
    r"\s*(?P<unit>千|萬|万|億|亿|thousand|million|billion|k(?![a-z]))?)", re.I)
_EUROPEAN_DIGITS = str.maketrans({" ": None, "\u00a0": None, "\u202f": None, "\u2009": None,
                               ".": None, ",": "."})
# Accounting negatives as rendered from tables: "( 47,852)", "(29,863 )", "(6  )", and a closing parenthesis pushed into
# the next cell, "(50,274 | )".
OPEN_PAREN = re.compile(r"\( {0,2}\Z")
CLOSE_PAREN = re.compile(r"[ \t]{0,12}(?:\|[ \t]{0,3})?\)")  # cells are padded: "(374   | )"
_EXPONENT_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺−－", "0123456789-+--")
TIME_ISO = re.compile(r"[0-9]{2}:[0-9]{2}(?::[0-9]{2})?")
DATETIME_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}")
_DECIMAL = r"[0-9]+(?:\.[0-9]+)?"
DURATION = re.compile(
    rf"P(?=\d|T\d)(?:(?P<years>{_DECIMAL})Y)?(?:(?P<months>{_DECIMAL})M)?"
    rf"(?:(?P<weeks>{_DECIMAL})W)?(?:(?P<days>{_DECIMAL})D)?"
    rf"(?:T(?=\d)(?:(?P<hours>{_DECIMAL})H)?(?:(?P<minutes>{_DECIMAL})M)?(?:(?P<seconds>{_DECIMAL})S)?)?")
DURATION_UNITS = ("seconds", "minutes", "hours", "days", "weeks", "months", "years")
_CJK_DIGITS = {c: i for i, chars in enumerate(("零〇", "一", "二兩两", "三", "四", "五", "六", "七", "八", "九")) for c in chars}
_CJK_NUMBER = r"[零〇一二兩两三四五六七八九十百]+"
_CLOCK_NUMBER = rf"(?:\d{{1,2}}|{_CJK_NUMBER})"
_PERIOD = r"上午|下午|中午|晚上|凌晨|早上|傍晚|午前|午後|夜"
CLOCK = re.compile(
    rf"(?P<period>{_PERIOD})?\s*(?<![\d:])(?P<hour>{_CLOCK_NUMBER})\s*"
    rf"(?:[:：](?P<minute>\d{{2}})(?:[:：](?P<second>\d{{2}}))?"
    rf"|[點点時时](?:\s*(?:(?P<quarter>[一三]刻)|(?P<cjk_minute>{_CLOCK_NUMBER})\s*分?|(?P<half>半)))?"
    rf"|(?=\s*(?:[ap]\.?m\.?\b|o['’]clock\b)))"
    rf"(?![\d:：])\s*(?P<ampm>[ap]\.?m\.?)?", re.I)
COMPACT_CLOCK = re.compile(r"(?<!\d)(\d{2})(\d{2})\s*(?:hrs?|hours?)\b", re.I)
HOUR_RANGE = re.compile(r"(?<![\d/.-])(\d{1,2})\s*[–—-]\s*(\d{1,2})\s*([ap]\.?m\.?)\b", re.I)
NOON = re.compile(r"\bnoon\b|正午|中午(?!\s*(?:\d|[一二兩三四五六七八九十]))", re.I)
# English writes a bare hour after a preposition ("the meeting is at 3", "open until 9"); both readings stay possible.
EN_BARE_HOUR = re.compile(r"\b(?:at|from|until|till|by|before|after|around|about|to|between|and|for)\s+(\d{1,2})\b"
                          r"(?![:.,]?\d|\s*(?:[ap]\.?m\.?\b|o['’]clock|hours?\b|hrs?\b|min|days?\b|weeks?\b|nights?\b))", re.I)
# A table cell holding only an hour ("| 8 |"), or an hour listed before a marked one ("2 and 4 pm"); both readings stay possible.
TABLE_HOUR = re.compile(r"(?:^|\|)[ \t]*(\d{1,2})[ \t]*(?=\||$)", re.M)
LIST_HOUR = re.compile(r"(?<![\d:.])(\d{1,2})\s*(?:,|and|or|&)\s*(?=\d{1,2}(?::\d{2})?\s*[ap]\.?m\.?)", re.I)
MIDNIGHT = re.compile(r"\bmidnight\b|午夜|深夜0時", re.I)
# English duration words: "an hour", "half an hour", "two and a half days".
EN_NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                   "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
                   "thirty": 30, "forty": 40, "forty-five": 45, "fifty": 50, "sixty": 60, "ninety": 90}
EN_NUMBER_WORD = re.compile(r"\b(" + "|".join(sorted(EN_NUMBER_WORDS, key=len, reverse=True)) + r")\b", re.I)
# English clock words become digits before reading clocks: "half past four" → 4:30, "at seven" → at 7.
_EN_HOURS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
_EN_WORD = "(" + "|".join(_EN_HOURS) + ")"
_EN_HOUR = r"(\d{1,2}|" + _EN_WORD[1:]


def _hour(word):
    return int(word) if word.isdecimal() else _EN_HOURS.index(word.lower()) + 1


EN_CLOCK_WORDS = [
    (rf"\bhalf past {_EN_HOUR}\b", lambda m: f"{_hour(m[1])}:30"),
    (rf"\bquarter past {_EN_HOUR}\b", lambda m: f"{_hour(m[1])}:15"),
    (rf"\bquarter to {_EN_HOUR}\b", lambda m: f"{(_hour(m[1]) - 2) % 12 + 1}:45"),
    (rf"\b{_EN_WORD}[ -](fifteen|thirty|forty-five)\b", lambda m: f"{_hour(m[1])}:{EN_NUMBER_WORDS[m[2].lower()]}"),
    (rf"\b{_EN_WORD}(?=\s*(?:o['’]clock|[ap]\.?m\.?)\b)", lambda m: str(_hour(m[1]))),
    (rf"\b(at|from|until|till|by|before|after|around|about|to|between|and|for) {_EN_WORD}\b", lambda m: f"{m[1]} {_hour(m[2])}"),
]
EN_CLOCK_WORDS = [(re.compile(p, re.I), write) for p, write in EN_CLOCK_WORDS]


def _en_clock_digits(text):
    for pattern, write in EN_CLOCK_WORDS:
        text = pattern.sub(write, text)
    return text


def valid_time(value):
    if not isinstance(value, str) or not TIME_ISO.fullmatch(value):
        return False
    try:
        time.fromisoformat(value)
        return True
    except ValueError:
        return False


def valid_datetime(value):
    if not isinstance(value, str) or not DATETIME_ISO.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def _chinese_number(expr):
    total, digit = 0, 0
    for c in expr:
        if c in "十百":
            total += (digit or 1) * (10 if c == "十" else 100)
            digit = 0
        else:
            digit = _CJK_DIGITS[c]
    return total + digit


def _clock_readings(text, words=True):
    """Yield (possible readings, explicit am/pm, wording, (start, end)) for each clock expression.
    Limitation: English hour words are matched after rewriting them as digits, so their wording shows the digits ("at 6")
    and their span does not index the original text; words=False skips the rewrite and its spans index the text."""
    if words:
        text = _en_clock_digits(text)
    for match in CLOCK.finditer(text):
        g = match.groupdict()
        h = int(g["hour"]) if g["hour"].isdecimal() else _chinese_number(g["hour"])
        minute = g["minute"] or g["cjk_minute"] or ("30" if g["half"] else "15" if g["quarter"] == "一刻" else "45" if g["quarter"] else "0")
        m = int(minute) if minute.isdecimal() else _chinese_number(minute)
        s = int(g["second"]) if g["second"] else None
        # A numeral after 點 without 分 may be minutes (三點十五) or the next word (12點一起吃午餐): keep both.
        minutes = {m, 0} if g["cjk_minute"] and "分" not in match.group(0) else {m}
        minutes = {x for x in minutes if x <= 59}
        if h > 23 or not minutes or (s is not None and s > 59):
            continue
        marker = g["ampm"] or g["period"]
        # 08:00 and 15:00 read as 24-hour; 10:00 to 12:59 may still be evening in a 12-hour document.
        clock24 = g["minute"] is not None and g["hour"].isdecimal() and (g["hour"].startswith("0") or h == 0 or h > 12)
        if marker and 1 <= h <= 12:
            pm = marker.lower().startswith("p") or marker in ("下午", "中午", "晚上", "傍晚", "午後", "夜")
            if marker in ("晚上", "夜") and (h == 12 or h < 6):
                pm = False
            hours = {h % 12 + (12 if pm else 0)}
        elif marker or clock24 or h == 0 or h > 12:
            hours = {h}
        else:
            hours = {h % 12, h % 12 + 12}
        readings = {f"{hour:02d}:{x:02d}" + (f":{s:02d}" if s is not None else "") for hour in hours for x in minutes}
        written = match.group(0)
        start = match.start() + len(written) - len(written.lstrip())
        yield readings, bool(marker) or clock24 or h == 0 or h > 12, written.strip(), (start, start + len(written.strip()))
    for m in COMPACT_CLOCK.finditer(text):
        value = f"{int(m[1]):02d}:{int(m[2]):02d}"
        if valid_time(value):
            yield {value}, True, m.group(0), m.span()
    for m in HOUR_RANGE.finditer(text):
        for readings, explicit, _, _ in _clock_readings(f"{m[1]} {m[3]}; {m[2]} {m[3]}"):
            yield readings, explicit, m.group(0), m.span()
    for pattern, value in ((NOON, "12:00"), (MIDNIGHT, "00:00")):
        for m in pattern.finditer(text):
            yield {value}, True, m.group(0), m.span()
    for m in [*EN_BARE_HOUR.finditer(text), *TABLE_HOUR.finditer(text), *LIST_HOUR.finditer(text)]:
        if 1 <= int(m[1]) <= 12:
            yield {f"{int(m[1]) % 12:02d}:00", f"{int(m[1]) % 12 + 12:02d}:00"}, False, m.group(0).strip(" \t|"), m.span(1)


def times_in(text):
    """Every supported clock reading, including both readings of an unmarked 1–12 hour."""
    return {value for readings, _, _, _ in _clock_readings(text) for value in readings}


def _clock_matches(value, readings):
    """Match an HH:MM answer to a written clock with optional seconds in the same minute."""
    return value in readings or (len(value) == 5 and any(reading.startswith(value + ":") for reading in readings))


def clock_inference(value, state):
    """How the source supports the clock time value (HH:MM): None when no occurrence leaves its am/pm open, else
    {"found": wordings, "readings": every reading they allow} for the occurrences that allow it without am/pm, a period
    word or a 24-hour form. Conservative: one such occurrence is enough even when another states the value, because
    nothing here tells which occurrence the field was read from. A colon time read as written ("10:00" as 10:00) counts
    as stated."""
    found, readings = [], set()
    for options, explicit, wording, _ in _clock_readings(state):
        if not _clock_matches(value, options) or explicit:
            continue
        colon = re.search(r"(\d{1,2})[:：](\d{2})", wording)
        if colon and f"{int(colon[1]):02d}:{colon[2]}" == value[:5]:
            continue
        found.append(wording)
        readings |= {option[:len(value)] for option in options}  # an HH:MM answer reads 8:30:12 as 08:30 or 20:30
    return {"found": found, "readings": sorted(readings)} if found else None


def parse_time(expr):
    """Resolve one explicit clock expression; never infer am/pm from the activity."""
    if valid_time(expr):
        return expr
    clocks = list(_clock_readings(expr))
    values = {value for readings, _, _, _ in clocks for value in readings}
    return values.pop() if clocks and all(explicit for _, explicit, _, _ in clocks) and len(values) == 1 else None


def duration_in(iso, unit):
    """Convert within fixed-length units or calendar units; never convert between them."""
    match = DURATION.fullmatch(iso) if isinstance(iso, str) else None
    if match is None or unit not in DURATION_UNITS:
        return None
    fixed = {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800}
    calendar = {"months": 1, "years": 12}
    factors = fixed if unit in fixed else calendar
    parts = {k: Decimal(v) for k, v in match.groupdict().items() if v is not None}
    if any(k not in factors for k in parts):
        return None
    result = sum(v * factors[k] for k, v in parts.items()) / factors[unit]
    return int(result) if result == result.to_integral_value() else float(result)


def _dates(text):
    """(YYYY-MM-DD, start, end) for every date in the text whose full year/month/day can be determined."""

    def found(y, m, d, match):
        try:
            end = match.end() + (text[match.end():match.end() + 1] in ("日", "号", "號"))  # the day's own suffix is part of the date
            yield date(int(y), int(m), int(d)).isoformat(), match.start(), end
        except ValueError:
            pass

    for match in YMD.finditer(text):
        yield from found(*match.groups(), match)
    for match in MDY_WORDS.finditer(text):
        m, d, y = match.groups()
        yield from found(y, MONTHS.index(m.lower()) + 1, d, match)
    for match in DMY_WORDS.finditer(text):
        d, m, y = match.groups()
        yield from found(y, MONTHS.index(m.lower()) + 1, d, match)
    for match in ROC.finditer(text):
        y1, m1, d1, y2, m2, d2 = match.groups()
        yield from found(int(y1 or y2) + 1911, m1 or m2, d1 or d2, match)
    for match in ERA.finditer(text):
        e1, y1, m1, d1, e2, y2, m2, d2 = match.groups()
        yield from found(ERAS[e1 or e2] + (1 if y1 == "元" else int(y1 or y2)), m1 or m2, d1 or d2, match)
    for match in NUMERIC_DATE.finditer(text):
        a, b, y = match.groups()
        a, b = int(a), int(b)
        if a == b or a > 12 >= b:  # day/month/year
            yield from found(y, b, a, match)
        if a == b or b > 12 >= a:  # month/day/year
            yield from found(y, a, b, match)


def dates_in(text):
    """Every date in the text whose full year/month/day can be determined, as YYYY-MM-DD."""
    return {iso for iso, _, _ in _dates(text)}


def _numbers(text):
    """(value, start, end) for every reading of every number in the text (thousands separators removed); the reading
    with a multiplier unit spans the unit too. Decimal avoids 1.2 × 10000 ≠ 12000."""
    for match in NUMBER.finditer(text):
        digits, unit = match.groups()
        try:
            value = Decimal(digits.replace(",", ""))
        except DecimalException:
            continue
        yield value, match.start(1), match.end(1)
        if DOT_THOUSANDS.fullmatch(digits):  # "60.000" is 60000 where a dot separates thousands (id, de, es, ...)
            yield Decimal(digits.replace(".", "")), match.start(1), match.end(1)
        if unit:
            try:
                converted = value * MULTIPLIERS[unit.lower()]
            except DecimalException:
                continue
            yield converted, match.start(1), match.end(2)

    # Add European, whole scientific, and signed readings without losing legacy readings.
    # Consuming each whole expression keeps an exponent's minus from becoming a separate negative number.
    for match in chain(NUMBER_SOURCE.finditer(text), SPACE_NUMBER_SOURCE.finditer(text), COMMA_NUMBER_SOURCE.finditer(text)):
        digits = match["digits"]
        european = match.re is not NUMBER_SOURCE
        exponent = None if european else match["exponent"] or match["power"] or match["superscript"]
        number = (digits.translate(_EUROPEAN_DIGITS) if european else digits.replace(",", ""))
        number += "e" + exponent.translate(_EXPONENT_DIGITS) if exponent else ""
        try:
            value = Decimal(number)
        except DecimalException:
            continue
        start = match.start("number")
        sign = start - 1 - int(text[start - 1:start] == " ")
        if exponent:
            candidate = sign if sign >= 0 and text[sign] in "-−－" else start
            before = text[candidate - 1:candidate]
            after = text[match.end("number"):match.end("number") + 1]
            if ((before == "." or before and before.isascii() and (before.isalnum() or before == "_"))
                    or after and after.isascii() and (after.isalnum() or after == "_")):
                continue
        previous = text[sign - 1:sign]
        negative_start = (sign if sign >= 0 and text[sign] in "-−－"
                          and not (previous and previous.isascii() and previous.isalnum()) else None)
        readings = [(value, match.end("number"))]
        if not exponent and DOT_THOUSANDS.fullmatch(digits):
            readings.append((Decimal(digits.replace(".", "")), match.end("number")))
        if match["unit"]:
            try:
                converted = value * MULTIPLIERS[match["unit"].lower()]
            except DecimalException:
                pass
            else:
                if converted or not value:  # an underflow to zero is not a zero in the text
                    readings.append((converted, match.end("unit")))
        for reading, end in readings:
            yield reading, start, end
            if negative_start is not None:
                yield reading.copy_negate(), negative_start, end
            elif (opened := OPEN_PAREN.search(text, max(0, start - 3), start)) and (closed := CLOSE_PAREN.match(text, end)):
                yield reading.copy_negate(), opened.start(), closed.end()


def numbers_in(text):
    """Every numeric reading, including signed/scientific values, magnitudes, and multiplier conversions."""
    return {value for value, _, _ in _numbers(text)}


def conflict_values(value):
    """The values of a conflict answer {"conflict": [...]} (two or more distinct nonempty strings, each copied verbatim
    from the source); None for any other value. Only a whole field takes this form, never a list item or a row cell."""
    if isinstance(value, dict) and value.keys() == {"conflict"}:
        found = value["conflict"]
        if (isinstance(found, list) and len(found) >= 2 and len(set(map(str, found))) == len(found)
                and all(isinstance(x, str) and x.strip() for x in found)):
            return found
    return None


@lru_cache(maxsize=4)
def _collapsed(text):
    return " ".join(text.split())


def _iso_text_date(value):
    """A text answer written as a real calendar date in ASCII YYYY-MM-DD."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def grounded(value, spec_or_type, state):
    """Can this value be traced back to the source? null always counts as yes."""
    if value is None:
        return True
    if (found := conflict_values(value)) is not None:
        return all(x in state for x in found)
    spec = {"type": spec_or_type} if isinstance(spec_or_type, str) else spec_or_type
    type_ = spec["type"]
    if type_ == "text":
        if not isinstance(value, str):
            return False
        if value.strip() and value in state:
            return True
        normalized = " ".join(value.split())
        if not normalized:
            return False
        return normalized in _collapsed(state) or (_iso_text_date(value) and date_grounded(value, state))
    if type_ == "list":
        items = spec.get("items", "text")
        if isinstance(items, dict):
            return all(isinstance(row, dict) and row.keys() == items.keys()
                       and all(grounded(row[k], cell, state) for k, cell in items.items()) for row in value)
        return all(grounded(x, items, state) for x in value)
    if type_ == "number":
        try:
            return Decimal(str(value)) in numbers_in(state) or (value == 0 and bool(ZERO_WORDS.search(state)))
        except InvalidOperation:
            return False
    if type_ == "date":
        if ISO.fullmatch(value):
            return date_grounded(value, state)
        if m := YEARLESS.fullmatch(value):  # --MM-DD: the month and day are written, the year is not
            return (int(m[1]), int(m[2])) in month_days_in(state)
        if m := YEAR_MONTH.fullmatch(value):
            # Limitation: the month counts as written when its name or its bare number appears anywhere in the text;
            # tie it to the year's position if a year-month answer is ever seen to pass on unrelated numbers
            month = int(m[2])
            return 1 <= month <= 12 and int(m[1]) in years_in(state) and bool(
                re.search(rf"\b{MONTHS[month - 1]}|(?<!\d)0?{month}(?!\d)", state, re.I))
        return value.strip() != "" and value in state
    if type_ == "time":
        return _clock_matches(value, times_in(state)) if TIME_ISO.fullmatch(value) else bool(value.strip()) and value in state
    if type_ == "datetime":
        if DATETIME_ISO.fullmatch(value):
            day, clock = value.split("T")
            return valid_datetime(value) and date_grounded(day, state) and _clock_matches(clock, times_in(state))
        return bool(value.strip()) and value in state
    if type_ == "duration":
        match = DURATION.fullmatch(value)
        if match is None:
            return False
        written = {Decimal(digits.replace(",", "")) for digits, _ in NUMBER.findall(state)}
        written.update(Decimal(_chinese_number(n)) for n in re.findall(_CJK_NUMBER, state))
        written.update(Decimal(EN_NUMBER_WORDS[w.lower()]) for w in EN_NUMBER_WORD.findall(state))
        if "半" in state or re.search(r"\bhalf\b", state, re.I):
            written |= {Decimal("0.5")} | {n + Decimal("0.5") for n in written if n == int(n)}
        return all(Decimal(n) in written for n in match.groups() if n is not None)
    return False


def normalize_date(value):
    """A date answer that spells out a full date (2025-10-2, 2025.10.02, ROC year 114, May 3) → YYYY-MM-DD; anything else unchanged."""
    found = dates_in(value)
    return found.pop() if len(found) == 1 else value


MD_CJK = re.compile(r"(\d{1,2})\s*月\s*(\d{1,2})\s*[日号號]")
MD_NUMERIC = re.compile(r"(?<![\d/.\-])(\d{1,2})\s*[/.\-]\s*(\d{1,2})(?![\d/.\-])")
MD_WORDS = re.compile(_MONTH + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b", re.I)
DM_WORDS = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH, re.I)
RELATIVE = {"明後日": 2, "あさって": 2, "day after tomorrow": 2, "後天": 2, "后天": 2, "今天": 0, "今日": 0, "today": 0,
            "明天": 1, "明日": 1, "tomorrow": 1, "昨天": -1, "昨日": -1, "yesterday": -1}
IN_DAYS = re.compile(r"(\d+)\s*(?:天|日)\s*(?:後|后)|\bin\s+(\d+)\s+days?\b", re.I)
YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)|(?:民國|民国)\s*(\d{1,3})\s*年|(?<!\d)(1\d{2})\s*年|(令和|平成|昭和)\s*(元|\d{1,2})\s*年")


def years_in(text):
    """Every year written in the text (4-digit, ROC, Japanese era, or the year of a full date)."""
    years = {int(d[:4]) for d in dates_in(text)}
    for western, roc1, roc2, era, era_year in YEAR.findall(text):
        if western:
            years.add(int(western))
        elif roc1 or roc2:
            years.add(int(roc1 or roc2) + 1911)
        else:
            years.add(ERAS[era] + (1 if era_year == "元" else int(era_year)))
    return years


def _month_day_spans(text):
    """((month, day), start, end) for every month and day written in the text; a numeric 8/5 gives both readings."""
    for match in MD_CJK.finditer(text):
        yield (int(match[1]), int(match[2])), *match.span()
    for match in MD_WORDS.finditer(text):
        yield (MONTHS.index(match[1][:3].lower()) + 1, int(match[2])), *match.span()
    for match in DM_WORDS.finditer(text):
        yield (MONTHS.index(match[2][:3].lower()) + 1, int(match[1])), *match.span()
    for match in MD_NUMERIC.finditer(text):
        a, b = int(match[1]), int(match[2])
        yield (a, b), *match.span()
        yield (b, a), *match.span()


def month_days_in(text):
    """Every (month, day) written in the text; a numeric 8/5 gives both readings."""
    return {month_day for month_day, _, _ in _month_day_spans(text)}


def date_grounded(iso, state):
    """A YYYY-MM-DD date written in full, or whose month/day and year are both written somewhere in the text."""
    if iso in dates_in(state):
        return True
    y, m, d = map(int, iso.split("-"))
    return (m, d) in month_days_in(state) and y in years_in(state)


def _month_days(expr):
    """The (month, day) pairs resolve_date reads from an expression: written months first, else numeric month/day."""
    months_days = [(int(m), int(d)) for m, d in MD_CJK.findall(expr)]
    months_days += [(MONTHS.index(m[:3].lower()) + 1, int(d)) for m, d in MD_WORDS.findall(expr)]
    months_days += [(MONTHS.index(m[:3].lower()) + 1, int(d)) for d, m in DM_WORDS.findall(expr)]
    if not months_days:
        months_days = [(int(a), int(b)) if int(a) <= 12 else (int(b), int(a)) for a, b in MD_NUMERIC.findall(expr)]
    return months_days


def resolve_date(expr, reference):
    """Turn an incomplete date expression into YYYY-MM-DD using the caller's reference date (datetime.date); None when it can't.
    Handles month+day (the year nearest the reference date: a "1/15" on a December document is next January), today/tomorrow/yesterday,
    and "N days later". Weekday phrases (next Wednesday in Chinese, next Friday) stay unresolved: languages disagree on what "next week" means.
    Limitation: numeric 8/5 is read month/day (Taiwan, Japan, US); add a date_order request option when day/month callers show up."""
    if reference is None:
        return None
    candidates = []
    for word, days in sorted(RELATIVE.items(), key=lambda kv: -len(kv[0])):
        if word in expr.lower():
            candidates.append(reference + timedelta(days=days))
            break
    for a, b in IN_DAYS.findall(expr):
        candidates.append(reference + timedelta(days=int(a or b)))
    for m, d in _month_days(expr):
        years = []
        for y in (reference.year - 1, reference.year, reference.year + 1):
            try:
                years.append(date(y, m, d))
            except ValueError:
                pass
        if years:
            candidates.append(min(years, key=lambda x: abs(x - reference)))
    return candidates[0].isoformat() if len(set(candidates)) == 1 else None


WEEKDAY = re.compile(
    r"[週周]末|(?:星期|[週周]|禮拜|礼拜)[一二三四五六日天]|[月火水木金土日]曜日?|[下上來来今這这]\s*[個个]?\s*(?:[週周]|星期|禮拜|礼拜)"
    r"|\b(?:mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:r(?:s(?:day)?)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)\b", re.I)


def _outer(spans):
    """Sorted unique spans, without those inside another span."""
    return sorted(s for s in set(spans) if not any(o != s and o[0] <= s[0] and s[1] <= o[1] for o in spans))


def _standalone(text, start, end):
    """The span of a number written on its own, without trailing punctuation; None for digits glued to a date, a clock or
    a code (the 03 of 05/03/2026, the 3 of 3:30), which is not where a number answer comes from."""
    while end > start and text[end - 1] in ",.":
        end -= 1
    before, after = text[start - 1:start], text[end:end + 2]
    signed = text[start:start + 1] in ("-", "−", "－", "(")
    glued_before = not signed and (before in tuple("0123456789/:.") or (before == "-" and text[start - 2:start - 1].isdigit()))
    glued_after = after[:1] in tuple("0123456789/:-") or (after[:1] == "." and after[1:].isdigit())
    return None if end == start or glued_before or glued_after else (start, end)


def _find_all(needle, text):
    spans, at = [], text.find(needle)
    while needle and at >= 0:
        spans.append((at, at + len(needle)))
        at = text.find(needle, at + 1)
    return spans


def _text_spans(value, text):
    """Find whitespace-normalized text matches in the original text, preserving original offsets."""
    value = " ".join(value.split())
    if not value:
        return []
    pattern = re.compile(r"\s+".join(re.escape(word) for word in value.split(" ")))
    spans, start = [], 0
    while match := pattern.search(text, start):
        spans.append(match.span())
        start = match.start() + 1
    return spans


def _date_spans(iso, text):
    """Where the text writes this date: in full, or as month and day when the year is written elsewhere (date_grounded's two routes)."""
    spans = [(s, e) for found, s, e in _dates(text) if found == iso]
    year, month, day = map(int, iso.split("-"))
    if year in years_in(text):
        spans += [(s, e) for month_day, s, e in _month_day_spans(text) if month_day == (month, day)]
    return _outer(spans)


def _time_spans(value, text):
    """Where the text writes this clock time; an HH:MM answer includes written seconds in its full span.
    None when an occurrence is spelled with English hour words (they shift positions, so the occurrence count would be wrong)."""
    spans = [span for readings, _, _, span in _clock_readings(text, words=False) if _clock_matches(value, readings)]
    if len(spans) != sum(_clock_matches(value, readings) for readings, _, _, _ in _clock_readings(text)):
        return None
    return _outer(spans)


def source_spans(value, spec_or_type, state):
    """Where in state the source expression behind a value sits: a sorted list of (start, end) str indices, end exclusive,
    every occurrence; None when grounded() cannot tell the position exactly (a duration, a zero read from "free", a
    clock time spelled with English words, a datetime whose date and time are not each written once on one line).
    Mirrors grounded() for the scalar types; lists and rows are handled per item and cell by the caller."""
    spec = {"type": spec_or_type} if isinstance(spec_or_type, str) else spec_or_type
    type_ = spec["type"]
    if value is None or type_ in ("list", "duration") or conflict_values(value) is not None:
        return None
    if type_ == "number":
        try:
            wanted = Decimal(str(value))
        except InvalidOperation:
            return None
        spans = _outer([span for found, s, e in _numbers(state) if found == wanted and (span := _standalone(state, s, e))])
    elif type_ == "text":
        if not isinstance(value, str):
            return None
        if not " ".join(value.split()):
            return None
        spans = _find_all(value, state) + _text_spans(value, state)
        if _iso_text_date(value) and date_grounded(value, state):
            spans += _date_spans(value, state)
        spans = _outer(spans)
    elif type_ == "date" and ISO.fullmatch(value):
        spans = _date_spans(value, state)
    elif type_ == "time" and TIME_ISO.fullmatch(value):
        spans = _time_spans(value, state)
    elif type_ == "datetime" and DATETIME_ISO.fullmatch(value):
        day, clock = value.split("T")
        dates, clocks = _date_spans(day, state), _time_spans(clock, state)
        if not (dates and clocks and len(dates) == len(clocks) == 1):
            return None
        start, end = min(dates[0][0], clocks[0][0]), max(dates[0][1], clocks[0][1])
        spans = [] if "\n" in state[start:end] else [(start, end)]
    else:
        spans = _find_all(value, state)
    return spans or None


def year_from_reference(expr):
    """Does resolve_date take the year of this date expression from the reference date: a month and day without a year,
    not written as a relative word (tomorrow, in 3 days)?"""
    lower = expr.lower()
    return (bool(_month_days(expr)) and not dates_in(expr)
            and not (any(word in lower for word in RELATIVE) or IN_DAYS.search(expr)))


def _blank(text, spans):
    chars = list(text)
    for start, end in spans:
        chars[start:end] = " " * (end - start)
    return "".join(chars)


def _date_reason(expr):
    """Why a copied date expression is not a complete date, first match wins: order_unclear (05/03/2026), no_year
    (exactly one valid month and day and nothing else written), relative (tomorrow, a weekday), unparsed."""
    found = [expr]
    for a, b, y in NUMERIC_DATE.findall(expr):
        if int(a) != int(b) and int(a) <= 12 and int(b) <= 12:
            try:
                return {"reason": "order_unclear", "found": found,
                        "candidates": [date(int(y), int(a), int(b)).isoformat(), date(int(y), int(b), int(a)).isoformat()]}
            except ValueError:
                break
    days = list(dict.fromkeys(_month_days(expr)))
    if len(days) == 1:
        try:
            date(2024, *days[0])
        except ValueError:
            days = []
    rest = _blank(expr, [(start, end) for _, start, end in _month_day_spans(expr)])
    if len(days) == 1 and not re.search(r"\d|年", rest):
        return {"reason": "no_year", "found": found, "parts": {"month": days[0][0], "day": days[0][1]}}
    if any(word in expr.lower() for word in RELATIVE) or IN_DAYS.search(expr) or WEEKDAY.search(expr):
        return {"reason": "relative", "found": found}
    return {"reason": "unparsed", "found": found}


def unresolved_reading(kind, expr, reference):
    """Why a date, time or datetime expression the model copied could not become a value: one entry
    {"reason", "found": [expr], ...} whose candidates are ISO strings. Deterministic, first match wins:
    date      order_unclear, no_year (only without a reference date), relative, unparsed
    time      am_pm_unclear (one clock expression whose am/pm is open), unparsed
    datetime  the date part first, as for date (order_unclear only when the clock is settled, because its candidates are
              datetimes), then the clock (am_pm_unclear, candidates are datetimes), then unparsed
    any other kind (a duration that cannot change unit): unparsed."""
    unparsed = {"reason": "unparsed", "found": [expr]}
    if kind not in ("date", "time", "datetime"):
        return unparsed
    day = None
    if kind in ("date", "datetime"):
        complete = dates_in(expr)
        day = next(iter(complete)) if len(complete) == 1 else resolve_date(expr, reference) if not complete else None
        if day is None:
            if complete:
                return unparsed
            reason = _date_reason(_blank(expr, [span for *_, span in _clock_readings(expr, words=False)]) if kind == "datetime" else expr)
            reason |= {"found": [expr]}
            if reason["reason"] == "order_unclear" and kind == "datetime":
                clock = parse_time(expr)
                if not clock:
                    return unparsed
                reason["candidates"] = [f"{c}T{clock[:5]}" for c in reason["candidates"]]
            return unparsed if reason["reason"] == "no_year" and reference is not None else reason
    if kind == "date":
        return unparsed
    clocks = list(_clock_readings(expr))
    if len(clocks) == 1 and not clocks[0][1]:
        readings = sorted(clocks[0][0])
        return {"reason": "am_pm_unclear", "found": [expr], "candidates": [f"{day}T{r[:5]}" for r in readings] if day else readings}
    return unparsed


if __name__ == "__main__":
    assert grounded(45000, "number", "月薪 4.5 萬，另有獎金") and grounded(4.5, "number", "月薪 4.5 萬")
    assert grounded(12000, "number", "価格は1.2万円です") and grounded(1200000, "number", "about $1.2 million")
    assert grounded(1280, "number", "NT$1,280 元") and grounded(45000, "number", "salary $45k/year")
    assert not grounded(5, "number", "5km 路跑") or grounded(5, "number", "5km")  # km is not a multiplier
    assert not grounded(5000, "number", "5km 路跑") and not grounded(46, "number", "4.6 公斤")
    assert grounded(3000, "number", "３千円")  # Fullwidth digits
    assert not grounded(5240000, "number", "(in thousands)\nRevenue 5,240")  # a table-wide unit is not applied
    assert grounded(60000, "number", "Subtotal 60.000") and grounded(9500, "number", "Total 9.500,00")  # dot thousands (CORD receipts)
    assert dates_in("Due May 3, 2026 and 3rd June 2026") == {"2026-05-03", "2026-06-03"}
    assert dates_in("Sept. 9, 2026") == {"2026-09-09"}
    assert dates_in("05/03/2026") == set() and dates_in("05/05/2026") == {"2026-05-05"}
    assert dates_in("13/05/2026") == {"2026-05-13"} and dates_in("05/13/2026") == {"2026-05-13"}
    assert dates_in("令和8年5月3日、民國114年5月3日") == {"2026-05-03", "2025-05-03"}
    assert dates_in("繳費期限 114/11/15，R7.4.1 開始，令和元年5月1日，平成31年4月30日") == {"2025-11-15", "2025-04-01", "2019-05-01", "2019-04-30"}
    assert dates_in("民國１１４年１１月１５日") == {"2025-11-15"} and dates_in("民國114年11月") == set()  # Fullwidth digits; a date without a day does not count
    assert dates_in("訂單 99/5/3") == set()  # Do not treat 2-digit years without an ROC marker as ROC years
    assert "2025-05-03" not in dates_in("編號 2114/5/3")  # Do not treat 114 within a 4-digit year as an ROC year
    assert dates_in("2026年5月3日、２０２６年５月４日、2026.5.5") == {"2026-05-03", "2026-05-04", "2026-05-05"}
    assert grounded("王小明", "text", "聯絡人王小明老師") and not grounded("", "text", "x")
    assert grounded(["a", "b"], "list", "a、b") and grounded([], "list", "無")
    assert grounded(0, "number", "Entry fee waived") and grounded(0, "number", "報名費：免收") and not grounded(0, "number", "報名費待定")
    assert grounded("8月5日", "date", "8月5日（三）集合") and not grounded("8月6日", "date", "8月5日集合")
    assert normalize_date("2025-10-2") == "2025-10-02" and normalize_date("民國114年5月3日") == "2025-05-03"
    assert normalize_date("8月5日") == "8月5日" and normalize_date("05/03/2026") == "05/03/2026"
    ref = date(2026, 10, 30)
    assert resolve_date("8月5日", ref) == "2026-08-05" and resolve_date("1/15", date(2026, 12, 20)) == "2027-01-15"
    assert resolve_date("Aug 5th", ref) == "2026-08-05" and resolve_date("5 August", ref) == "2026-08-05"
    assert resolve_date("明天下午", ref) == "2026-10-31" and resolve_date("tomorrow", ref) == "2026-10-31"
    assert resolve_date("明後日", ref) == "2026-11-01" and resolve_date("3天後", ref) == "2026-11-02"
    assert resolve_date("下週三", ref) is None and resolve_date("next Friday", ref) is None
    assert resolve_date("8/5-8/7", ref) is None and resolve_date("2月30日", ref) is None and resolve_date("8月5日", None) is None
    assert resolve_date("13/5", ref) == "2026-05-13"
    assert times_in("3點") == {"03:00", "15:00"}
    assert times_in("下午三點半") == {"15:30"} and times_in("15時") == {"15:00"}
    assert times_in("3:30 pm") == {"15:30"} and times_in("中午12點") == {"12:00"}
    assert times_in("1500 hrs; 午前十一時十五分; 14:00–16:00") == {"15:00", "11:15", "14:00", "16:00"}
    assert times_in("早上兩點; 晚上九點; 15:30:45; noon") == {"02:00", "21:00", "15:30:45", "12:00"}
    assert times_in("25:00; 15:61; 2026年11月3日") == set()
    assert parse_time("下午三點半") == "15:30" and parse_time("15時") == "15:00"
    assert parse_time("3:30 pm") == "15:30" and parse_time("noon") == "12:00"
    assert parse_time("3點開會") is None and parse_time("8 o'clock") is None
    assert parse_time("14:00–16:00") is None and parse_time("中午12點") == "12:00"
    assert grounded("P2W", "duration", "兩週") and grounded("PT1.5H", "duration", "一個半小時")
    assert grounded("PT90M", "duration", "90分鐘") and grounded("PT90M", "duration", "９０分鐘")
    assert grounded("P100D", "duration", "一百天") and not grounded("PT90M", "duration", "9分鐘")
    assert not grounded("P2X", "duration", "2天")
    assert duration_in("P2W", "days") == 14 and duration_in("PT1H30M", "minutes") == 90
    assert duration_in("P3M", "days") is None and duration_in("P1Y", "months") == 12
    assert duration_in("PT0.5H", "minutes") == 30 and duration_in("P1.5Y", "months") == 18
    assert duration_in("P", "days") is None and duration_in("P1DT", "days") is None
    assert times_in("The meeting is at 3.") == {"03:00", "15:00"} and "19:00" in times_in("open until 7 tonight")
    assert parse_time("at 3 pm") == "15:00" and parse_time("at 3") is None and times_in("midnight") == {"00:00"}
    assert times_in("from 9:30 to 11") >= {"09:30", "11:00", "23:00"} and times_in("about 40 people") == set()
    assert grounded("PT1H", "duration", "about an hour") and grounded("PT0.5H", "duration", "half an hour")
    assert grounded("P2.5D", "duration", "two and a half days") and grounded("PT45M", "duration", "forty-five minutes")
    assert "12:00" in times_in("中午12點一起吃午餐") and times_in("下午三點十五") == {"15:15", "15:00"}
    assert times_in("下午三點十五分") == {"15:15"} and parse_time("下午三點十五分") == "15:15"
    assert "23:30" in times_in("11:30 pm: contractor on site") and times_in("10:00") == {"10:00", "22:00"}
    assert times_in("08:00") == {"08:00"} and parse_time("11:30 pm:") == "23:30"
    assert conflict_values({"conflict": ["8:40", "8點半"]}) == ["8:40", "8點半"]
    assert conflict_values({"conflict": ["8:40"]}) is None and conflict_values({"conflict": ["a", "a"]}) is None
    assert conflict_values({"conflict": ["a", 3]}) is None and conflict_values(["a", "b"]) is None
    assert grounded({"conflict": ["8:40", "8點半"]}, "time", "8:40 出發……8點半準時出發")
    assert not grounded({"conflict": ["8:40", "9點"]}, "time", "8:40 出發……8點半準時出發")
    # Year from a heading or a range start; a year or month/day that is not written still fails
    assert grounded("2026-11-03", "date", "2026年11月 石材受入表\n11月3日 青葉石") and not grounded("2027-11-03", "date", "2026年 11月3日")
    assert grounded("2026-12-20", "date", "令和8年12月7日から12月20日まで") and not grounded("2026-12-21", "date", "令和8年12月7日から12月20日まで")
    assert grounded("2025-11-10", "date", "114 年度第四季稽核：11/10（一）") and grounded("2026-03-05", "date", "2026 年 3 月 排班：3/5")
    assert grounded("2026-10-20T21:00", "datetime", "民國115年10月8日上午11點起至10月20日晚上9點止")
    assert not grounded("2026-08-15", "date", "8月15日集合") and years_in("Version 2.1, 300 people") == set()
    # A bare hour in a table cell or after "for"; a duration after "for" is not a clock
    assert "02:00" in times_in("Owen Hart | 00:30 | 2 | 219") and "20:00" in times_in("B2 | Last Bus | Sat | 8\n")
    assert {"10:00", "22:00"} <= times_in("set for 10 on Wednesday") and times_in("for 2 hours") == set()
    assert times_in("| 40 | 15 |") == set() and "14:00" in times_in("start times: 10 am, 2 and 4 pm")
    assert times_in("vans due at half past four") == {"04:30", "16:30"} and "18:00" in times_in("doors open at six")
    assert times_in("quarter to twelve") == {"11:45", "23:45"} and parse_time("seven thirty pm") == "19:30"
    assert parse_time("six o'clock") is None and times_in("seven guests") == set() and "18:00" in times_in("announced for six")
    assert times_in("1:00 pm; 7:05 am") == {"13:00", "07:05"}
    assert times_in("六點一刻") == {"06:15", "18:15"} and parse_time("下午三點三刻") == "15:45"
    assert clock_inference("20:00", "晚餐 8點開始") == {"found": ["8點"], "readings": ["08:00", "20:00"]}
    assert clock_inference("20:00", "dinner at 8:00 pm") is None and clock_inference("20:00", "晚上8點") is None
    assert clock_inference("20:00", "受付 20:00") is None and clock_inference("10:00", "開場 10:00") is None
    assert clock_inference("22:00", "closes 10:00") == {"found": ["10:00"], "readings": ["10:00", "22:00"]}
    assert clock_inference("19:00", "doors open at seven")["found"] == ["at 7"]
    assert clock_inference("20:00", "8 pm show; dinner at 8")["found"] == ["at 8"]  # one open occurrence is enough
    assert clock_inference("15:00", "14:00–16:00, 3-5 pm") is None and clock_inference("12:00", "noon") is None
    # Source positions: every occurrence of the expression grounded() matched; None when the position is not exact
    assert source_spans(1280, "number", "NT$1,280 元") == [(3, 8)] and source_spans(45000, "number", "月薪 4.5 萬") == [(3, 8)]
    assert source_spans("2026-11-08", "date", "2026年11月8日 … 11月8日") == [(0, 10), (13, 18)]
    assert source_spans("20:00", "time", "晚餐 8點開始") == [(3, 5)] and source_spans("04:30", "time", "half past four") is None
    assert source_spans("P2W", "duration", "兩週") is None and source_spans(0, "number", "免費") is None
    assert unresolved_reading("date", "05/03/2026", None)["candidates"] == ["2026-05-03", "2026-03-05"]
    assert unresolved_reading("date", "8月5日", None)["parts"] == {"month": 8, "day": 5}
    assert unresolved_reading("date", "下週三", date(2026, 7, 20))["reason"] == "relative"
    assert unresolved_reading("time", "8點", None)["candidates"] == ["08:00", "20:00"]
    assert unresolved_reading("date", "2O25 年 12 月 14 日", None)["reason"] == "unparsed"
    assert year_from_reference("1/15") and not year_from_reference("明天")
    print("grounding ok")
