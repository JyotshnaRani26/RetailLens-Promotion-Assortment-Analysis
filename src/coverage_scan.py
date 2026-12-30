"""Read-only source qualification. No estimates or row-level exports."""
from pathlib import Path
from zipfile import ZipFile
import json
import os
import hashlib

import numpy as np
import pandas as pd

if __package__:
    from .profile_raw import ARCHIVE
else:
    from profile_raw import ARCHIVE


def windows(flags, covered=None):
    """Bits 1 purchase, 2 any discount, 4 display, 8 mailer, 16 support row."""
    seen = flags & 1 != 0
    if covered is None:
        covered = np.ones_like(flags, dtype=bool)
    support = flags & 12 != 0
    clean = seen & covered & (flags & 14 == 0)
    # Single-week support episodes only. Input has 12 leading and 4 trailing empty slots.
    pair, week = np.nonzero(seen & support)
    isolated = np.ones(len(pair), dtype=bool)
    full = isolated.copy()
    for offset in [-4, -3, -2, -1, 1, 2, 3, 4]:
        isolated &= covered[pair, week + offset] & ~support[pair, week + offset]
        full &= clean[pair, week + offset]
    history = sum(clean[pair, week - lag].astype('uint8') for lag in range(3, 13))
    before = sum(clean[pair, week - d].astype("uint8") for d in range(1, 5))
    after = sum(clean[pair, week + d].astype("uint8") for d in range(1, 5))
    count = lambda mask: np.bincount(pair[mask], minlength=len(flags))
    return dict(observed=seen.sum(1), covered=(seen & covered).sum(1), supported=(seen & support).sum(1),
                display=(seen & (flags & 4 != 0)).sum(1),
                mailer=(seen & (flags & 8 != 0)).sum(1),
                support_records=(seen & (flags & 16 != 0)).sum(1),
                clean_proxy=clean.sum(1), isolated=count(isolated),
                partial=count(isolated & (before >= 2) & (after >= 2) & (history >= 4)),
                eligible=count(isolated & full & (history >= 4)))


def qualify(z):
    files = {Path(n).stem: n for n in z.namelist() if n.endswith('.csv')}

    def read(name, **kw):
        with z.open(files[name]) as f:
            return pd.read_csv(f, keep_default_na=False, **kw)

    desc = read('campaign_desc').set_index('CAMPAIGN')
    members = read('campaign_table')
    offers = read('coupon')
    redeemed = read('coupon_redempt').join(desc, on='CAMPAIGN')
    products = read('product').set_index('PRODUCT_ID', verify_integrity=True)
    tx = read('transaction_data', dtype={c: 'int32' for c in
              ['household_key', 'PRODUCT_ID', 'STORE_ID', 'QUANTITY', 'WEEK_NO', 'DAY', 'TRANS_TIME']})
    hh = 'household_key'
    times = tx.TRANS_TIME
    stats = dict(
        baskets=tx.BASKET_ID.nunique(),
        inconsistent_baskets=(tx.groupby('BASKET_ID')[[hh, 'DAY', 'STORE_ID']].nunique() > 1).any(axis=1).sum(),
        invalid_clock=((times < 0) | (times >= 2400) | (times % 100 >= 60)).sum(),
        multi_week_days=(tx.groupby('DAY').WEEK_NO.nunique() > 1).sum(),
        days=tx.DAY.nunique(), weeks=tx.WEEK_NO.nunique(),
        campaign_types=desc.DESCRIPTION.value_counts().to_dict(),
        after_panel=(desc.END_DAY > tx.DAY.max()).sum(),
        week_map_exceptions=(tx.WEEK_NO != (tx.DAY-1)//7+1).sum(),
        zero_qty_positive_sales=((tx.QUANTITY == 0) & (tx.SALES_VALUE > 0)).sum(),
        coupon_upcs=offers.COUPON_UPC.nunique(),
        redeemed_upcs=redeemed.COUPON_UPC.nunique(),
        positive_retail_departments=tx.loc[tx.RETAIL_DISC > 0,'PRODUCT_ID'].map(products.DEPARTMENT).value_counts().to_dict(),
        reversed_dates=(desc.START_DAY > desc.END_DAY).sum(),
        mismatched_description=(members.DESCRIPTION != members.CAMPAIGN.map(desc.DESCRIPTION)).sum(),
        outside_window=(~redeemed.DAY.between(redeemed.START_DAY, redeemed.END_DAY)).sum(),
        offer_pairs=offers.groupby(['CAMPAIGN','COUPON_UPC']).ngroups,
        multiple_products=(offers.groupby(['CAMPAIGN','COUPON_UPC']).PRODUCT_ID.nunique() > 1).sum(),
        unlinked_offer_pairs=len(redeemed[['CAMPAIGN','COUPON_UPC']].drop_duplicates().merge(
            offers[['CAMPAIGN','COUPON_UPC']].drop_duplicates(), how='left', indicator=True).query("_merge == 'left_only'")),
        unmatched_products=(~tx.PRODUCT_ID.isin(products.index)).sum(),
        negative_proxy_with_retail_discount=(((tx.SALES_VALUE + tx.COUPON_DISC).round(2) < 0) & tx.RETAIL_DISC.ne(0)).sum(),
        positive_retail_with_negative_quantity=((tx.RETAIL_DISC>0) & (tx.QUANTITY<0)).sum(),
        day_min=tx.DAY.min(),day_max=tx.DAY.max(),
        start_week=tx.WEEK_NO.min(),end_week=tx.WEEK_NO.max(),
        negative_payment_proxy=((tx.SALES_VALUE + tx.COUPON_DISC).round(2) < 0).sum(),
        zero_sales_positive_quantity=((tx.SALES_VALUE == 0) & (tx.QUANTITY > 0)).sum(),
        quantity_over_100=(tx.QUANTITY > 100).sum(),
        high_quantity_departments=tx.loc[tx.QUANTITY > 100, 'PRODUCT_ID'].map(products.DEPARTMENT).value_counts().head().to_dict())
    category = ['DEPARTMENT','COMMODITY_DESC']
    cat = products.groupby(category).ngroup()
    labels = products[category].assign(code=cat).drop_duplicates().set_index('code')
    tx['code'] = tx.PRODUCT_ID.map(cat)
    assert not tx.code.isna().any()
    g = tx.groupby('code')
    summary = g.agg(lines=('PRODUCT_ID','size'), products=('PRODUCT_ID','nunique'),
                    households=(hh,'nunique'), stores=('STORE_ID','nunique'))
    repeats = tx.groupby(['code',hh]).BASKET_ID.nunique().gt(1)
    summary['repeat_buyers'] = repeats.groupby(level=0).sum()
    active = products.loc[tx.PRODUCT_ID.unique()].assign(code=cat)
    sub = active.groupby(['code','SUB_COMMODITY_DESC']).size()
    summary['multi_sku_subgroups'] = sub.ge(2).groupby(level=0).sum()
    packs = active[active.CURR_SIZE_OF_PRODUCT.str.strip().ne('')].groupby(
        ['code','SUB_COMMODITY_DESC','CURR_SIZE_OF_PRODUCT']).size()
    summary['same_size_groups'] = packs.ge(2).groupby(level=0).sum()
    del g, active
    factor = 1000000

    def pack(frame):
        assert frame.STORE_ID.between(0, factor-1).all()
        return frame.PRODUCT_ID.to_numpy('int64') * factor + frame.STORE_ID.to_numpy()

    pairs, idx = np.unique(pack(tx), return_inverse=True)
    assert tx.WEEK_NO.min() >= 1
    last = tx.WEEK_NO.max()
    flags = np.zeros((len(pairs), int(last)+17), dtype='uint8')
    disc = tx[['RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC']].ne(0).any(axis=1)
    np.bitwise_or.at(flags, (idx, tx.WEEK_NO.to_numpy()+12), 1 + 2*disc.to_numpy('uint8'))
    del tx, idx, disc
    lookup = pd.Index(pairs)
    stats['support_without_mechanism'] = 0
    scope = np.zeros((int((pairs % factor).max())+1, flags.shape[1]), dtype=bool)
    with z.open(files['causal_data']) as f:
        for part in pd.read_csv(f, chunksize=250000, dtype={'display':str,'mailer':str}, keep_default_na=False):
            pos = lookup.get_indexer(pack(part))
            wk = part.WEEK_NO.to_numpy()
            scope[part.STORE_ID.to_numpy(), wk+12] = True
            bits = (4*part.display.ne('0').to_numpy('uint8') +
                    8*part.mailer.ne('0').to_numpy('uint8'))
            stats['support_without_mechanism'] += (bits == 0).sum()
            valid = (pos >= 0) & (wk >= 1) & (wk <= last+4)
            np.bitwise_or.at(flags, (pos[valid], wk[valid]+12), 16+bits[valid])
    stats['store_weeks_in_scope'] = int(scope.sum())
    blocks = [pd.DataFrame(windows(flags[i:i+25000], scope[pairs[i:i+25000]%factor])) for i in range(0,len(pairs),25000)]
    by_pair = pd.concat(blocks, ignore_index=True)
    by_pair['code'] = cat.loc[pairs//factor].to_numpy()
    qualified = by_pair[by_pair.eligible.gt(0)].copy()
    qualified['sku'] = pairs[qualified.index]//factor
    qualified['store'] = pairs[qualified.index]%factor
    partial = by_pair[by_pair.partial.gt(0)].copy()
    partial['sku'] = pairs[partial.index]//factor
    partial['store'] = pairs[partial.index]%factor
    summary['partial_sku'] = partial.groupby('code').sku.nunique()
    summary['partial_stores'] = partial.groupby('code').store.nunique()
    summary['partial_max_sku'] = partial.groupby(['code','sku']).partial.sum().groupby(level=0).max()
    coverage = qualified.groupby('code').agg(eligible_products=('sku','nunique'),
                                             eligible_stores=('store','nunique'))
    coverage['max_per_product'] = qualified.groupby(['code','sku']).eligible.sum().groupby(level=0).max()
    coverage['max_per_store'] = qualified.groupby(['code','store']).eligible.sum().groupby(level=0).max()
    stats['overall'] = by_pair.drop(columns='code').sum().to_dict()
    summary = summary.join(by_pair.groupby('code').sum()).join(coverage).fillna(0).astype(int)
    return dict(diagnostics=stats, categories=summary.join(labels).sort_values(
        'eligible', ascending=False).to_dict('records'))


if __name__ == '__main__':
    root = Path(os.environ['LOCALAPPDATA']) / 'RetailLens' / 'data'
    archive = root / 'raw' / ARCHIVE
    with archive.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    if sha != '5e0a3d72fe8562fe0ab995f70fb58b74359e8ec4bbccd1521e2b137da0558f9a':
        raise ValueError('Unexpected archive revision')
    with ZipFile(archive) as z:
        report = qualify(z)
    report['sha256'] = sha
    (root / 'interim' / 'coverage.local.json').write_text(json.dumps(report, default=int, indent=2))
