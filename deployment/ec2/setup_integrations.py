"""Generate n8n workflow and configure Directus through its private API.

Run in the app container with explicit one-shot admin environment variables.
Never prints tokens, passwords or customer data.
"""
import json
import os
import secrets
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from db import all_products

WORKFLOW_ID = 'rocsurReadOnlyChat'
CREDENTIAL_ID = 'rocsurWebhookHeader'


def workflow_files(directory):
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    credentials = [{'id': CREDENTIAL_ID, 'name': 'ROCSUR private webhook', 'type': 'httpHeaderAuth',
                    'data': {'name': 'X-Rocsur-Webhook', 'value': os.environ['CHATBOT_WEBHOOK_SECRET']}}]
    workflow = {'id': WORKFLOW_ID, 'name': 'ROCSUR · consultas comerciales de solo lectura', 'active': False,
                'nodes': [
                    {'id': 'incoming', 'name': 'Consulta firmada', 'type': 'n8n-nodes-base.webhook', 'typeVersion': 2,
                     'position': [0, 0], 'webhookId': 'rocsur-chat-private',
                     'parameters': {'httpMethod': 'POST', 'path': 'rocsur-chat', 'authentication': 'headerAuth', 'responseMode': 'lastNode', 'options': {}},
                     'credentials': {'httpHeaderAuth': {'id': CREDENTIAL_ID, 'name': 'ROCSUR private webhook'}}},
                    {'id': 'query', 'name': 'API segura de Flask', 'type': 'n8n-nodes-base.httpRequest', 'typeVersion': 4.2,
                     'position': [300, 0], 'parameters': {'method': 'POST', 'url': 'http://app:8080/api/internal/chat-tools',
                     'sendBody': True, 'contentType': 'raw', 'rawContentType': 'application/json', 'body': '={{ JSON.stringify($json.body) }}',
                     'options': {'timeout': 12000}}}],
                'connections': {'Consulta firmada': {'main': [[{'node': 'API segura de Flask', 'type': 'main', 'index': 0}]]}},
                'settings': {'executionOrder': 'v1', 'saveDataSuccessExecution': 'none', 'saveDataErrorExecution': 'none', 'executionTimeout': 20}}
    for name, value in [('credentials.json', credentials), ('workflow.json', workflow)]:
        path = target/name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf8')
        path.chmod(0o600)
    print('Generated private n8n import files.')


def cms_setup():
    base = os.environ['DIRECTUS_URL'].rstrip('/')
    token = os.environ['DIRECTUS_ADMIN_TOKEN']
    try:
        with urlopen(Request(base+'/users/me', headers={'Authorization': 'Bearer '+token}), timeout=10) as response:
            response.read()
    except HTTPError as error:
        if error.code != 401:
            raise
        body = json.dumps({'email': os.environ['DIRECTUS_ADMIN_EMAIL'], 'password': os.environ['DIRECTUS_ADMIN_PASSWORD']}).encode()
        with urlopen(Request(base+'/auth/login', body, {'Content-Type': 'application/json'}), timeout=20) as response:
            token = json.load(response)['data']['access_token']

    def api(method, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = Request(base + path, body, {'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'}, method=method)
        try:
            with urlopen(req, timeout=20) as response:
                return json.load(response).get('data')
        except HTTPError as error:
            details = json.loads(error.read(65536)).get('errors', [])
            summary = [(item.get('extensions', {}).get('code'), item.get('message')) for item in details]
            raise RuntimeError(f'Directus {method} {path}: {summary}') from None

    for collection, icon, note in [
        ('products', 'memory', 'Catálogo existente. Precios y existencias solo se modifican en Flask.'),
        ('storefront_settings', 'campaign', 'Campañas y selección de productos de la tienda.'),
        ('cms_content', 'article', 'Páginas, banners, marcas y categorías; publicar con active=true.')]:
        api('PATCH', '/collections/'+collection, {'meta': {'icon': icon, 'note': note}})
    for field in ['id', 'slug', 'price', 'original_price', 'stock', 'position']:
        api('PATCH', '/fields/products/'+field, {'meta': {'readonly': True}})
    for collection, field in [('products', 'payload'), ('cms_content', 'payload'), ('storefront_settings', 'payload')]:
        api('PATCH', f'/fields/{collection}/{field}', {'meta': {'interface': 'input-code', 'options': {'language': 'json'}}})
    api('PATCH', '/fields/cms_content/kind', {'meta': {'interface': 'select-dropdown', 'options': {'choices': [
        {'text': name, 'value': value} for name, value in [('Página', 'page'), ('Banner / promoción', 'banner'), ('Marca', 'brand'), ('Categoría', 'category')]]}}})

    def policy(name, app_access, permissions):
        existing = api('GET', '/policies?filter[name][_eq]='+name.replace(' ', '%20'))
        if existing:
            return existing[0]['id']
        return api('POST', '/policies', {'name': name, 'app_access': app_access, 'admin_access': False, 'permissions': permissions})['id']

    editorial = []
    for collection in ['products', 'cms_content', 'storefront_settings', 'directus_files', 'directus_folders']:
        editorial.append({'collection': collection, 'action': 'read', 'fields': ['*'], 'permissions': {}})
        if collection == 'products':
            editorial.append({'collection': collection, 'action': 'update', 'fields': ['name', 'brand', 'category', 'payload'], 'permissions': {}})
        else:
            for action in ['create', 'update', 'delete']:
                editorial.append({'collection': collection, 'action': action, 'fields': ['*'], 'permissions': {}})
    editor_policy = policy('ROCSUR Editor', True, editorial)
    existing_roles = api('GET', '/roles?filter[name][_eq]=ROCSUR%20Editor')
    if not existing_roles:
        api('POST', '/roles', {'name': 'ROCSUR Editor', 'policies': [{'policy': editor_policy}]})
    folders = api('GET', '/folders?filter[name][_eq]=ROCSUR%20Public')
    public_folder = folders[0]['id'] if folders else api('POST', '/folders', {'name': 'ROCSUR Public'})['id']
    reader = policy('ROCSUR API', False, [
        {'collection': 'cms_content', 'action': 'read', 'fields': ['id', 'kind', 'title', 'payload', 'active'], 'permissions': {'active': {'_eq': True}}},
        {'collection': 'directus_files', 'action': 'read', 'fields': ['*'], 'permissions': {'folder': {'_eq': public_folder}}}])
    role_rows = api('GET', '/roles?filter[name][_eq]=ROCSUR%20API')
    role = role_rows[0]['id'] if role_rows else api('POST', '/roles', {'name': 'ROCSUR API', 'policies': [{'policy': reader}]})['id']
    users = api('GET', '/users?filter[email][_eq]=rocsur-storefront%40example.com')
    if not users:
        api('POST', '/users', {'email': 'rocsur-storefront@example.com', 'password': secrets.token_urlsafe(40),
                             'role': role, 'token': os.environ['CMS_READ_TOKEN'], 'status': 'active'})
    existing = {row['id'] for row in api('GET', '/items/cms_content?limit=-1&fields=id')}
    products = all_products()
    for kind, field in [('brand', 'brand'), ('category', 'category')]:
        for index, value in enumerate(sorted({p[field] for p in products})):
            item_id = kind+'-'+str(index)
            if item_id not in existing:
                api('POST', '/items/cms_content', {'id': item_id, 'kind': kind, 'title': value, 'active': False, 'payload': {'catalog_value': value}})
    print('Configured three editorial collections, editor role and API-only reader. Product data not duplicated.')


if __name__ == '__main__':
    import sys
    if sys.argv[1] == 'cms':
        cms_setup()
    elif sys.argv[1] == 'workflow':
        workflow_files(sys.argv[2])
