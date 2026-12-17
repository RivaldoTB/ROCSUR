"""Private integration proof; temporary CMS fixtures are always removed."""
import base64
import json
import os
import unittest
import uuid
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from app import app
from db import all_products, find_product
import cms


@unittest.skipUnless(os.getenv('ROCSUR_TEST_ISOLATED') == '1' and os.getenv('DIRECTUS_ADMIN_PASSWORD'), 'private CMS test credentials required')
class CMSLiveTests(unittest.TestCase):
    def test_editor_permissions_published_content_and_media(self):
        base = os.environ['DIRECTUS_URL']
        def api(method, path, data=None, token=None, raw=False, media_type='application/json'):
            body = data if raw else json.dumps(data).encode() if data is not None else None
            headers = {'Content-Type': media_type}
            if token:
                headers['Authorization'] = 'Bearer '+token
            with urlopen(Request(base+path, body, headers, method=method), timeout=20) as response:
                body = response.read()
                return json.loads(body).get('data') if body else None

        admin = api('POST', '/auth/login', {'email': os.environ['DIRECTUS_ADMIN_EMAIL'], 'password': os.environ['DIRECTUS_ADMIN_PASSWORD']})['access_token']
        role = api('GET', '/roles?filter[name][_eq]=ROCSUR%20Editor', token=admin)[0]['id']
        public_folder = api('GET', '/folders?filter[name][_eq]=ROCSUR%20Public', token=admin)[0]['id']
        suffix = uuid.uuid4().hex
        email = 'cms-test-'+suffix+'@example.com'
        user = None
        records = []
        files = []
        product = all_products()[0]
        original_name = product['name']
        renamed = False
        try:
            user = api('POST', '/users', {'email': email, 'password': 'Test-only-password-'+suffix, 'role': role, 'status': 'active'}, token=admin)['id']
            editor = api('POST', '/auth/login', {'email': email, 'password': 'Test-only-password-'+suffix})['access_token']
            for field in ['price', 'stock']:
                with self.assertRaises(HTTPError) as denied:
                    api('PATCH', '/items/products/'+product['id'], {field: product[field]}, token=editor)
                self.assertEqual(denied.exception.code, 403)
            with self.assertRaises(HTTPError) as denied:
                api('GET', '/items/orders?limit=1', token=editor)
            self.assertIn(denied.exception.code, (403, 404))
            api('PATCH', '/items/products/'+product['id'], {'name': original_name+' CMS TEST'}, token=editor)
            renamed = True
            self.assertEqual(find_product(product['slug'])['name'], original_name+' CMS TEST')
            api('PATCH', '/items/products/'+product['id'], {'name': original_name}, token=editor)
            renamed = False
            item_id = 'test-banner-'+suffix
            api('POST', '/items/cms_content', {'id': item_id, 'kind': 'banner', 'title': 'PRIVATE CMS TEST '+suffix, 'active': False, 'payload': {'text': 'Temporary verification'}}, token=editor)
            records.append(item_id)
            cms._cache = (0, [])
            self.assertFalse(any(row['id'] == item_id for row in cms.content()))
            api('PATCH', '/items/cms_content/'+item_id, {'active': True}, token=editor)
            cms._cache = (0, [])
            self.assertTrue(any(row['id'] == item_id for row in cms.content()))
            with app.test_client() as client:
                self.assertIn(('PRIVATE CMS TEST '+suffix).encode(), client.get('/').data)

            pixel = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a/XkAAAAASUVORK5CYII=')
            for is_public in (True, False):
                boundary = 'rocsur-'+uuid.uuid4().hex
                body = b''
                if is_public:
                    body += ('--'+boundary+'\r\nContent-Disposition: form-data; name="folder"\r\n\r\n'+public_folder+'\r\n').encode()
                body += ('--'+boundary+'\r\nContent-Disposition: form-data; name="file"; filename="rocsur-test-'+suffix+'.png"\r\nContent-Type: image/png\r\n\r\n').encode()+pixel+('\r\n--'+boundary+'--\r\n').encode()
                file_id = api('POST', '/files', body, token=admin, raw=True, media_type='multipart/form-data; boundary='+boundary)['id']
                files.append(file_id)
                with app.test_client() as client:
                    response = client.get('/media/cms/'+file_id)
                    self.assertEqual(response.status_code, 200 if is_public else 404)
                    if is_public:
                        self.assertEqual(response.mimetype, 'image/png')
                        self.assertEqual(response.data, pixel)
        finally:
            if renamed:
                api('PATCH', '/items/products/'+product['id'], {'name': original_name}, token=admin)
            for file_id in files:
                api('DELETE', '/files/'+file_id, token=admin)
            for item_id in records:
                api('DELETE', '/items/cms_content/'+item_id, token=admin)
            if user:
                api('DELETE', '/users/'+user, token=admin)
            cms._cache = (0, [])
