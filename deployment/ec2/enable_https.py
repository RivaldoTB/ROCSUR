"""Prepare/enable an IP certificate only with explicit publication and CA consent.

Official method: https://letsencrypt.org/2026/03/11/shorter-certs-certbot
Uses the existing instance and volume; does not create AWS resources or alter SGs.
"""
import argparse
import ipaddress
import os
import re
import shutil
import socket
import ssl
import subprocess
import time
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler

DEPLOY = Path('/home/ubuntu/rocsur/deployment/ec2')
INSTANCE = 'i-0eeaf42cee4f76ec8'
HTTP = '''# Managed ROCSUR public web origin
server {
    listen 80;
    server_name _;
    location /.well-known/acme-challenge/ { root /var/www/acme; }
    location = /healthz { proxy_pass http://app:8080; }
    location / { return 308 https://rocsur.pages.dev$request_uri; }
}
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ip', required=True)
    parser.add_argument('--hostname', help='DNS name resolving to the verified public IP; needed by Pages')
    parser.add_argument('--validate-only', action='store_true')
    parser.add_argument('--approve-public-web', action='store_true')
    parser.add_argument('--accept-acme-terms', action='store_true')
    args = parser.parse_args()
    ip = str(ipaddress.IPv4Address(args.ip))
    certificate_name = args.hostname or ip
    if args.hostname and (not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?', args.hostname) or socket.gethostbyname(args.hostname) != ip):
        raise SystemExit('The hostname must resolve to the approved instance public IP.')
    if os.geteuid() != 0:
        raise SystemExit('Run this operation with sudo.')
    metadata_opener = build_opener(ProxyHandler({}))
    with metadata_opener.open(Request('http://169.254.169.254/latest/api/token', data=b'', headers={'X-aws-ec2-metadata-token-ttl-seconds': '60'}, method='PUT'), timeout=5) as response:
        token = response.read().decode()
    def metadata(name):
        with metadata_opener.open(Request('http://169.254.169.254/latest/meta-data/'+name, headers={'X-aws-ec2-metadata-token': token}), timeout=5) as response:
            return response.read().decode()
    if metadata('instance-id') != INSTANCE or metadata('public-ipv4') != ip:
        raise SystemExit('Instance identity or public IP differs from the approved target.')
    command = ['docker', 'compose', '-f', 'compose.yaml', '-f', 'public.compose.yaml']
    def run(*arguments):
        subprocess.run(arguments, cwd=DEPLOY, check=True)
    run(*command, 'config', '--quiet')
    if args.validate_only:
        print('Existing EC2 identity and public Compose syntax verified. No ports, packages, files or certificates changed.')
        return
    if not (args.approve_public_web and args.accept_acme_terms):
        raise SystemExit('Explicit public-web approval and ACME subscriber-agreement consent are required.')
    if shutil.disk_usage(DEPLOY).free < 512*1024*1024:
        raise SystemExit('Insufficient free disk; at least 512 MiB is required.')
    certbot = '/opt/rocsur-certbot/bin/certbot'
    if not Path(certbot).exists():
        environment = Path('/opt/rocsur-certbot')
        marker = environment/'.rocsur-managed'
        if environment.exists() and not marker.exists():
            raise SystemExit('Refusing to modify an unmanaged Certbot directory.')
        environment.mkdir(mode=0o755, exist_ok=True)
        marker.touch()
        run('apt-get', 'update')
        run('apt-get', 'install', '-y', '--no-install-recommends', 'python3-venv')
        run('python3', '-m', 'venv', '/opt/rocsur-certbot')
        run('/opt/rocsur-certbot/bin/pip', 'install', '--no-cache-dir', 'certbot==5.10.0')
    if shutil.disk_usage(DEPLOY).free < 512*1024*1024:
        raise SystemExit('Insufficient remaining free disk after installing Certbot; origin not published.')
    configuration = DEPLOY/'nginx-public.conf'
    if configuration.exists() and not configuration.read_text().startswith('# Managed ROCSUR'):
        raise SystemExit('Refusing to overwrite an unmanaged public proxy configuration.')
    (DEPLOY/'tls-challenges').mkdir(mode=0o755, exist_ok=True)
    Path('/etc/letsencrypt').mkdir(mode=0o755, exist_ok=True)
    configuration.write_text(HTTP)
    run(*command, 'up', '-d', '--no-deps', '--force-recreate', 'proxy')
    identifier = ['-d', certificate_name] if args.hostname else ['--preferred-profile', 'shortlived', '--ip-address', ip]
    run(certbot, 'certonly', '--non-interactive', '--agree-tos', '--register-unsafely-without-email',
        '--webroot', '--webroot-path', str(DEPLOY/'tls-challenges'),
        *identifier, '--cert-name', certificate_name, '--keep-until-expiring', '--max-log-backups', '3')
    tls = '''server {
    listen 443 ssl;
    server_name IP_ADDRESS;
    ssl_certificate /etc/letsencrypt/live/IP_ADDRESS/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/IP_ADDRESS/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_tickets off;
    client_max_body_size 128k;
    location / {
        proxy_pass http://app:8080;
        proxy_set_header Host $http_host;
        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
'''.replace('IP_ADDRESS', certificate_name)
    configuration.write_text(HTTP+tls)
    run(*command, 'exec', '-T', 'proxy', 'nginx', '-t')
    run(*command, 'exec', '-T', 'proxy', 'nginx', '-s', 'reload')
    context = ssl.create_default_context()
    for attempt in range(5):
        try:
            with socket.create_connection(('127.0.0.1', 443), timeout=5) as plain:
                with context.wrap_socket(plain, server_hostname=certificate_name) as secure:
                    secure.sendall(('GET /healthz HTTP/1.1\r\nHost: '+certificate_name+'\r\nConnection: close\r\n\r\n').encode())
                    if not secure.recv(4096).startswith(b'HTTP/1.1 200'):
                        raise RuntimeError('HTTPS health endpoint is not ready')
            break
        except (OSError, RuntimeError):
            if attempt == 4:
                raise
            time.sleep(1)
    env = DEPLOY/'.env'
    lines = [line for line in env.read_text().splitlines() if not line.startswith('COMPOSE_FILE=')]
    env.write_text('\n'.join(lines+['COMPOSE_FILE=compose.yaml:public.compose.yaml'])+'\n'); env.chmod(0o600)
    reload_script = Path('/usr/local/sbin/rocsur-reload-nginx')
    reload_script.write_text('#!/bin/sh\nset -eu\ncd '+str(DEPLOY)+'\n/usr/bin/docker compose exec -T proxy nginx -s reload\n')
    reload_script.chmod(0o755)
    unit = Path('/etc/systemd/system/rocsur-cert-renew.service')
    unit.write_text('[Unit]\nDescription=Renew ROCSUR origin certificate\n[Service]\nType=oneshot\nExecStart='+certbot+' renew --cert-name '+certificate_name+' --quiet --max-log-backups 3 --deploy-hook /usr/local/sbin/rocsur-reload-nginx\n')
    timer = Path('/etc/systemd/system/rocsur-cert-renew.timer')
    timer.write_text('[Unit]\nDescription=Check ROCSUR certificate twice daily\n[Timer]\nOnCalendar=*-*-* 00,12:00:00 UTC\nRandomizedDelaySec=3600\nPersistent=true\n[Install]\nWantedBy=timers.target\n')
    run('systemd-analyze', 'verify', str(unit), str(timer))
    run('systemctl', 'daemon-reload')
    run('systemctl', 'enable', '--now', 'rocsur-cert-renew.timer')
    print('Trusted HTTPS verified for '+certificate_name+'. Automatic renewal scheduled. Pages routing remains unchanged.')


if __name__ == '__main__':
    main()
