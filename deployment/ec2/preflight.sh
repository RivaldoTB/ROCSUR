#!/bin/sh
# Read-only inspection. Run through SSH; never source secrets or install packages.
set -eu
EXPECTED_INSTANCE_ID=${1:?Pass the expected EC2 instance ID}
case "$EXPECTED_INSTANCE_ID" in i-?????????????????) ;; *) echo 'Invalid instance ID' >&2; exit 2;; esac
command -v curl >/dev/null || { echo 'curl is required to verify EC2 identity' >&2; exit 2; }
TOKEN=$(curl --noproxy '*' --fail --silent --show-error --max-time 5 -X PUT \
  -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' \
  http://169.254.169.254/latest/api/token)
INSTANCE_ID=$(curl --noproxy '*' --fail --silent --show-error --max-time 5 \
  -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/meta-data/instance-id)
unset TOKEN
if [ "$INSTANCE_ID" != "$EXPECTED_INSTANCE_ID" ]; then
  printf 'STOP: expected %s, connected to %s\n' "$EXPECTED_INSTANCE_ID" "$INSTANCE_ID" >&2
  exit 3
fi
printf 'Verified EC2 instance: %s\n' "$INSTANCE_ID"
printf '\nOperating system\n'
cat /etc/os-release
uname -m
printf '\nResources\n'
getconf _NPROCESSORS_ONLN
free -m
df -h / /var
printf '\nCurrent user\n'
id
printf '\nExisting Docker installation\n'
if command -v docker >/dev/null; then
  docker --version
  docker compose version || true
  # A permission error is a finding, not permission to change group membership.
  docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}' || true
  docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' || true
else
  printf 'Docker is not installed.\n'
fi
printf '\nListening TCP ports\n'
if command -v ss >/dev/null; then ss -lnt; fi
printf '\nPreflight completed. No packages, services, firewall rules or data were changed.\n'
