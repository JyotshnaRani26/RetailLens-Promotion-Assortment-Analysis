"""Audit the original ZIP in place. Only aggregate outputs persist."""
import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

SOURCE = "https://www.dunnhumby.com/source-files/"
ARCHIVE = "dunnhumby_The-Complete-Journey.zip"
KEYS = {
    "product": "product_id",
    "hh_demographic": "household_key",
    "campaign_desc": "campaign",
    "campaign_table": "household_key campaign",
    "coupon": "campaign coupon_upc product_id",
    "coupon_redempt": "household_key campaign coupon_upc day",
    "transaction_data": "basket_id product_id",
    "causal_data": "product_id store_id week_no",
}
# Reference sets are limited to small domains. The large fact tables stream.
DOMAINS = {
    "product": ["product_id"],
    "hh_demographic": ["household_key"],
    "campaign_desc": ["campaign"],
    "campaign_table": ["household_key campaign"],
    "coupon": ["campaign coupon_upc"],
    "transaction_data": ["household_key", "store_id"],
}
MEASURES = "quantity sales_value retail_disc coupon_disc coupon_match_disc".split()
TIME = "day week_no start_day end_day trans_time date".split()
IDS = "household_key product_id store_id campaign".split()


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(path, archive):
    with path.open("rb") as f:
        result = dict(source=SOURCE, archive=path.name, bytes=path.stat().st_size,
                      sha256=digest(f), inspected_utc=datetime.now(timezone.utc).isoformat(),
                      members=[])
    for item in archive.infolist():
        if not item.is_dir():
            with archive.open(item) as f:
                result["members"].append(dict(name=item.filename, bytes=item.file_size,
                                              sha256=digest(f)))
    return result


def distribution(values):
    if not values:
        return {}
    points = np.array(sorted(values))
    counts = np.array([values[v] for v in points])
    ranks = np.ceil(counts.sum() * np.array([.01, .25, .5, .75, .99]))
    result = dict(zip(["p01", "p25", "median", "p75", "p99"],
                      points[counts.cumsum().searchsorted(ranks)].tolist()))
    result.update(min=float(points[0]), max=float(points[-1]),
                  negative=int(counts[points < 0].sum()), zero=values[0],
                  positive=int(counts[points > 0].sum()))
    return result


def index(frame, cols):
    return (pd.Index(frame[cols[0]]) if len(cols) == 1
            else pd.MultiIndex.from_frame(frame[cols]))


def audit_causal(chunks, refs):
    """Lossless packed sort for this large, narrow table. Encode actual strings."""
    fields = KEYS['causal_data'].split() + ['display', 'mailer']
    widths = [24, 20, 8, 6, 6]
    domains = {k: {} for k in fields}
    counts = {k: Counter() for k in fields}
    parts = []
    null_keys = 0
    for frame in chunks:
        headers = list(frame.columns)
        if [c.lower() for c in headers] != fields:
            raise ValueError("Unexpected causal schema")
        frame.columns = fields
        packed = np.zeros(len(frame), dtype='uint64')
        missing = np.zeros(len(frame), dtype=bool)
        for k, bits in zip(fields, widths):
            local, values = pd.factorize(frame[k])
            domain = domains[k]
            codes = np.array([domain.setdefault(x, len(domain)) for x in values], dtype='uint64')
            if len(domain) > 2**bits or (local < 0).any():
                raise ValueError("Encoding capacity exceeded")
            freq = np.bincount(local)
            counts[k].update(dict(zip(values, freq.tolist())))
            if bits > 6:
                missing |= np.array([not x.strip() for x in values], dtype=bool)[local]
            packed <<= bits
            packed |= codes[local]
        null_keys += int(missing.sum())
        parts.append(packed)
    rows = sum(map(len, parts))
    data = np.concatenate(parts)
    parts.clear()
    data.sort()
    exact = int(np.count_nonzero(data[1:] == data[:-1]))
    data >>= 12
    repeated = int(np.count_nonzero(data[1:] == data[:-1]))
    blank = {k: sum(n for x, n in v.items() if not x.strip()) for k, v in counts.items()}
    misses = {f"{parent}.{k}": sum(n for x, n in counts[k].items() if x.strip() and x not in domain)
              for (parent, k), domain in refs.items() if k in fields}
    weeks = Counter()
    invalid = 0
    for s, n in counts['week_no'].items():
        if s.strip():
            try:
                weeks[int(s)] += n
            except ValueError:
                invalid += n
    return dict(rows=rows, columns=len(fields), source_headers=headers, inferred=dict(
        product_id='identifier', store_id='identifier', week_no='numeric',
        display='code', mailer='code'), missing=blank, exact_duplicate_excess=exact,
        candidate_key=fields[:3], repeated_key_excess=repeated, incomplete_keys=null_keys,
        distinct={k: sum(bool(s.strip()) for s in domains[k]) for k in fields[:2]},
        missing_reference_rows=misses, code_counts={k: counts[k] for k in fields[-2:]},
        non_numeric={'week_no': invalid}, distributions={'week_no': distribution(weeks)})


def audit(table, chunks, scratch, refs):
    if table == 'causal_data':
        return audit_causal(chunks, refs)
    dictionaries = defaultdict(dict)
    parts = []
    rows = null_keys = 0
    blank, invalid, missing_ref = Counter(), Counter(), Counter()
    numeric, codes, unique = defaultdict(Counter), defaultdict(Counter), defaultdict(set)
    domains = {key: set() for key in DOMAINS.get(table, [])}
    discount_patterns = Counter()
    headers = None
    for df in chunks:
        if headers is None:
            headers = list(df.columns)
            names = [c.strip().lower() for c in headers]
            if len(set(names)) != len(names):
                raise ValueError("Ambiguous columns")
            absent_domains = [k for k in domains if not set(k.split()).issubset(names)]
            for key in absent_domains:
                del domains[key]
            keys = KEYS.get(table, "").split()
            if not set(keys).issubset(names):
                raise ValueError(f"Review candidate key for {table}")
        df.columns = names
        rows += len(df)
        for col, s in df.items():
            present = s[s.str.strip().ne("")]
            blank[col] += len(s) - len(present)
            if col in IDS:
                unique[col].update(present.unique())
            if col in ("display", "mailer"):
                codes[col].update(s.value_counts().to_dict())
            numbers = pd.to_numeric(present, errors="coerce")
            invalid[col] += int(numbers.isna().sum())
            if col in MEASURES + TIME:
                numeric[col].update(numbers.dropna().value_counts().to_dict())
        if table == "transaction_data" and set(MEASURES[2:]).issubset(names):
            signs = []
            for col in MEASURES[2:]:
                value = pd.to_numeric(df[col], errors="coerce")
                signs.append(np.select([value.lt(0), value.eq(0), value.gt(0)],
                                       ["-", "0", "+"], default="?"))
            pattern = pd.Series(signs[0]) + signs[1] + signs[2]
            discount_patterns.update(pattern.value_counts().to_dict())
        for key, target in domains.items():
            cols = key.split()
            target.update(index(df.loc[df[cols].ne("").all(axis=1)], cols).unique())
        for (parent, key), target in refs.items():
            cols = key.split()
            if not set(cols).issubset(names):
                continue
            valid = df[cols].ne("").all(axis=1)
            missing_ref[f"{parent}.{key}"] += int((~index(df.loc[valid], cols).isin(target)).sum())
        if keys:
            null_keys += int(df[keys].eq("").any(axis=1).sum())
        # Preserve lexical equality across chunks without materializing raw rows on disk.
        encoded = {}
        for col in names:
            loc, values = pd.factorize(df[col])
            d = dictionaries[col]
            if (loc < 0).any():
                raise ValueError("Unexpected parser null")
            encoded[col] = np.array([d.setdefault(v, len(d)) for v in values], dtype="uint32")[loc]
        parts.append(pd.DataFrame(encoded))
    dictionaries.clear()
    all_rows = pd.concat(parts, ignore_index=True)
    parts.clear()
    exact = int(all_rows.duplicated().sum())
    repeated = int(all_rows.duplicated(keys).sum()) if keys else None
    for key, target in domains.items():
        refs[table, key] = target
    kinds = {c: ("empty" if blank[c] == rows else "identifier" if c in IDS or
                 c in ("basket_id", "coupon_upc") else "text/mixed" if invalid[c]
                 else "numeric") for c in names}
    return dict(unavailable_domains=absent_domains, rows=rows, columns=len(names), source_headers=headers, inferred=kinds,
                discount_sign_patterns=discount_patterns, missing=blank, exact_duplicate_excess=exact, candidate_key=keys,
                repeated_key_excess=repeated if keys else None, incomplete_keys=null_keys,
                distinct={k: len(v) for k, v in unique.items()},
                missing_reference_rows=missing_ref, code_counts=codes,
                non_numeric={k: invalid[k] for k in numeric},
                distributions={k: distribution(v) for k, v in numeric.items()})


def profile(z, target, encoding):
    tables = {}
    for member in z.namelist():
        if member.lower().endswith(".csv") and not member.startswith("__MACOSX/"):
            table = Path(member).stem.lower()
            if table in tables:
                raise ValueError("Duplicate table filenames")
            tables[table] = member
    if not tables:
        raise ValueError("No CSV tables found. Inspect manifest.")
    refs, reports = {}, {}
    order = ["product", "hh_demographic", "campaign_desc", "transaction_data",
             "campaign_table", "coupon", "coupon_redempt", "causal_data"]
    for table in dict.fromkeys(order + list(tables)):
        if table not in tables:
            continue
        with z.open(tables[table]) as stream:
            with pd.read_csv(stream, encoding=encoding, dtype=str, na_filter=False,
                             chunksize=200000, skip_blank_lines=False) as chunks:
                reports[table] = audit(table, chunks, target, refs)
    hh = refs.get(("transaction_data", "household_key"), set())
    demo = refs.get(("hh_demographic", "household_key"), set())
    return dict(tables=reports, missing_expected=sorted(set(KEYS) - set(tables)),
                purchasing_households=len(hh), purchasing_households_with_demographics=len(hh & demo)
                if "hh_demographic" in tables else None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", action="store_true", help="After guide and terms review")
    parser.add_argument("--encoding", default="utf-8-sig")
    args = parser.parse_args()
    root = Path(os.environ["LOCALAPPDATA"]) / "RetailLens" / "data"
    target = root / "interim"
    path = root / "raw" / ARCHIVE
    with ZipFile(path) as z:
        manifest = inventory(path, z)
        output = target / "manifest.local.json"
        if output.exists() and json.loads(output.read_text())["sha256"] != manifest["sha256"]:
            raise ValueError("Archive changed. Review provenance before replacing manifest.")
        output.write_text(json.dumps(manifest, indent=2))
        if args.profile:
            if manifest["bytes"] != 134716463:
                raise ValueError("Publisher size changed. Requalify edition.")
            report = profile(z, target, args.encoding)
            report.update(sha256=manifest["sha256"], encoding=args.encoding)
            (target / "profile.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
