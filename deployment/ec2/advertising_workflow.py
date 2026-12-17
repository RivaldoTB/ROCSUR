"""Generate the import file for the separate ROCSUR advertising workflow."""
import argparse
import json
from datetime import datetime
from pathlib import Path

from modular_chat import edge, node


def workflow(ends_at, credential_id):
    start = node('ads/start', 'Ejecutar campaña', 'manualTrigger', 1, 0, 0, {})
    settings = {'rotationMs': 4500, 'sale': {
        'productId': 'auto-set', 'discount': 60, 'endsAt': ends_at,
    }}
    config = node('ads/config', 'Editar publicidad y temporizador', 'set', 3.4, 290, 0, {
        'mode': 'raw', 'jsonOutput': json.dumps(settings, indent=2), 'options': {},
    })
    publish = node('ads/publish', 'Guardar campaña en ROCSUR', 'httpRequest', 4.2, 610, 0, {
        'method': 'PUT', 'url': 'http://app:8080/api/internal/advertising',
        'authentication': 'genericCredentialType', 'genericAuthType': 'httpHeaderAuth',
        'sendBody': True, 'specifyBody': 'json', 'jsonBody': '={{ $json }}',
        'options': {'timeout': 10000},
    })
    publish['credentials'] = {'httpHeaderAuth': {
        'id': credential_id, 'name': 'ROCSUR Publicidad',
    }}
    guide = node('ads/guide', 'Controles de la campaña', 'stickyNote', 1, 245, -300, {
        'width': 440, 'height': 245, 'content': (
            '## Publicidad ROCSUR\n'
            '- **featuredIds**: lista ordenada de IDs del catálogo. Omitir para selección automática, '
            'o usar una lista vacía para ocultar la franja.\n'
            '- **rotationMs**: intervalo de la franja en milisegundos.\n'
            '- **sale**: ID del set, porcentaje y cierre Unix en segundos. Usar null para retirar la oferta.\n'
            'Ejecuta el flujo para guardar los cambios en MySQL.'
        ),
    })
    return {'id': 'rocsurAdvertising', 'name': 'ROCSUR · Publicidad y ofertas',
            'active': False, 'nodes': [start, config, publish, guide],
            'connections': {a['name']: {'main': [[edge(b['name'])]]}
                            for a, b in ((start, config), (config, publish))},
            'settings': {'executionOrder': 'v1', 'saveDataSuccessExecution': 'none',
                         'saveDataErrorExecution': 'none', 'executionTimeout': 20}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ends-at', type=datetime.fromisoformat, required=True)
    parser.add_argument('--credential-id', default='rocsurAdsHeader')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.ends_at.utcoffset() is None:
        parser.error('--ends-at necesita una zona horaria, por ejemplo -05:00')
    payload = workflow(int(args.ends_at.timestamp()), args.credential_id)
    args.output.write_text(json.dumps([payload], indent=2, ensure_ascii=False), encoding='utf-8')
