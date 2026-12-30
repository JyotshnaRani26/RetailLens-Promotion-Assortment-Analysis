"""Disposable PostgreSQL 19 integration check, isolated from the Windows service."""
import logging
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile

import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.source_controls import PRIVATE, ROOT

BIN = Path(r'C:\Program Files\PostgreSQL\19\bin')


def provision(c, body, role, password):
    before, after = body.split('\\password '+role)
    c.execute(before)
    verifier = c.pgconn.encrypt_password(password.encode(), role.encode(), b'scram-sha-256')
    c.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(role),sql.Literal(verifier.decode())))
    c.execute(after)


def run():
    with tempfile.TemporaryDirectory(dir=PRIVATE/'interim',prefix='pgtest-') as td:
        base = Path(td)
        data = base/'cluster'
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            port = s.getsockname()[1]
        admin, loader, app = (secrets.token_urlsafe(36) for _ in range(3))
        pw = base/'initial'
        pw.write_text(admin+'\n')
        try:
            subprocess.run([BIN/'initdb.exe','-D',data,'-U','postgres','-A','scram-sha-256',
                            '--pwfile='+str(pw),'--encoding=UTF8','--locale=C'],check=True,
                           stdout=subprocess.DEVNULL)
        finally:
            pw.unlink(missing_ok=True)
        args=[BIN/'pg_ctl.exe','-D',data,'-w']
        options = (f'-p {port} -h 127.0.0.1 -c shared_buffers=128MB -c max_wal_size=2048MB '
                   '-c log_min_error_statement=panic -c log_error_verbosity=terse')
        subprocess.run(args+['-l',base/'postgres.log','-o',options,'start'],check=True)
        try:
            def connect(user, password, database='retaillens'):
                return psycopg.connect(host='127.0.0.1',port=port,user=user,password=password,
                                       dbname=database,autocommit=True,connect_timeout=5)
            bootstrap = (ROOT/'sql/bootstrap.sql').read_text().split('\\connect retaillens')
            with connect('postgres',admin,'postgres') as c:
                intro, create = bootstrap[0].split('CREATE DATABASE')
                c.execute(intro.replace('\\set ON_ERROR_STOP on',''))
                c.execute('CREATE DATABASE'+create)
            with connect('postgres',admin) as c:
                provision(c,bootstrap[1],'retaillens_app',app)
                provision(c,(ROOT/'sql/loader.sql').read_text().replace('\\set ON_ERROR_STOP on',''),
                          'retaillens_loader',loader)
            from src.pipeline import execute
            with connect('retaillens_loader',loader) as c:
                execute(c,'integration')
            with connect('retaillens_app',app) as c:
                c.execute('SELECT receipts FROM analytics.sales LIMIT 0')
                try:
                    c.execute('SELECT * FROM raw.transaction_data LIMIT 0')
                except psycopg.errors.InsufficientPrivilege:
                    print('Reporting SELECT granted on analytics, raw access denied')
                else:
                    raise RuntimeError('raw access')
        finally:
            subprocess.run(args+['stop','-m','fast'],check=True)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s')
    try:
        run()
    except Exception as e:
        print('Integration failed',type(e).__name__,getattr(e,'sqlstate',None))
        import traceback
        for frame in traceback.extract_tb(e.__traceback__):
            print(Path(frame.filename).name,frame.lineno)
        sys.exit(1)
