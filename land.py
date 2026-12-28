#!/usr/bin/env python3
"""Egyptian land area: feddan, qirat and sahm, in square metres and in money.

    python land.py "2 فدان و12 قيراط و6 سهم"
    python land.py "2.5 feddan" --price 3000000
    python land.py --sqm 10500

One feddan is 24 qirat, one qirat is 24 sahm, and the feddan is 4200.83 m2
(the sources are listed in README.md).
"""

import argparse
import csv
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_FLOOR

FEDDAN_M2 = Decimal("4200.83")
QIRAT_PER_FEDDAN = 24
SAHM_PER_QIRAT = 24
QIRAT_M2 = FEDDAN_M2 / QIRAT_PER_FEDDAN
SAHM_M2 = QIRAT_M2 / SAHM_PER_QIRAT
ACRE_M2 = Decimal("4046.8564224")
HECTARE_M2 = Decimal("10000")

ARABIC_INDIC = "٠١٢٣٤٥٦٧٨٩"
EXTENDED_ARABIC_INDIC = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_DECIMAL = "\u066b"    # ٫ the decimal separator Arabic actually types
ARABIC_THOUSANDS = "\u066c"  # ٬
ARABIC_COMMA = "،"

FEDDAN_WORDS = ("فدان", "فدانا", "أفدنة", "feddan", "fed", "feddans")
QIRAT_WORDS = ("قيراط", "قيراطا", "قراريط", "qirat", "kirat", "qirats", "kirats")
SAHM_WORDS = ("سهم", "سهما", "أسهم", "sahm", "sahms")
# "فدان و500 متر" is how a plot with a feddan and some metres is written
SQM_WORDS = ("م2", "م²", "متر", "مترا", "امتار", "أمتار", "مترمربع",
             "m2", "m²", "sqm", "sq.m", "metre", "meter", "metres", "meters")


def latin_digits(text):
    for index, digit in enumerate(ARABIC_INDIC):
        text = text.replace(digit, str(index))
    for index, digit in enumerate(EXTENDED_ARABIC_INDIC):
        text = text.replace(digit, str(index))
    return text


def plain_number(text, label):
    """One number: a price, or an area already in square metres.

    Thousands separators are dropped, the Arabic decimal separator is read as a
    full stop, and anything that is not a single non-negative number is refused
    by name, so the message says which value was wrong.
    """
    cleaned = (latin_digits(text)
               .replace(ARABIC_DECIMAL, ".")
               .replace(ARABIC_THOUSANDS, "")
               .replace(ARABIC_COMMA, "")
               .replace(",", "")
               .replace(" ", "")
               .replace("\u00a0", ""))
    try:
        number = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError("%s %r is not a number" % (label, text))
    if not number.is_finite():
        raise ValueError("%s %r is not a number" % (label, text))
    if number < 0:
        raise ValueError("%s %r is negative" % (label, text))
    return number


def unit_of(word):
    word = word.strip().lower()
    if word in FEDDAN_WORDS:
        return "feddan"
    if word in QIRAT_WORDS:
        return "qirat"
    if word in SAHM_WORDS:
        return "sahm"
    if word in SQM_WORDS:
        return "sqm"
    return None


def parse(text):
    """Read an area written the way Egyptian land ads write it."""
    cleaned = latin_digits(text).lower()
    cleaned = (cleaned.replace(ARABIC_DECIMAL, ".")
                      .replace(ARABIC_THOUSANDS, " ")
                      .replace(ARABIC_COMMA, " "))
    # "2,5 فدان" is two and a half feddan, "10,500 فدان" is ten thousand five hundred:
    # a comma between digits is a decimal comma unless it groups exactly three digits
    def comma(match):
        run = re.match(r"[0-9]+", cleaned[match.end():])
        group = run.group(0) if run else ""
        return "" if len(group) == 3 else "."

    cleaned = re.sub(r"(?<=[0-9]),(?=[0-9])", comma, cleaned)
    # "2فدان" and "12قيراط": ads often glue the number to its unit
    cleaned = re.sub(r"(?<=[0-9])(?=[^\W\d_])", " ", cleaned)
    pieces = [piece for piece in re.split(r"[\s,]+|\u0648(?=\s)", cleaned) if piece]
    parts = {"feddan": Decimal(0), "qirat": Decimal(0), "sahm": Decimal(0),
             "sqm": Decimal(0)}

    number = None
    seen = False
    for piece in pieces:
        piece = piece.strip("و")
        if not piece:
            continue
        try:
            value = Decimal(piece)
        except InvalidOperation:
            value = None
        if value is not None:
            if not value.is_finite():
                raise ValueError("%r is not a number in %r" % (piece, text))
            if value < 0:
                raise ValueError("%r is a negative area in %r" % (piece, text))
            number = value
            continue
        unit = unit_of(piece)
        if unit is None:
            raise ValueError("do not know the unit %r in %r" % (piece, text))
        if number is None:
            number = Decimal(1)
        parts[unit] += number
        seen = True
        number = None

    if number is not None:
        raise ValueError("the number %s in %r has no unit after it" % (count(number), text))
    if not seen:
        raise ValueError("no feddan, qirat, sahm or square metre in %r" % text)
    return parts


def to_square_metres(parts):
    return (parts["feddan"] * FEDDAN_M2
            + parts["qirat"] * QIRAT_M2
            + parts["sahm"] * SAHM_M2
            + parts.get("sqm", Decimal(0)))


def in_units(parts):
    """The same area in whole feddan and qirat, so 30 qirat reads as 1 feddan 6 qirat."""
    per_feddan = QIRAT_PER_FEDDAN * SAHM_PER_QIRAT
    total_sahm = (parts["feddan"] * per_feddan
                  + parts["qirat"] * SAHM_PER_QIRAT
                  + parts["sahm"])
    feddan = int((total_sahm / per_feddan).to_integral_value(rounding=ROUND_FLOOR))
    rest = total_sahm - feddan * per_feddan
    qirat = int((rest / SAHM_PER_QIRAT).to_integral_value(rounding=ROUND_FLOOR))
    return feddan, qirat, rest - qirat * SAHM_PER_QIRAT


def from_square_metres(square_metres):
    """Split an area back into whole feddan, qirat and sahm, plus the metres left over."""
    left = Decimal(square_metres)
    feddan = int((left / FEDDAN_M2).to_integral_value(rounding=ROUND_FLOOR))
    left -= feddan * FEDDAN_M2
    qirat = int((left / QIRAT_M2).to_integral_value(rounding=ROUND_FLOOR))
    left -= qirat * QIRAT_M2
    sahm = int((left / SAHM_M2).to_integral_value(rounding=ROUND_FLOOR))
    left -= sahm * SAHM_M2
    return {"feddan": feddan, "qirat": qirat, "sahm": sahm, "rest": left}


def show(number, places=2):
    return ("{:,.%df}" % places).format(number)


def count(number):
    """A unit count without noise: 2 rather than 2.00, but 2.5 stays 2.5."""
    text = ("{:,.4f}").format(number).rstrip("0").rstrip(".")
    return text or "0"


def money(number):
    return show(number) + " EGP"


def describe(parts, price=None, per_feddan=None):
    square_metres = to_square_metres(parts)
    feddan, qirat, sahm = in_units(parts)
    lines = []
    written = "  %s feddan + %s qirat + %s sahm" % (count(feddan), count(qirat), count(sahm))
    if parts.get("sqm"):
        written += " + %s m2" % count(parts["sqm"])
    lines.append(written)
    lines.append("  = %s m2 = %s hectare = %s acre"
                 % (show(square_metres), show(square_metres / HECTARE_M2, 3),
                    show(square_metres / ACRE_M2, 3)))
    if square_metres == 0:
        if price is not None or per_feddan is not None:
            lines.append("  the area is zero, so there is no price to divide by it")
        return "\n".join(lines)
    if price is not None:
        lines.append("  price %s: %s per m2, %s per feddan, %s per qirat"
                     % (money(price), money(price / square_metres),
                        money(price / (square_metres / FEDDAN_M2)),
                        money(price / (square_metres / QIRAT_M2))))
    if per_feddan is not None:
        lines.append("  at %s per feddan the land costs %s"
                     % (money(per_feddan), money(per_feddan * square_metres / FEDDAN_M2)))
    return "\n".join(lines)


def describe_square_metres(square_metres, price=None, per_feddan=None):
    square_metres = Decimal(square_metres)
    parts = from_square_metres(square_metres)
    lines = ["  %s m2 = %s hectare = %s acre"
             % (show(square_metres), show(square_metres / HECTARE_M2, 3),
                show(square_metres / ACRE_M2, 3))]
    lines.append("  = %d feddan, %d qirat, %d sahm, %s m2 left over"
                 % (parts["feddan"], parts["qirat"], parts["sahm"], show(parts["rest"])))
    if square_metres == 0:
        if price is not None or per_feddan is not None:
            lines.append("  the area is zero, so there is no price to divide by it")
        return "\n".join(lines)
    if price is not None:
        lines.append("  price %s: %s per m2, %s per feddan"
                     % (money(price), money(price / square_metres),
                        money(price / (square_metres / FEDDAN_M2))))
    if per_feddan is not None:
        lines.append("  at %s per feddan the land costs %s"
                     % (money(per_feddan), money(per_feddan * square_metres / FEDDAN_M2)))
    return "\n".join(lines)


def from_csv(path, area_column, price_column):
    """Read a file of plots. A bad line is named and skipped, the rest still print."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        if area_column not in fields:
            raise SystemExit("%s has no column %r. Columns: %s" % (path, area_column, ", ".join(fields)))
        if price_column and price_column not in fields:
            raise SystemExit("%s has no column %r. Columns: %s" % (path, price_column, ", ".join(fields)))
        failures = 0
        for line, row in enumerate(reader, start=2):
            try:
                square_metres = to_square_metres(parse(row.get(area_column) or ""))
                price = None
                if price_column and (row.get(price_column) or "").strip():
                    price = plain_number(row[price_column], "the price")
            except ValueError as problem:
                failures += 1
                print("%s line %d: %s" % (path, line, problem), file=sys.stderr)
                continue
            text = "%s -> %s m2" % (row[area_column], show(square_metres))
            if price is not None:
                if square_metres == 0:
                    text += ", the area is zero, so there is no price per m2"
                else:
                    text += ", %s per m2" % money(price / square_metres)
            print(text)
    if failures:
        print("%s: %d line(s) could not be read" % (path, failures), file=sys.stderr)
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(description="Convert Egyptian land areas.")
    parser.add_argument("area", nargs="?", help='for example "2 فدان و12 قيراط" or "2.5 feddan"')
    parser.add_argument("--sqm", help="start from square metres instead")
    parser.add_argument("--price", help="total price, to get the price per m2 and per feddan")
    parser.add_argument("--per-feddan", help="price of one feddan, to get the total price")
    parser.add_argument("--csv", help="a file of areas")
    parser.add_argument("--area-column", default="area")
    parser.add_argument("--price-column", default="")
    args = parser.parse_args(argv)

    try:
        price = plain_number(args.price, "the price") if args.price else None
        per_feddan = plain_number(args.per_feddan, "the price per feddan") if args.per_feddan else None
    except ValueError as problem:
        raise SystemExit(str(problem))

    if args.csv:
        if price is not None or per_feddan is not None:
            raise SystemExit("with --csv each plot carries its own price in a column; "
                             "drop --price and --per-feddan")
        return 1 if from_csv(args.csv, args.area_column, args.price_column) else 0

    if args.sqm:
        try:
            square_metres = plain_number(args.sqm, "the area")
        except ValueError as problem:
            raise SystemExit(str(problem))
        print(describe_square_metres(square_metres, price=price, per_feddan=per_feddan))
        return 0

    if not args.area:
        parser.error("give an area, or --sqm, or --csv")

    try:
        parts = parse(args.area)
    except ValueError as problem:
        raise SystemExit(str(problem))
    print(args.area)
    print(describe(parts, price=price, per_feddan=per_feddan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
