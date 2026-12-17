"""Grant/revoke a 30-minute staging-only key, after explicit owner approval."""
import argparse
import base64
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

HOME = Path('/home/ubuntu')
PRIVATE = HOME/'rocsur-private/migration'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['describe', 'grant', 'revoke'])
    parser.add_argument('--public-key')
    parser.add_argument('--session')
    args = parser.parse_args()
    authorized = HOME/'.ssh/authorized_keys'
    if args.action == 'revoke':
        if not re.fullmatch('[a-f0-9]{32}', args.session or ''):
            raise SystemExit('Invalid session')
        record = PRIVATE/(args.session+'-access.json')
        info = json.loads(record.read_text())
        line = info['authorized_key_line']
        original = authorized.read_text()
        lines = original.splitlines(keepends=True)
        authorized.write_text(''.join(item for item in lines if item.rstrip('\r\n') != line))
        authorized.chmod(0o600)
        info['revoked'] = True
        record.write_text(json.dumps(info, indent=2)); record.chmod(0o600)
        print('Revoked only the temporary staging key; other SSH keys preserved.')
        return
    public = Path(args.public_key or '').read_text().strip()
    match = re.fullmatch(r'ssh-ed25519 ([A-Za-z0-9+/=]+) rocsur-migration-([a-f0-9]{32})', public)
    if not match:
        raise SystemExit('Unexpected public key format')
    key = base64.b64decode(match[1], validate=True)
    if len(key) != 51 or key[4:15] != b'ssh-ed25519':
        raise SystemExit('Unexpected SSH public key encoding')
    session = match[2]
    fingerprint = 'SHA256:'+base64.b64encode(hashlib.sha256(key).digest()).decode().rstrip('=')
    if args.action == 'describe':
        print(json.dumps({'session': session, 'fingerprint': fingerprint,
                          'scope': 'forced encrypted staging receiver only; no shell, forwarding or data reads', 'expiry_minutes': 30}))
        return
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True); PRIVATE.chmod(0o700)
    record = PRIVATE/(session+'-access.json')
    if record.exists():
        raise SystemExit('Existing session will not be silently extended; review its status first.')
    expires = (datetime.now(timezone.utc)+timedelta(minutes=30)).strftime('%Y%m%d%H%M%SZ')
    command = '/usr/bin/python3 /home/ubuntu/rocsur/deployment/ec2/import_from_railway.py --receive --session '+session
    line = 'restrict,command="'+command+'",expiry-time="'+expires+'" '+public
    before = authorized.read_bytes()
    info = {'session': session, 'fingerprint': fingerprint, 'expires_utc': expires,
            'authorized_key_line': line, 'original_keys_sha256': hashlib.sha256(before).hexdigest()}
    record.write_text(json.dumps(info, indent=2)); record.chmod(0o600)
    with authorized.open('ab') as file:
        file.write((b'' if before.endswith(b'\n') else b'\n')+line.encode()+b'\n')
    authorized.chmod(0o600)
    print(json.dumps({'session': session, 'fingerprint': fingerprint, 'expires_utc': expires, 'scope': 'staging-only'}))


if __name__ == '__main__':
    main()
