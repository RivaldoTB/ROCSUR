import unittest
from werkzeug.test import Client
from werkzeug.wrappers import Response
from deployment.proxy_headers import TrustedPagesProxy

KEY='test-key-used-only-by-unit-tests-1234567890'
class ProxyTests(unittest.TestCase):
 def make(self):
  def app(env,start):
   response=Response(env['HTTP_HOST']+'|'+env['wsgi.url_scheme']+'|'+str('HTTP_X_ROCSUR_ORIGIN_KEY' in env))
   return response(env,start)
  return Client(TrustedPagesProxy(app,'https://rocsur.pages.dev',KEY),Response)
 def test_cannot_spoof_proxy_host_without_key(self):
  r=self.make().get('/gestion',headers={'X-Forwarded-Host':'rocsur.pages.dev','X-Rocsur-Origin-Key':'wrong'})
  self.assertEqual(r.status_code,403)
 def test_valid_key_preserves_public_origin_for_csrf(self):
  r=self.make().post('/api/orders',headers={'X-Rocsur-Origin-Key':KEY,'Host':'backend.example','X-Forwarded-Host':'attacker.invalid','X-Forwarded-Proto':'http'})
  self.assertEqual(r.status_code,200);self.assertEqual(r.text,'rocsur.pages.dev|https|False')
 def test_bad_configuration_is_rejected(self):
  for url in ['http://example.com','https://user:pass@example.com','https://example.com/path']:
   with self.assertRaises(ValueError):TrustedPagesProxy(lambda e,s:[],url,KEY)
  with self.assertRaises(ValueError):TrustedPagesProxy(lambda e,s:[],'https://rocsur.pages.dev','short')

 def test_client_ip_is_only_accepted_from_authenticated_gateway(self):
  def app(env,start):return Response(env.get('REMOTE_ADDR','none'))(env,start)
  c=Client(TrustedPagesProxy(app,'https://rocsur.pages.dev',KEY),Response)
  r=c.get('/',headers={'X-Rocsur-Origin-Key':KEY,'X-Rocsur-Client-IP':'203.0.113.7'})
  self.assertEqual(r.text,'203.0.113.7')
  r=c.get('/healthz',headers={'X-Rocsur-Client-IP':'203.0.113.7'})
  self.assertNotEqual(r.text,'203.0.113.7')
