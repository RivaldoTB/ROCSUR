#!/bin/sh
set -eu
cd "$(dirname "$0")"
# Generated env uses URL-safe values. Normalize Windows line endings before sourcing.
python3 - <<'PY'
from pathlib import Path
p=Path('.env')
p.write_bytes(p.read_bytes().replace(b'\r\n',b'\n'))
p.chmod(0o600)
PY
set -a
. ./.env
set +a
if [ "${1:-all}" != chat ]; then
  sudo -E docker compose exec -T -e DIRECTUS_ADMIN_TOKEN -e DIRECTUS_ADMIN_EMAIL -e DIRECTUS_ADMIN_PASSWORD app python -m deployment.ec2.setup_integrations cms
fi
if [ "${1:-all}" = cms ]; then
  sudo -E docker compose exec -T -e MYSQL_ROOT_PASSWORD app python -m deployment.ec2.cms_database harden
  sudo -E docker compose exec -T -e MYSQL_ROOT_PASSWORD app python -m deployment.ec2.cms_database harden-app
  printf 'Configured licensed editorial CMS and SQL boundaries.\n'
  exit 0
fi
sudo -E docker compose exec -T app python -m deployment.ec2.setup_integrations workflow /tmp/n8n-import
IMPORTS=/home/ubuntu/.rocsur-imports
umask 077
mkdir -p "$IMPORTS"
sudo docker compose exec -T app cat /tmp/n8n-import/credentials.json > "$IMPORTS/credentials.json"
sudo docker compose exec -T app cat /tmp/n8n-import/workflow.json > "$IMPORTS/workflow.json"
# Stop the editor while CLI commands write SQLite; also avoids duplicate Node RAM.
sudo docker compose stop n8n
sudo docker compose run --rm --no-deps -T -v "$IMPORTS:/imports:ro" --entrypoint n8n n8n import:credentials --input=/imports/credentials.json
sudo docker compose run --rm --no-deps -T -v "$IMPORTS:/imports:ro" --entrypoint n8n n8n import:workflow --input=/imports/workflow.json
sudo docker compose run --rm --no-deps -T --entrypoint n8n n8n publish:workflow --id=rocsurReadOnlyChat
# Remove only ephemeral credential exports made above, never volume data.
rm -f "$IMPORTS/credentials.json" "$IMPORTS/workflow.json"
sudo docker compose up -d n8n
sudo -E docker compose exec -T -e MYSQL_ROOT_PASSWORD app python -m deployment.ec2.cms_database harden
sudo -E docker compose exec -T -e MYSQL_ROOT_PASSWORD app python -m deployment.ec2.cms_database harden-app
printf 'Configured signed read-only chat workflow and SQL account boundaries.\n'
