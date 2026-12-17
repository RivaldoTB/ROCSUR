"""Encrypted off-instance backups for this small AWS Academy installation.

Requires local cryptography (already in ROCSUR requirements). The AES key stays
outside each backup directory. Keep an offline copy of that key separately.
"""
import argparse
import gzip
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BASE = 'cd /home/ubuntu/rocsur/deployment/ec2 && '
MYSQL = 'sudo docker compose exec -T mysql sh -c \'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot -N rocsur\''
NGINX = 'library/nginx@sha256:bb8f722b4be005fcd7827816a136ab779fd40185d85b5171be915cc7fc0575c7'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='3.90.201.229')
    parser.add_argument('--key', required=True)
    parser.add_argument('--test-restore', action='store_true')
    parser.add_argument('--allow-off-instance-transfer', action='store_true')
    args = parser.parse_args()
    if not args.allow_off_instance_transfer:
        raise SystemExit('Owner preference: backups stay inside EC2. Use server_backup.py there. Any off-instance transfer requires new explicit authorization.')
    root = Path(__file__).resolve().parents[2]
    key_path = root/'runtime/ec2-backup.key'
    if not key_path.exists():
        key_path.write_bytes(AESGCM.generate_key(bit_length=256)); key_path.chmod(0o600)
    cipher = AESGCM(key_path.read_bytes())
    target = root/'runtime/ec2-backups'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    target.mkdir(parents=True, mode=0o700)
    ssh = ['ssh', '-i', args.key, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', 'ubuntu@'+args.host]

    def remote(command, data=None):
        return subprocess.check_output(ssh+[BASE+command], input=data, timeout=180)

    manifest = {}
    def save(name, body):
        nonce = os.urandom(12)
        encrypted = nonce + cipher.encrypt(nonce, body, name.encode())
        path = target/(name+'.enc')
        path.write_bytes(encrypted); path.chmod(0o600)
        # Read back, authenticate and verify each saved backup immediately.
        check = path.read_bytes()
        assert cipher.decrypt(check[:12], check[12:], name.encode()) == body
        manifest[name] = {'sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body)}

    dump_command = 'sudo docker compose exec -T mysql sh -c \'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysqldump -uroot --single-transaction --no-tablespaces --set-gtid-purged=OFF rocsur\''
    expected_count = int(remote(MYSQL, b'SELECT COUNT(*) FROM products;').decode().strip())
    sql = remote(dump_command)
    save('mysql.sql.gz', gzip.compress(sql))
    for service, volume, name in [('n8n', 'rocsur_n8n_data', 'n8n.tar.gz'), ('directus', 'rocsur_cms_uploads', 'cms-uploads.tar.gz')]:
        remote('sudo docker compose stop '+service)
        try:
            body = remote('sudo docker run --rm --network none --read-only --mount type=volume,source='+volume+',target=/data,readonly --entrypoint tar '+NGINX+' -czf - -C /data .')
            save(name, body)
        finally:
            remote('sudo docker compose up -d '+service)
    save('environment', remote('cat .env'))
    if args.test_restore:
        if b'\nUSE ' in sql or b'CREATE DATABASE' in sql:
            raise RuntimeError('Restore test refuses database-switching statements')
        scratch = 'rocsur_restore_verify'
        remote(MYSQL, b'CREATE DATABASE '+scratch.encode()+b' CHARACTER SET utf8mb4;')
        try:
            restore_cmd = 'sudo docker compose exec -T mysql sh -c \'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot rocsur_restore_verify\''
            remote(restore_cmd, sql)
            count = remote(MYSQL, b'SELECT COUNT(*) FROM rocsur_restore_verify.products;').decode().strip()
            assert int(count) == expected_count, 'Restored catalog count differs from source'
            manifest['restore_test'] = {'products': int(count), 'result': 'passed'}
        finally:
            remote(MYSQL, b'DROP DATABASE rocsur_restore_verify;')
    (target/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print('Encrypted backup verified at '+str(target))
    if args.test_restore:
        print('Isolated restore test passed; temporary verification database removed.')


if __name__ == '__main__':
    main()
