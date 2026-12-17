"""Encrypted backups and restore verification entirely within the existing EC2.

No data leaves the instance. No old backups are deleted automatically.
"""
import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
import io
import sqlite3
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

DEPLOY = Path('/home/ubuntu/rocsur/deployment/ec2')
BACKUPS = Path('/home/ubuntu/rocsur-backups')
NGINX = 'library/nginx@sha256:bb8f722b4be005fcd7827816a136ab779fd40185d85b5171be915cc7fc0575c7'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--test-restore', action='store_true')
    args = parser.parse_args()
    if shutil.disk_usage(DEPLOY).free < 512*1024*1024:
        raise SystemExit('Refusing backup with less than 512 MiB free.')
    if BACKUPS.is_symlink():
        raise SystemExit('Refusing symlink backup destination.')
    BACKUPS.mkdir(mode=0o700, exist_ok=True)
    BACKUPS.chmod(0o700)
    key_path = BACKUPS/'.backup-key'
    if key_path.is_symlink():
        raise SystemExit('Refusing symlink key file.')
    if not key_path.exists():
        with key_path.open('xb') as file:
            file.write(AESGCM.generate_key(bit_length=256))
    key_path.chmod(0o600)
    cipher = AESGCM(key_path.read_bytes())
    target = BACKUPS/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    target.mkdir(mode=0o700)
    manifest = {'storage': 'same EC2 volume; no off-instance transfer', 'files': {}}

    def run(command, data=None):
        return subprocess.check_output(command, cwd=DEPLOY, input=data, timeout=180)

    def compose(*arguments):
        return ['sudo', 'docker', 'compose', *arguments]

    def mysql(sql, database='rocsur'):
        return run(compose('exec', '-T', 'mysql', 'sh', '-c',
                   'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot -N '+database), sql)

    def save(name, body):
        nonce = os.urandom(12)
        encrypted = nonce+cipher.encrypt(nonce, body, name.encode())
        path = target/(name+'.enc')
        path.write_bytes(encrypted); path.chmod(0o600)
        restored = path.read_bytes()
        assert cipher.decrypt(restored[:12], restored[12:], name.encode()) == body
        manifest['files'][name] = {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}

    try:
        run(compose('stop', 'n8n', 'directus'))
        try:
            count = int(mysql(b'SELECT COUNT(*) FROM products;').decode().strip())
            sql = run(compose('exec', '-T', 'mysql', 'sh', '-c',
                      'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysqldump -uroot --single-transaction --no-tablespaces --set-gtid-purged=OFF rocsur'))
            save('mysql.sql.gz', gzip.compress(sql))
            for volume, name in [('rocsur_n8n_data', 'n8n.tar.gz'), ('rocsur_cms_uploads', 'cms-uploads.tar.gz')]:
                body = run(['sudo', 'docker', 'run', '--rm', '--network', 'none', '--read-only',
                            '--mount', 'type=volume,source='+volume+',target=/data,readonly',
                            '--entrypoint', 'tar', NGINX, '-czf', '-', '-C', '/data', '.'])
                with tarfile.open(fileobj=io.BytesIO(body), mode='r:gz') as archive:
                    if volume == 'rocsur_n8n_data':
                        member = next(item for item in archive.getmembers() if item.name.endswith('/database.sqlite'))
                        # WAL-mode SQLite needs a file-backed private copy for checking.
                        # Never open the original volume database for this verification.
                        with tempfile.TemporaryDirectory(prefix='.sqlite-check-', dir=target) as temporary:
                            database_path = Path(temporary)/'database.sqlite'
                            database_path.write_bytes(archive.extractfile(member).read())
                            database_path.chmod(0o600)
                            for suffix in ('-wal', '-shm'):
                                extra = next((item for item in archive.getmembers() if item.name == member.name+suffix), None)
                                if extra:
                                    extra_path = Path(str(database_path)+suffix)
                                    extra_path.write_bytes(archive.extractfile(extra).read()); extra_path.chmod(0o600)
                            with sqlite3.connect(database_path.as_uri()+'?mode=ro', uri=True) as connection:
                                assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'n8n SQLite integrity failed'
                        manifest['n8n_sqlite_integrity'] = 'ok'
                save(name, body)
            save('environment', (DEPLOY/'.env').read_bytes())
            if Path('/etc/letsencrypt/live').exists():
                tls = run(['sudo', 'docker', 'run', '--rm', '--network', 'none', '--read-only',
                           '--mount', 'type=bind,source=/etc/letsencrypt,target=/data,readonly',
                           '--entrypoint', 'tar', NGINX, '-czf', '-', '-C', '/data', '.'])
                save('tls-certificates.tar.gz', tls)
            owner = Path('/home/ubuntu/rocsur-private/n8n-owner.json')
            if owner.exists():
                save('n8n-owner.json', owner.read_bytes())
        finally:
            run(compose('up', '-d', 'n8n', 'directus'))

        if args.test_restore:
            if re.search(rb'(?mi)^\s*(?:USE\s|CREATE\s+DATABASE\b)', sql):
                raise RuntimeError('Refusing database-switching statements in restore test.')
            if shutil.disk_usage(DEPLOY).free < 512*1024*1024 + 3*len(sql):
                raise RuntimeError('Insufficient free disk for a safe temporary restore.')
            scratch = 'rocsur_restore_'+uuid.uuid4().hex[:12]
            mysql(('CREATE DATABASE '+scratch+' CHARACTER SET utf8mb4;').encode())
            try:
                mysql(sql, scratch)
                restored_count = int(mysql(('SELECT COUNT(*) FROM '+scratch+'.products;').encode()).decode().strip())
                fields = ['id', 'slug', 'name', 'brand', 'category', 'price', 'original_price', 'stock', 'position', 'payload']
                comparison = ' AND '.join('s.`'+field+'` <=> t.`'+field+'`' for field in fields)
                query = 'SELECT COUNT(*) FROM rocsur.products s JOIN '+scratch+'.products t ON s.id=t.id WHERE NOT ('+comparison+');'
                mismatches = int(mysql(query.encode()).decode().strip())
                assert restored_count == count and mismatches == 0, 'Restored products differ from source.'
                for table in ['orders', 'reviews', 'customers', 'chat_sessions', 'directus_files', 'cms_content']:
                    query = f'SELECT (SELECT COUNT(*) FROM rocsur.{table})=(SELECT COUNT(*) FROM {scratch}.{table});'
                    assert mysql(query.encode()).decode().strip() == '1', 'Restored row count differs for '+table
                manifest['restore_test'] = {'result': 'passed', 'products': restored_count, 'product_differences': mismatches, 'additional_tables_verified': 6}
            finally:
                mysql(('DROP DATABASE '+scratch+';').encode())
        manifest['status'] = 'complete'
    except Exception:
        manifest['status'] = 'incomplete_or_verification_failed'
        raise
    finally:
        path = target/'manifest.json'
        path.write_text(json.dumps(manifest, indent=2), encoding='utf8'); path.chmod(0o600)
    print('Encrypted server-only backup: '+str(target))
    print('Restore verification: '+manifest.get('restore_test', {}).get('result', 'not requested'))
    print('All backup data and the encryption key remain on this EC2 volume.')


if __name__ == '__main__':
    main()
