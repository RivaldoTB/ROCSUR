import unittest
from app import app,filtered,features
from db import all_products
from branding import collections,brand_key,identity

class BrandTests(unittest.TestCase):
 def test_families_and_selected_equipment(self):
  products=all_products();groups=collections(products)
  self.assertEqual(sum(g['count'] for g in groups),len(products))
  self.assertEqual(len({g['key'] for g in groups}),len(groups))
  for g in groups:
   self.assertEqual(brand_key(g['product']['brand']),g['key'])
  msi=next(g for g in groups if g['key']=='msi')
  self.assertIn('Katana 15 HX',msi['product']['name'])
  self.assertIn('i7-14650HX',features(msi['product'],4))
  self.assertTrue(identity(msi['product'])['logo'].endswith('/msi.svg'))
  with app.test_request_context('/catalogo?grupo_marca=hp'):
   result=filtered(products)
   self.assertTrue(result)
   self.assertTrue(all(brand_key(p['brand'])=='hp' for p in result))
  bundles=[p for p in products if p['category']=='Sets completos' and p.get('configurationType')!='custom']
  self.assertTrue(bundles)
  self.assertTrue(all('Monitor' in p['technicalSpecs']['Incluye'] for p in bundles))
 def test_brand_endpoint_and_override(self):
  with app.test_client() as c:
   r=c.get('/api/brand-showcase/lenovo');self.assertEqual(r.status_code,200)
   self.assertIn('Legion Pro 5',r.json['html']);self.assertIn('lenovo.svg',r.json['html'])
   self.assertEqual(c.get('/api/brand-showcase/unknown-brand').status_code,404)
  with app.test_request_context('/catalogo?grupo_marca=hp&marca=MSI'):
   result=filtered(all_products());self.assertTrue(result)
   self.assertTrue(all(p['brand'].casefold()=='msi' for p in result))
 def test_catalog_ads_match_filters_and_empty_results(self):
  from flask import template_rendered
  captured=[]
  def rendered(sender,template,context,**extra):
   if template.name=='catalog.html':captured.append(context)
  template_rendered.connect(rendered,app)
  try:
   with app.test_client() as c:
    self.assertEqual(c.get('/catalogo?marca=MSI').status_code,200)
    ads=captured[-1]['ad_products'];self.assertTrue(ads)
    self.assertTrue(all(p['brand'].casefold()=='msi' and p['stock']>0 and p['specs'].get('Origen')!='Concepto IA' for p in ads))
    self.assertEqual(len({p['id'] for p in ads}),len(ads))
    sets=c.get('/catalogo?categoria=Sets%20completos')
    ads=captured[-1]['ad_products'];self.assertTrue(ads)
    self.assertTrue(all(p['category']=='Sets completos' and p['stock']>0 for p in ads))
    self.assertGreater(len({p['brand'] for p in ads}),1)
    self.assertNotIn('Concepto IA',sets.data.decode())
    self.assertIn('5700G',sets.data.decode())
    c.get('/catalogo?categoria=Sets%20completos&marca=MSI')
    self.assertTrue(captured[-1]['ad_products'])
    self.assertTrue(all(p['brand']=='MSI' and p.get('configurationType')=='custom' for p in captured[-1]['ad_products']))
    r=c.get('/catalogo?q=nonexistent-product-xyz987654')
    self.assertEqual(r.status_code,200);self.assertEqual(captured[-1]['ad_products'],[])
    self.assertNotIn('class="catalog-ad-zone"',r.data.decode())
  finally:template_rendered.disconnect(rendered,app)
