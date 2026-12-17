"""Server-only Directus API access. Commerce remains authoritative in Flask."""
import json
import os
import time
import uuid
from threading import Lock
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from flask import Blueprint, Response, abort, render_template

bp = Blueprint('cms', __name__)
_cache = (0, [])
_lock = Lock()


def api_request(path):
    base = os.getenv('DIRECTUS_URL', '').rstrip('/')
    token = os.getenv('CMS_READ_TOKEN', '')
    if not base or not token:
        raise RuntimeError('CMS is not configured')
    return Request(base + path, headers={'Authorization': 'Bearer ' + token})


def content():
    global _cache
    if not os.getenv('CMS_READ_TOKEN'):
        return []
    with _lock:
        if time.monotonic() < _cache[0]:
            return _cache[1]
        try:
            query = urlencode({'filter[active][_eq]': 'true', 'fields': 'id,kind,title,payload', 'limit': '100'})
            with urlopen(api_request('/items/cms_content?' + query), timeout=2) as response:
                rows = json.loads(response.read(1024*1024))['data']
            if not isinstance(rows, list):
                raise ValueError('Invalid CMS response')
            rows = [row for row in rows if isinstance(row, dict)
                    and isinstance(row.get('id'), str) and isinstance(row.get('title'), str)
                    and row.get('kind') in ('banner', 'page', 'brand', 'category')
                    and isinstance(row.get('payload'), dict)]
            _cache = (time.monotonic() + 30, rows)
        except (OSError, ValueError, KeyError, RuntimeError):
            # CMS outage never makes the commerce catalog unavailable.
            _cache = (time.monotonic() + 10, _cache[1])
        return _cache[1]


@bp.get('/media/cms/<file_id>')
def asset(file_id):
    try:
        file_id = str(uuid.UUID(file_id))
    except ValueError:
        abort(404)
    try:
        with urlopen(api_request('/assets/' + file_id), timeout=8) as response:
            media_type = response.headers.get_content_type()
            if media_type not in ('image/png', 'image/jpeg', 'image/webp', 'image/avif', 'image/gif'):
                abort(415)
            body = response.read(10*1024*1024+1)
            if len(body) > 10*1024*1024:
                abort(413)
        return Response(body, mimetype=media_type, headers={'Cache-Control': 'public,max-age=3600'})
    except (OSError, RuntimeError):
        abort(404)


@bp.get('/contenido/<slug>')
def page(slug):
    item = next((row for row in content() if row['id'] == slug and row['kind'] == 'page'), None)
    if not item:
        abort(404)
    return render_template('cms-page.html', item=item, title=item['title'] + ' · ROCSUR')


def install(app):
    app.register_blueprint(bp)
    @app.context_processor
    def editorial_context():
        return {'cms_banners': [row for row in content() if row.get('kind') == 'banner'][:2]}
