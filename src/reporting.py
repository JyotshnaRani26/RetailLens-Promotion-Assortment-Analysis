"""Read-only reporting connection, private aggregate exports and offline charts."""
import hashlib
import io
import json
import os
from pathlib import Path
from decimal import Decimal
from html import escape

import pandas as pd
import numpy as np
import psycopg

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ['LOCALAPPDATA'])/'RetailLens'/'data'
OUT = DATA/'processed'
PIN = json.loads((ROOT/'docs/dataset_manifest.json').read_text())['sha256']


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def normalize(x):
    if isinstance(x, np.generic):
        return x.item()
    raise TypeError(type(x))


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def verify_service(c):
    report = read_json(DATA/'interim/service.local.json')
    check(report['verified_rerun'] and report['archive']==PIN and
          len(report['relations'])==29 and sum(report['raw'].values())==39609514, 'service report')
    check(report['model']==hashlib.sha256((ROOT/'sql/model.sql').read_text().encode()).hexdigest(),'model')
    check(c.execute("""select current_database(),current_user,current_setting('transaction_read_only'),
        has_schema_privilege('analytics','create'),has_table_privilege('analytics.sales','select'),
        has_table_privilege('raw.transaction_data','select')""").fetchone() ==
        ('retaillens','retaillens_app','on',False,True,False), 'identity')
    inventory = c.execute("""SELECT nspname,relname,relkind FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE nspname IN ('raw','staging','analytics') AND relkind IN ('r','v','m','p') ORDER BY 1,2""").fetchall()
    check([list(row) for row in inventory]==report['relations'],'inventory')
    actual = c.execute('SELECT count(*),sum(receipts),sum(units) FROM analytics.sales').fetchone()
    check(list(actual) == [Decimal(report['controls'][k]) for k in ('lines','receipts','units')], 'service totals')
    return report


def connect():
    c = psycopg.connect(host='127.0.0.1',port=5432,dbname='retaillens',user='retaillens_app',
                        options='-c default_transaction_read_only=on -c search_path=pg_catalog,analytics')
    return c


def query(c, statement, **kwargs):
    # Server COPY avoids building Python tuples for every row.
    with c.cursor() as cur, io.BytesIO() as buf:
        with cur.copy('COPY ('+statement.strip().rstrip(';')+') TO STDOUT WITH CSV HEADER') as cp:
            for data in cp:
                buf.write(data)
        buf.seek(0)
        return pd.read_csv(buf, keep_default_na=False, **kwargs)


def queries(filename):
    chunks = (ROOT/'sql'/filename).read_text().split('-- @')[1:]
    return dict(chunk.strip().split('\n',1) for chunk in chunks)


def begin(phase):
    d=OUT/f'phase{phase}'
    d.mkdir(parents=True,exist_ok=True)
    if phase>3:
        previous=OUT/f'phase{phase-1}'
        info=read_json(previous/'verified.json')
        check(info['source']==PIN and all(digest(previous/k)==v for k,v in info['files'].items()),'upstream outputs')
    return d


def finish(d, stats, files):
    check(len(files)==len(set(files)), 'duplicate output')
    result = dict(source=PIN, summary=stats, files={k:digest(d/k) for k in sorted(files)})
    (d/'verified.json').write_text(json.dumps(result,default=normalize,allow_nan=False,indent=2))


def bars(path, title, subtitle, rows):
    # Signed bars share a true zero. Values remain visible without color.
    scale=max([abs(v) for _,v in rows]+[0.001])
    zero=530 if min(v for _,v in rows)<0 else 245
    width=300 if zero==530 else 540
    height=125+40*len(rows)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" role="img"><title>{escape(title)}</title>',
         '<rect width="100%" height="100%" fill="#0B1220"/><g font-family="Segoe UI, sans-serif" fill="#F1F5F9">',
         f'<text x="28" y="38" font-size="24">{escape(title)}</text>',
         f'<text x="28" y="68" fill="#94A3B8" font-size="15">{escape(subtitle)}</text>',
         f'<path stroke="#94A3B8" d="M{zero} 90V{height-22}"/>']
    for i,(label,v) in enumerate(rows):
        y=100+i*40
        dx=v/scale*width
        color='#E57373' if v<0 else '#54D6C7'
        svg.append(f'<text x="28" y="{y+15}">{escape(str(label))}</text><rect x="{zero+min(dx,0)}" y="{y}" width="{abs(dx)}" height="18" fill="{color}"/><text x="925" text-anchor="end" y="{y+15}">{v:,.2f}</text>')
    path.write_text(''.join(svg)+'</g></svg>',encoding='utf-8')


if __name__=='__main__':
    with connect() as c:
        status=verify_service(c)
        check(digest(DATA/'raw'/read_json(ROOT/'docs/dataset_manifest.json')['archive'])==PIN,'post-load source')
        print('Reporting identity, inventory, exact sales, source digest and rerun verified')
        print(status['seconds'], status['plans'])
