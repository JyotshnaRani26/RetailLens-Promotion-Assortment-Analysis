"""Independent exact-decimal control totals from the pinned source."""
import csv
from decimal import Decimal, localcontext
import hashlib
import io
import json
import os
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path(os.environ['LOCALAPPDATA']) / 'RetailLens' / 'data'
PIN = '5e0a3d72fe8562fe0ab995f70fb58b74359e8ec4bbccd1521e2b137da0558f9a'


def totals(stream):
    with localcontext() as context:
        context.prec = 80
        return _totals(stream)


def _totals(stream):
    reader = csv.reader(stream)
    header = next(reader)
    if header[5] != 'SALES_VALUE' or len(header) != 12:
        raise ValueError('Unexpected transaction schema')
    receipts = retail = coupon = match = Decimal(0)
    lines = units = negative = zero_sales = no_match = zero_units = 0
    shortfall = Decimal(0)
    fractions = both_zero = 0
    baskets = {}
    for row in reader:
        lines += 1
        units += int(row[4])
        sale, loyalty, manufacturer, matching = map(Decimal, (row[5], row[7], row[10], row[11]))
        fractions += any(x.as_tuple().exponent < -2 for x in (sale,loyalty,manufacturer,matching))
        receipts += sale
        retail += loyalty
        coupon += manufacturer
        match += matching
        candidate = sale + manufacturer
        baskets[row[1]] = baskets.get(row[1], 0) + candidate
        if candidate < 0:
            negative += 1
            shortfall -= candidate
            zero_sales += sale == 0
            zero_units += int(row[4]) == 0
            both_zero += sale == 0 and int(row[4]) == 0
            no_match += matching == 0
    return dict(fractions=fractions,both_zero=both_zero,lines=lines, units=units, receipts=str(receipts), retail=str(retail),
                coupon=str(coupon), matching=str(match), negative=negative,
                shortfall=str(shortfall), negative_zero_sales=zero_sales,
                negative_zero_units=zero_units, negative_no_match=no_match,
                baskets=len(baskets), negative_baskets=sum(x < 0 for x in baskets.values()))


if __name__ == '__main__':
    manifest = json.loads((ROOT/'docs/dataset_manifest.json').read_text())
    path = PRIVATE/'raw'/manifest['archive']
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != PIN:
            raise ValueError('Archive mismatch')
    with ZipFile(path) as z:
        with z.open(next(n for n in z.namelist() if n.endswith('/transaction_data.csv'))) as f:
            print(json.dumps(totals(io.TextIOWrapper(f, encoding='utf-8-sig', newline=''))))
