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

FEDDAN_WORDS = ("فدان", "فدانا", "أفدنة", "feddan", "fed", "feddans")
QIRAT_WORDS = ("قيراط", "قيراطا", "قراريط", "qirat", "kirat", "qirats", "kirats")
SAHM_WORDS = ("سهم", "سهما", "أسهم", "sahm", "sahms")


def latin_digits(text):
    for index, digit in enumerate(ARABIC_INDIC):
        text = text.replace(digit, str(index))
    for index, digit in enumerate(EXTENDED_ARABIC_INDIC):
        text = text.replace(digit, str(index))
    return text


def unit_of(word):
    word = word.strip().lower()
    if word in FEDDAN_WORDS:
        return "feddan"
    if word in QIRAT_WORDS:
        return "qirat"
    if word in SAHM_WORDS:
        return "sahm"
    return None


def parse(text):
    """Read an area written the way Egyptian land ads write it."""
    cleaned = latin_digits(text).lower().replace("،", " ")
    pieces = [piece for piece in re.split(r"[\s,]+|\u0648(?=\s)", cleaned) if piece]
    parts = {"feddan": Decimal(0), "qirat": Decimal(0), "sahm": Decimal(0)}

    number = None
    seen = False
    for piece in pieces:
        piece = piece.strip("و")
        if not piece:
            continue
        try:
            number = Decimal(piece)
            continue
        except InvalidOperation:
            pass
        unit = unit_of(piece)
        if unit is None:
            raise ValueError("do not know the unit %r in %r" % (piece, text))
        if number is None:
            number = Decimal(1)
        parts[unit] += number
        seen = True
        number = None

    if not seen:
        raise ValueError("no feddan, qirat or sahm in %r" % text)
    return parts


def to_square_metres(parts):
    return (parts["feddan"] * FEDDAN_M2
            + parts["qirat"] * QIRAT_M2
            + parts["sahm"] * SAHM_M2)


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
    lines = []
    lines.append("  %s feddan + %s qirat + %s sahm"
                 % (count(parts["feddan"]), count(parts["qirat"]), count(parts["sahm"])))
    lines.append("  = %s m2 = %s hectare = %s acre"
                 % (show(square_metres), show(square_metres / HECTARE_M2, 3),
                    show(square_metres / ACRE_M2, 3)))
    if price is not None:
        lines.append("  price %s: %s per m2, %s per feddan, %s per qirat"
                     % (money(price), money(price / square_metres),
                        money(price / (square_metres / FEDDAN_M2)),
                        money(price / (square_metres / QIRAT_M2))))
    if per_feddan is not None:
        lines.append("  at %s per feddan the land costs %s"
                     % (money(per_feddan), money(per_feddan * square_metres / FEDDAN_M2)))
    return "\n".join(lines)


def describe_square_metres(square_metres, price=None):
    parts = from_square_metres(square_metres)
    lines = ["  %s m2 = %s hectare = %s acre"
             % (show(square_metres), show(Decimal(square_metres) / HECTARE_M2, 3),
                show(Decimal(square_metres) / ACRE_M2, 3))]
    lines.append("  = %d feddan, %d qirat, %d sahm, %s m2 left over"
                 % (parts["feddan"], parts["qirat"], parts["sahm"], show(parts["rest"])))
    if price is not None:
        lines.append("  price %s: %s per m2, %s per feddan"
                     % (money(price), money(price / Decimal(square_metres)),
                        money(price / (Decimal(square_metres) / FEDDAN_M2))))
    return "\n".join(lines)


def from_csv(path, area_column, price_column):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        if area_column not in fields:
            raise SystemExit("%s has no column %r. Columns: %s" % (path, area_column, ", ".join(fields)))
        if price_column and price_column not in fields:
            raise SystemExit("%s has no column %r. Columns: %s" % (path, price_column, ", ".join(fields)))
        for row in reader:
            price = None
            if price_column and row[price_column].strip():
                price = Decimal(latin_digits(row[price_column]).replace(",", ""))
            square_metres = to_square_metres(parse(row[area_column]))
            print("%s -> %s m2%s"
                  % (row[area_column], show(square_metres),
                     ", %s per m2" % money(price / square_metres) if price is not None else ""))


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

    price = Decimal(latin_digits(args.price).replace(",", "")) if args.price else None
    per_feddan = Decimal(latin_digits(args.per_feddan).replace(",", "")) if args.per_feddan else None

    if args.csv:
        from_csv(args.csv, args.area_column, args.price_column)
        return 0

    if args.sqm:
        square_metres = Decimal(latin_digits(args.sqm).replace(",", ""))
        print(describe_square_metres(square_metres, price))
        return 0

    if not args.area:
        parser.error("give an area, or --sqm, or --csv")

    parts = parse(args.area)
    print(args.area)
    print(describe(parts, price=price, per_feddan=per_feddan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
