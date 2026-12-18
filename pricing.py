"""Transparent, cost-constrained service pricing using comparable quotes."""
import csv
import math
import re
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
from statistics import quantiles


def _ratio(value, field):
    if isinstance(value, float):
        value = Decimal(str(value))
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f'{field} must be finite')
    elif isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f'{field} must be numeric')
    return Fraction(value)


def _positive(value, field):
    ratio = _ratio(value, field)
    if ratio <= 0:
        raise ValueError(f'{field} must be positive')
    return ratio


def _decimal_median(value):
    # A decimal midpoint has only factors 2 and 5 in its denominator.
    # Its fractional digit count cannot exceed the denominator's bit length.
    numerator = Decimal(value.numerator)
    with localcontext() as ctx:
        ctx.prec = numerator.adjusted() + 1 + value.denominator.bit_length()
        return numerator / value.denominator


def _round_up(value):
    return math.ceil(value / 5) * 5


def _economics(cost, margin, fees, labels=('Cost', 'Margin', 'Fees')):
    cost = _positive(cost, labels[0])
    margin = _ratio(margin, labels[1])
    fees = _ratio(fees, labels[2])
    if margin < 0 or fees < 0 or margin + fees >= 1:
        raise ValueError(f'{labels[1]} and {labels[2].lower()} must be nonnegative and total less than 1')
    return cost, margin, fees


def recommend(prices, cost, margin=.20, fees=.08):
    cost, margin, fees = _economics(cost, margin, fees)
    values = sorted(_positive(p, 'Price') for p in prices)
    if len(values) >= 5:
        q1, _, q3 = quantiles(values, n=4, method='inclusive')
        spread = (q3 - q1) * 3 / 2
        values = [p for p in values if q1 - spread <= p <= q3 + spread]
    if len(values) < 3:
        raise ValueError(f'At least three comparable quotes required, got {len(values)}')
    q1, q2, q3 = quantiles(values, n=4, method='inclusive')
    floor = cost / (1 - margin - fees)
    return dict(n=len(values), median=_decimal_median(q2), floor=_round_up(floor),
                aggressive=_round_up(max(q1, floor)), balanced=_round_up(max(q2, floor)),
                premium=_round_up(max(q3, floor)), floor_binds=floor > q2,
                evidence='limited' if len(values) < 10 else 'larger sample (not validated)')


def load_quotes(path):
    required = ('service', 'region', 'scope', 'provider', 'price')
    groups = defaultdict(list)
    seen = set()
    # Defer decoding errors to the offending record despite text read-ahead.
    with open(path, encoding='utf-8-sig', errors='surrogateescape', newline='') as f:
        reader = csv.reader(f, strict=True)
        number = 1
        while True:
            location = 'header (row 1)' if number == 1 else f'row {number}'
            try:
                cells = next(reader, None)
            except csv.Error as exc:
                raise ValueError(f'{location}: malformed CSV: {exc}') from exc
            if cells is None:
                break
            if any(re.search(r'[\udc80-\udcff]', cell) for cell in cells):
                raise ValueError(f'{location}: invalid UTF-8')
            if number == 1:
                header = [cell.strip() for cell in cells]
                for name, count in Counter(header).items():
                    if not name or count > 1:
                        raise ValueError(f'{location}: blank or duplicate column {name!r}')
                for name in required:
                    if name not in header:
                        raise ValueError(f'{location}: missing column {name}')
                number += 1
                continue
            if len(cells) != len(header):
                raise ValueError(f'{location}: expected {len(header)} fields, got {len(cells)}')
            row = dict(zip(header, cells))
            for name in required:
                row[name] = row[name].strip()
                if not row[name]:
                    raise ValueError(f'{location}: missing {name}')
            key = (row['service'], row['region'], row['scope'])
            provider = row['provider']
            identity = (key, provider.casefold())
            if identity in seen:
                raise ValueError(f'{location}: duplicate provider {provider!r} in segment {key!r}')
            seen.add(identity)
            if '_' in row['price']:
                raise ValueError(f'{location}: invalid decimal price')
            try:
                price = Decimal(row['price'])
            except InvalidOperation as exc:
                raise ValueError(f'{location}: invalid decimal price') from exc
            if not price.is_finite() or price <= 0:
                raise ValueError(f'{location}: price must be finite and positive')
            groups[key].append(price)
            number += 1
    if number == 1:
        raise ValueError('Missing CSV header (row 1)')
    if not groups:
        raise ValueError('No quote rows after header')
    return groups


def _decimal_arg(text):
    if '_' in text:
        raise ValueError('invalid decimal')
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError('invalid decimal') from exc


def _json_line(segment, result):
    import json

    def encode(value):
        if isinstance(value, Decimal):
            if not value.is_finite():
                raise ValueError('Non-finite decimal in recommendation')
            number = format(value, 'f')
            return number.rstrip('0').rstrip('.') if '.' in number else number
        return json.dumps(value, ensure_ascii=False, allow_nan=False)

    fields = dict(segment=segment, **result)
    return '{' + ', '.join(f'{encode(k)}: {encode(v)}' for k, v in fields.items()) + '}'


def main():
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quotes', default='data/demo_quotes.csv')
    parser.add_argument('--cost', type=_decimal_arg, required=True, help='Fully loaded cost per job (BRL)')
    parser.add_argument('--margin', type=_decimal_arg, default='0.20')
    parser.add_argument('--fees', type=_decimal_arg, default='0.08')
    args = parser.parse_args()
    try:
        _economics(args.cost, args.margin, args.fees, ('--cost', '--margin', '--fees'))
        groups = load_quotes(args.quotes)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    lines = []
    for key, prices in groups.items():
        try:
            result = recommend(prices, args.cost, args.margin, args.fees)
            lines.append(_json_line(key, result))
        except (ValueError, ArithmeticError) as exc:
            parser.error(f'segment {key!r}: {exc}')
    sys.stdout.buffer.write(('\n'.join(lines) + '\n').encode('utf-8'))


if __name__ == '__main__':
    main()
