"""One-shot staging receiver and parameterized commerce importer for EC2.

The forced SSH receiver can stage an encrypted file only. Applying it requires
the original operator's connection, and never deletes source/target records.
"""
import argparse
import gzip
import hashlib
import io
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SOURCE = 'f548448f-d9cd-441f-a31a-cbe452216e1e'
DEPLOY = Path('/home/ubuntu/rocsur/deployment/ec2')
PRIVATE = Path('/home/ubuntu/rocsur-private/migration')
COLUMNS = {
    'products': ['id', 'slug', 'name', 'brand', 'category', 'price', 'original_price', 'stock', 'position', 'payload'],
    'orders': ['id', 'order_number', 'customer', 'items', 'subtotal', 'shipping', 'total', 'payment_method', 'status', 'created_at'],
    'reviews': ['id', 'product_id', 'author', 'rating', 'title', 'body', 'verified', 'created_at'],
    'storefront_settings': ['setting_key', 'payload', 'updated_at'],
}
JSON_FIELDS = {'payload', 'customer', 'items'}


def decode(body):
    if len(body) > 16*1024*1024:
        raise ValueError('Compressed transfer exceeds 16 MiB')
    with gzip.GzipFile(fileobj=io.BytesIO(body)) as archive:
        raw = archive.read(64*1024*1024+1)
    if len(raw) > 64*1024*1024:
        raise ValueError('Uncompressed transfer exceeds 64 MiB')
    data = json.loads(raw)
    if data.get('schema') != 1 or data.get('source_service') != SOURCE or set(data.get('tables', {})) != set(COLUMNS):
        raise ValueError('Unexpected migration schema/source/tables')
    for table, columns in COLUMNS.items():
        rows = data['tables'][table]
        if not isinstance(rows, list) or len(rows) > 100000:
            raise ValueError('Unexpected table row count')
        if any(not isinstance(row, dict) or set(row) != set(columns) for row in rows):
            raise ValueError('Unexpected columns in '+table)
        primary = 'setting_key' if table == 'storefront_settings' else 'id'
        if any(not isinstance(row[primary], str) or not row[primary] for row in rows) or len({row[primary] for row in rows}) != len(rows):
            raise ValueError('Invalid/duplicate primary keys in '+table)
    for row in data['tables']['products']:
        if type(row['price']) is not int or type(row['stock']) is not int or row['price'] < 0 or row['stock'] < 0:
            raise ValueError('Invalid price/stock')
    return data


def canonical(row):
    row = dict(row)
    for field in JSON_FIELDS & row.keys():
        if isinstance(row[field], str):
            row[field] = json.loads(row[field])
    return json.dumps(row, ensure_ascii=False, sort_keys=True, default=str)


def receive(session):
    signal.alarm(90)
    body = sys.stdin.buffer.read(16*1024*1024+1)
    data = decode(body)
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    PRIVATE.chmod(0o700)
    key = Path('/home/ubuntu/rocsur-backups/.backup-key').read_bytes()
    nonce = os.urandom(12)
    encrypted = nonce+AESGCM(key).encrypt(nonce, body, session.encode())
    target = PRIVATE/(session+'.gz.enc')
    with target.open('xb') as file:
        file.write(encrypted)
    target.chmod(0o600)
    print(json.dumps({'stored': True, 'sha256': hashlib.sha256(body).hexdigest(), 'rows': {table: len(rows) for table, rows in data['tables'].items()}}))


def apply(body):
    if os.environ.get('MYSQL_HOST') != 'mysql':
        raise SystemExit('Importer is restricted to the isolated EC2 Compose database.')
    from db import connect
    data = decode(body)
    with connect() as database, database.cursor() as cursor:
        for table, columns in COLUMNS.items():
            primary = 'setting_key' if table == 'storefront_settings' else 'id'
            rows = data['tables'][table]
            cursor.execute('SELECT `'+primary+'` FROM `'+table+'`')
            existing = {row[primary] for row in cursor.fetchall()}
            incoming = {row[primary] for row in rows}
            if existing-incoming:
                raise RuntimeError('Target-only records require manual reconciliation: '+table)
            quoted = ','.join('`'+column+'`' for column in columns)
            update = ','.join('`'+column+'`=VALUES(`'+column+'`)' for column in columns if column != primary)
            sql = 'INSERT INTO `'+table+'` ('+quoted+') VALUES ('+','.join(['%s']*len(columns))+') ON DUPLICATE KEY UPDATE '+update
            if rows:
                cursor.executemany(sql, [tuple(json.dumps(row[column], ensure_ascii=False) if column in JSON_FIELDS and not isinstance(row[column], str) else row[column] for column in columns) for row in rows])
            cursor.execute('SELECT * FROM `'+table+'`')
            actual = {row[primary]: canonical(row) for row in cursor.fetchall()}
            expected = {row[primary]: canonical(row) for row in rows}
            if actual != expected:
                raise RuntimeError('Post-import comparison failed for '+table)
        database.commit()
    print(json.dumps({'import': 'verified', 'rows': {table: len(rows) for table, rows in data['tables'].items()}}))


def apply_server(session):
    path = PRIVATE/(session+'.gz.enc')
    encrypted = path.read_bytes()
    key = Path('/home/ubuntu/rocsur-backups/.backup-key').read_bytes()
    body = AESGCM(key).decrypt(encrypted[:12], encrypted[12:], session.encode())
    decode(body)
    command = ['sudo', 'docker', 'compose', 'run', '--rm', '--no-deps', '-T', '-e', 'PYTHONPATH=/app',
               '-v', str(DEPLOY/'import_from_railway.py')+':/tmp/rocsur-import.py:ro', 'app', 'python', '/tmp/rocsur-import.py', '--apply']
    subprocess.run(command, cwd=DEPLOY, input=body, check=True, timeout=180)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--session')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--receive', action='store_true')
    group.add_argument('--apply', action='store_true')
    group.add_argument('--apply-server', action='store_true')
    args = parser.parse_args()
    if args.apply:
        apply(sys.stdin.buffer.read(16*1024*1024+1))
    else:
        if not re.fullmatch('[a-f0-9]{32}', args.session or ''):
            raise SystemExit('Invalid migration session')
        receive(args.session) if args.receive else apply_server(args.session)
