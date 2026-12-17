"""Temporary read-only source exporter. Business data goes directly to EC2 SSH.

Run inside the existing Railway backend, never on the desktop. Its private SSH
key stays in that container. EC2 accepts only a forced staging receiver.
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

SOURCE = 'f548448f-d9cd-441f-a31a-cbe452216e1e'
DATABASE_SERVICE = '5c722a8c-34b2-49d8-a7e4-3281bb2ba5e5'


def snapshot_from_mysql_console():
    # The database container has a working console even when the app console
    # cannot connect. mysql keeps all SELECTs in one consistent read-only session.
    from import_from_railway import COLUMNS
    statements = ['SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ',
                  'START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY']
    for table, columns in COLUMNS.items():
        pairs = ','.join("'"+column+"',`"+column+'`' for column in columns)
        statements.append("SELECT JSON_OBJECT('table','"+table+"','row',JSON_OBJECT("+pairs+")) FROM `"+table+'`')
    statements.append('ROLLBACK')
    environment = dict(os.environ)
    environment['MYSQL_PWD'] = environment['MYSQL_ROOT_PASSWORD']
    result = subprocess.run(['mysql', '-uroot', '--database=rocsur', '--batch', '--raw',
                             '--skip-column-names', '--default-character-set=utf8mb4',
                             '--execute', ';'.join(statements)], env=environment,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
    if result.returncode:
        raise RuntimeError('Read-only source snapshot failed; no customer data printed.')
    tables = {table: [] for table in COLUMNS}
    for line in result.stdout.splitlines():
        row = json.loads(line)
        tables[row['table']].append(row['row'])
    return tables


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'export', 'cleanup'])
    parser.add_argument('--directory')
    parser.add_argument('--host')
    parser.add_argument('--port', type=int, choices=[22, 80], default=22)
    parser.add_argument('--host-key')
    args = parser.parse_args()
    service = os.environ.get('RAILWAY_SERVICE_ID')
    if service not in {SOURCE, DATABASE_SERVICE}:
        raise SystemExit('Run only inside the existing ROCSUR Railway services.')
    os.umask(0o077)
    if args.action == 'prepare':
        directory = Path(tempfile.mkdtemp(prefix='rocsur-migration-', dir='/tmp'))
        session = uuid.uuid4().hex
        private = Ed25519PrivateKey.generate()
        (directory/'client.key').write_bytes(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH, serialization.NoEncryption()))
        public = private.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
        (directory/'client.pub').write_bytes(public+b' rocsur-migration-'+session.encode()+b'\n')
        (directory/'session').write_text(session)
        (directory/'.rocsur-migration').write_text(SOURCE)
        print(json.dumps({'directory': str(directory), 'session': session, 'public_key_file': str(directory/'client.pub')}))
        return
    directory = Path(args.directory or '').resolve()
    if directory.parent != Path('/tmp') or not directory.name.startswith('rocsur-migration-') or (directory/'.rocsur-migration').read_text() != SOURCE:
        raise SystemExit('Refusing an unrecognized temporary directory.')
    if args.action == 'cleanup':
        shutil.rmtree(directory)
        print('Removed only the temporary source key and dependencies. Production data unchanged.')
        return
    if not args.host_key or not args.host:
        raise SystemExit('The current EC2 address and explicitly pinned SSH host key are required.')
    libraries = directory/'libraries'
    if not (libraries/'paramiko').exists():
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-cache-dir', '--target', str(libraries), 'paramiko==5.1.0'], check=True, stdout=subprocess.DEVNULL)
    sys.path.insert(0, str(libraries))
    import paramiko
    if service == DATABASE_SERVICE:
        tables = snapshot_from_mysql_console()
    else:
        sys.path.insert(0, '/app')
        from db import connect
        tables = {}
        with connect() as database, database.cursor() as cursor:
            cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            for table in ['products', 'orders', 'reviews', 'storefront_settings']:
                cursor.execute('SELECT * FROM `'+table+'`')
                tables[table] = cursor.fetchall()
            database.rollback()
    payload = {'schema': 1, 'source_service': SOURCE, 'tables': tables}
    body = gzip.compress(json.dumps(payload, ensure_ascii=False, default=str).encode())
    client = paramiko.SSHClient()
    host_identity = args.host if args.port == 22 else '['+args.host+']:'+str(args.port)
    client.get_host_keys().add(host_identity, 'ssh-ed25519', paramiko.Ed25519Key(data=base64.b64decode(args.host_key)))
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    private = paramiko.Ed25519Key.from_private_key_file(str(directory/'client.key'))
    try:
        client.connect(args.host, port=args.port, username='ubuntu', pkey=private, allow_agent=False, look_for_keys=False, timeout=15)
        stdin, stdout, stderr = client.exec_command('rocsur-staging-receive', timeout=90)
        stdin.write(body); stdin.flush(); stdin.channel.shutdown_write()
        result = stdout.read(8192)
        errors = stderr.read(8192)
        if stdout.channel.recv_exit_status() != 0:
            raise RuntimeError('EC2 staging rejected transfer: '+errors.decode(errors='replace'))
        receipt = json.loads(result)
        if receipt.get('sha256') != hashlib.sha256(body).hexdigest():
            raise RuntimeError('Transfer checksum differs.')
        print(json.dumps({'direct_transfer': 'verified', 'rows': {table: len(rows) for table, rows in tables.items()}, 'session': directory.joinpath('session').read_text()}))
    finally:
        client.close()


if __name__ == '__main__':
    main()
