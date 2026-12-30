"""Transactional, single-edition load. Only aggregate counters leave PostgreSQL."""
import csv
import hashlib
import json
import logging
from pathlib import Path
from zipfile import ZipFile
from datetime import datetime, timezone
from decimal import Decimal
import sys
import time

import psycopg
from psycopg import sql

if __package__:
    from .source_controls import PRIVATE, ROOT, PIN
else:
    from source_controls import PRIVATE, ROOT, PIN

COUNTS = dict(product=92353, hh_demographic=801, campaign_desc=30, campaign_table=7208,
              coupon=124548, coupon_redempt=2318, transaction_data=2595732, causal_data=36786524)
LOG = logging.getLogger("pipeline")


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def check_input(z, manifest):
    inventory = {m['name']: m for m in manifest['members']}
    entries = [m.filename for m in z.infolist() if not m.is_dir()]
    require(len(inventory) == len(entries) == len(manifest['members']) == 9 and set(entries) == set(inventory), 'members')
    result = {}
    for name, item in inventory.items():
        with z.open(name) as stream:
            require(hashlib.file_digest(stream,'sha256').hexdigest()==item['sha256']
                    and z.getinfo(name).file_size == item['bytes'], 'member digest')
        if name.endswith('.csv'):
            result[Path(name).stem] = name
    require(set(result) == set(COUNTS), 'table inventory')
    return result


def copy_source(conn, z, files):
    for name, member in files.items():
        with z.open(member) as stream:
            fields = next(csv.reader([stream.readline().decode('utf-8-sig')]))
            cols = sql.SQL(',').join(map(sql.Identifier, [s.lower() for s in fields]))
            types = sql.SQL(',').join(sql.Identifier(s.lower()) + sql.SQL(' text COLLATE "C" NOT NULL')
                                      for s in fields)
            table = sql.Identifier('raw', name)
            conn.execute(sql.SQL('CREATE TABLE {} (source_row bigint GENERATED ALWAYS AS IDENTITY, {})')
                         .format(table, types))
            # All fields are text, including empty strings and unusual numeric literals.
            cmd = sql.SQL('COPY {} ({}) FROM STDIN WITH (FORMAT csv, FORCE_NOT_NULL ({}))').format(table,cols,cols)
            LOG.info('COPY %s', name)
            with conn.cursor() as cur:
                with cur.copy(cmd) as cp:
                    while block := stream.read(1024*1024):
                        cp.write(block)
                require(cur.rowcount == COUNTS[name], 'COPY count '+name)
            conn.execute(sql.SQL('ANALYZE {}').format(table))
            LOG.info('loaded %s %d',name,COUNTS[name])


def access(conn):
    row = conn.execute("""
        SELECT current_database(),current_user, NOT EXISTS (
          SELECT FROM pg_roles r WHERE rolname IN ('retaillens_app','retaillens_loader')
          AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls
               OR has_database_privilege(oid,current_database(),'CREATE,TEMP')
               OR EXISTS (SELECT FROM pg_auth_members WHERE member=r.oid))),
          (SELECT count(*) FROM pg_namespace WHERE nspname IN ('raw','staging','analytics')
           AND has_schema_privilege('retaillens_app',oid,'USAGE')
           AND NOT has_schema_privilege('retaillens_app',oid,'CREATE')
           AND has_schema_privilege(current_user,oid,'CREATE')
           AND has_schema_privilege(current_user,oid,'USAGE'))
    """).fetchone()
    require(row == ('retaillens','retaillens_loader',True,3), 'unexpected role grants')


def model(conn):
    script = (ROOT/'sql/model.sql').read_text(encoding='utf-8')
    for part in script.split(';'):
        if not part.strip():
            continue
        LOG.info('%s',next(x for x in part.splitlines() if x and not x.startswith('--'))[:65])
        conn.execute(part)
    for table in ('store_week','observed_support','product','household','purchase','eligibility'):
        conn.execute(sql.SQL('ANALYZE {}').format(sql.Identifier('analytics',table)))


def inventory(conn):
    return conn.execute("""
        SELECT nspname,relname,relkind FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE nspname IN ('raw','staging','analytics') AND relkind IN ('r','v','m','p')
        ORDER BY 1,2
    """).fetchall()


def build(conn):
    manifest = json.loads((ROOT/'docs/dataset_manifest.json').read_text())
    path = PRIVATE/'raw'/manifest['archive']
    with path.open('rb') as source:
        require(path.stat().st_size == manifest['bytes'] and
                hashlib.file_digest(source,'sha256').hexdigest() == manifest['sha256'] == PIN,'archive digest')
        with ZipFile(source) as z:
            files = check_input(z,manifest)
            with conn.transaction():
                conn.execute("SET LOCAL search_path=pg_catalog")
                conn.execute("SET LOCAL work_mem='48MB'")
                conn.execute("SET LOCAL maintenance_work_mem='128MB'")
                conn.execute("SET LOCAL max_parallel_workers_per_gather=1")
                require(conn.execute('SELECT pg_try_advisory_xact_lock(84392301)').fetchone()[0], 'load active')
                access(conn)
                existing = inventory(conn)
                if not existing:
                    copy_source(conn,z,files)
                    model(conn)
                    conn.execute("""CREATE TABLE staging.batch (
                        archive_sha256 text PRIMARY KEY, model_sha256 text NOT NULL,
                        loaded_at timestamptz NOT NULL DEFAULT clock_timestamp())""")
                    conn.execute('INSERT INTO staging.batch(archive_sha256,model_sha256) VALUES (%s,%s)',
                                 (PIN,model_hash()))
                else:
                    require(('staging','batch','r') in existing, 'unmanaged database')
                    require(conn.execute('SELECT archive_sha256,model_sha256 FROM staging.batch').fetchall()
                            == [(PIN,model_hash())], 'source or model changed, review migration')
                    LOG.info('matching batch found, validating without reload')
                result = validate(conn)
                result['relations'] = inventory(conn)
                return result


def model_hash():
    return hashlib.sha256((ROOT/'sql/model.sql').read_text(encoding='utf-8').encode()).hexdigest()

def validate(c):
    def one(query):
        return c.execute(query).fetchone()

    counts = {}
    for name, expected in COUNTS.items():
        rows = one(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier('raw',name)))[0]
        require(rows == expected, name)
        counts[name] = rows
    require(sum(counts.values()) == 39609514, 'all raw counts')
    LOG.info('raw counts %s',counts)
    expected = json.loads((ROOT/'tests/source_totals.json').read_text())
    columns = ['lines','units','receipts','retail','coupon','matching','negative','shortfall',
               'negative_zero_sales','negative_zero_units','negative_no_match','both_zero']
    for table in ('staging.purchase','analytics.purchase','analytics.sales'):
        values = one(f"""
          SELECT count(*),sum(units),sum(receipts),sum(retail_discount),sum(manufacturer_discount),
            sum(match_discount),count(*) FILTER(WHERE payment_candidate<0),
            -sum(payment_candidate) FILTER(WHERE payment_candidate<0),
            count(*) FILTER(WHERE payment_candidate<0 AND zero_sales),
            count(*) FILTER(WHERE payment_candidate<0 AND zero_units),
            count(*) FILTER(WHERE payment_candidate<0 AND match_discount=0),
            count(*) FILTER(WHERE payment_candidate<0 AND zero_sales AND zero_units)
          FROM {table}""")
        for key,value in zip(columns,values):
            require(value == Decimal(expected[key]),table+' '+key)
        LOG.info('exact controls passed %s',table)
    diagnostics = {}
    checks = {
      'calendar and signs': """SELECT count(*) FILTER(WHERE calendar_mismatch OR p.week_no<>d.week_no),
        count(*) FILTER(WHERE unexpected_retail_sign),count(*) FILTER(WHERE zero_sales),
        count(*) FILTER(WHERE zero_units),count(*) FILTER(WHERE manufacturer_discount>0 OR match_discount>0),
        count(*) FILTER(WHERE manufacturer_discount<0),count(*) FILTER(WHERE match_discount<0),
        count(*) FILTER(WHERE retail_discount<0),
        count(*) FILTER(WHERE greatest(scale(receipts),scale(retail_discount),scale(manufacturer_discount),
            scale(match_discount))>2), count(*) FILTER(WHERE zero_units<>(receipts_per_unit IS NULL))
        FROM analytics.purchase p JOIN analytics.calendar d USING(day)""",
      'baskets': 'SELECT count(*),count(DISTINCT basket_id),count(*) FILTER(WHERE candidate_total<0) FROM analytics.basket',
      'coupons': 'SELECT count(*),sum(source_count),sum(source_count-1) FROM analytics.eligibility',
      'households': 'SELECT count(*),count(*) FILTER(WHERE has_demographics) FROM analytics.household',
      'product': 'SELECT count(*),count(*) FILTER(WHERE missing_size) FROM analytics.product',
      'dimensions': """SELECT (SELECT count(*) FROM analytics.store),(SELECT count(*) FROM analytics.offer),
        (SELECT count(*) FROM analytics.membership),(SELECT count(*) FROM analytics.campaign),
        (SELECT count(*) FROM analytics.redemption),(SELECT count(*) FROM analytics.calendar)""",
      'redemption dates': """SELECT count(*) FROM analytics.redemption JOIN analytics.campaign USING(campaign)
        WHERE day NOT BETWEEN start_day AND end_day""",
      'scope': 'SELECT count(*),sum(placements),count(DISTINCT store_id) FROM analytics.store_week',
      'support': """SELECT count(*),count(*) FILTER(WHERE on_display),count(*) FILTER(WHERE in_mailer),
        count(*) FILTER(WHERE on_display AND in_mailer) FROM analytics.observed_support""",
      'merchandise keys': """SELECT count(*),sum(placements-1) FROM analytics.merchandising""",
      'merchandise product references': """SELECT count(*) FROM
        (SELECT DISTINCT product_id FROM raw.causal_data) m LEFT JOIN analytics.product p USING(product_id)
         WHERE p.product_id IS NULL""",
      'joined grain': """SELECT count(*),count(*) FILTER(WHERE NOT h.has_demographics),
        count(*) FILTER(WHERE p.focus_category),count(*) FILTER(WHERE NOT covered AND recorded_support IS NOT NULL),
        count(*) FILTER(WHERE supported_receipts<>CASE WHEN recorded_support THEN s.receipts ELSE 0 END)
        FROM analytics.sales s JOIN analytics.household h USING(household_key)
        JOIN analytics.product p USING(product_id) JOIN analytics.store USING(store_id)
        JOIN analytics.calendar USING(day)""",
      'app privileges': """SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE nspname IN ('raw','staging','analytics') AND relkind IN ('r','v') AND
        (has_table_privilege('retaillens_app',c.oid,'INSERT,UPDATE,DELETE,TRUNCATE')
        OR has_table_privilege('retaillens_app',c.oid,'SELECT')<>(nspname='analytics'))""",
    }
    for label,query in checks.items():
        actual=one(query)
        require(all(v is not None and int(v)==v for v in actual),label)
        diagnostics[label]=actual
        LOG.info('%s %s',label,diagnostics[label])
    # Pin the complete edition-specific diagnostic vector without distributing the counts.
    canonical=json.dumps({k:list(map(int,v)) for k,v in diagnostics.items()},sort_keys=True,separators=(',',':')).encode()
    require(hashlib.sha256(canonical).hexdigest() ==
            "7b347854fcb7abf4ec163f4167c5e33526a165c046beed8305b622006a699742", "edition diagnostics mismatch, inspect private load log")
    return dict(raw=counts, controls=expected,checks=diagnostics,archive=PIN,model=model_hash())


def execute(c, mode='service'):
    start = time.monotonic()
    try:
        first = build(c)
    except Exception as exc:
        # Keep only stage and database error codes. COPY context can contain source rows.
        audit = dict(utc=datetime.now(timezone.utc).isoformat(), mode=mode, status='batch rejected',
                     error=type(exc).__name__, sqlstate=getattr(exc, 'sqlstate', None))
        with (PRIVATE/'interim'/'rejections.local.jsonl').open('a', encoding='utf-8') as log:
            log.write(json.dumps(audit)+'\n')
        raise
    LOG.info('First transaction committed, checking idempotence')
    require(build(c)==first,'rerun')
    plans = {}
    for name,query in {
        'category':"""SELECT department,commodity,sum(receipts) FROM analytics.sales
           JOIN analytics.product USING(product_id) WHERE focus_category GROUP BY 1,2""",
        'history':"""SELECT day,units FROM analytics.purchase
            WHERE household_key=(SELECT min(household_key) FROM analytics.household) ORDER BY day""",
        'support':"""SELECT recorded_support,sum(receipts) FROM analytics.sales GROUP BY 1"""
    }.items():
        plan = c.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+query).fetchone()[0][0]
        def nodes(p):
            yield p['Node Type']
            for child in p.get('Plans',[]):
                yield from nodes(child)
        plans[name] = dict(ms=plan['Execution Time'],nodes=list(nodes(plan['Plan'])))
        LOG.info('%s %s',name,plans[name])
    first.update(plans=plans,mode=mode,verified_rerun=True,rejected_rows=0,seconds=round(time.monotonic()-start,2))
    (PRIVATE/'interim'/f'{mode}.local.json').write_text(json.dumps(first,default=str,indent=2))
    LOG.info('Verified rerun and plans')


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s')
    try:
        with psycopg.connect(host='127.0.0.1',port=5432,dbname='retaillens',
                             user='retaillens_loader',connect_timeout=5,autocommit=True) as connection:
            execute(connection)
    except Exception as error:
        LOG.error('Failed %s, SQLSTATE %s',type(error).__name__,getattr(error,'sqlstate',None))
        sys.exit(1)
