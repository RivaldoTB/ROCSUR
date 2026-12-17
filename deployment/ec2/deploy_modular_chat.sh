#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
    '') workflows=(rocsurChatProducts rocsurChatOrders rocsurChatFaq rocsurChatAdvisor rocsurChatGemini) ;;
    --gemini-only) workflows=(rocsurChatGemini) ;;
    *) exit 2 ;;
esac

database="$(sudo docker volume inspect rocsur_n8n_data --format '{{.Mountpoint}}')/database.sqlite"
backup="/home/ubuntu/rocsur-private/chat-modular-$(date -u +%Y%m%dT%H%M%SZ)"
restart_or_restore() {
    local status=$?
    if (( status == 0 )); then return; fi
    if [[ -n "${restore_backup:-}" ]]; then
        echo 'Restaurando la versión anterior de n8n.'
        sudo docker compose stop n8n
        sudo python3 - "$backup/before.sqlite" "$database" <<'PY'
import sqlite3
import sys
from pathlib import Path
with sqlite3.connect(Path(sys.argv[1]).as_uri() + '?mode=ro', uri=True) as source:
    with sqlite3.connect(sys.argv[2]) as target:
        source.backup(target)
PY
    fi
    sudo docker compose up -d --no-deps n8n
}
trap restart_or_restore EXIT

sudo docker compose stop n8n
sudo python3 stage_modular_chat.py "$database" "$backup" "$@"
restore_backup=1
project="$(sudo cat "$backup/project.txt")"
sudo chmod 600 "$backup/before.sqlite"
sudo chown 1000:1000 "$backup/workflows.json"
sudo chmod 600 "$backup/workflows.json"
sudo docker compose run --rm --no-deps -T --entrypoint n8n \
    -v "$backup/workflows.json:/tmp/rocsur-workflows.json:ro" \
    n8n import:workflow --input=/tmp/rocsur-workflows.json --projectId="$project"
for workflow in "${workflows[@]}" rocsurReadOnlyChat; do
    sudo docker compose run --rm --no-deps -T --entrypoint n8n n8n publish:workflow --id="$workflow"
done

sudo docker compose up -d --no-deps n8n
ready=0
for attempt in {1..20}; do
    if curl -fsS --max-time 2 http://127.0.0.1:5678/healthz/readiness >/dev/null 2>&1; then
        ready=1
        break
    fi
    sleep 2
done
(( ready ))
sudo docker compose exec -T app python - <<'PY'
from app import app
from customer_chat import workflow_answer

cases = [
    ('Una laptop MSI hasta S/ 4000', None, 'productos', 'recommend'),
    ('', 'orders', 'pedidos', 'orders'),
    ('¿Puedo pagar con Yape?', None, 'preguntas', 'payments'),
    ('¿Cuál es el horario?', None, 'preguntas', 'hours'),
    ('Quiero hablar con un asesor', None, 'asesor', 'advisor'),
    ('¿Por qué el cielo es azul?', None, 'gemini', 'general'),
]
with app.app_context():
    for message, action, branch, intent in cases:
        response = workflow_answer({'message': message, 'action': action,
                                    'customer_id': None, 'session': 'rocsur-modular-check'})
        assert response.get('transport') == 'n8n', (branch, 'n8n did not answer')
        assert response.get('rocsurFlow') == branch, (branch, 'incorrect branch')
        assert response.get('intent') == intent, (branch, 'incorrect intent')
        assert 'pulsa «Asesor»' in response['reply'], (branch, 'missing footer')
        if branch == 'productos':
            assert len(response['products']) >= 2
        if branch == 'pedidos':
            assert 'Inicia sesión' in response['reply'] and not response.get('orders')
        print(f'Ruta verificada: {branch} / {intent}')
PY
restore_backup=
echo "Verificación completa. Copia privada de reversión: $backup"
