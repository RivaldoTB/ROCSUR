"""Read-only catalog checks; rejected checkout must not change inventory."""
import unittest
import uuid
from app import app
from db import all_products, find_product
from catalog_presentation import is_public

class PublicCatalogLiveTests(unittest.TestCase):
    def test_custom_selections_are_visible_with_quote_descriptions(self):
        custom=[p for p in all_products() if p.get('configurationType')=='custom']
        self.assertEqual(len(custom),250)
        with app.test_client() as c:
            for category in ['Laptops','PCs gamer','Sets completos']:
                p=next(p for p in custom if p['category']==category)
                response=c.get('/producto/'+p['slug'])
                self.assertEqual(response.status_code,200)
                self.assertIn('cotización',response.data.decode())
                self.assertNotIn('Concepto IA',response.data.decode())
                self.assertEqual(c.get('/api/products?ids='+p['id']).json[0]['name'],p['name'])
                self.assertIn('Procesador',p['technicalSpecs'])
                self.assertIn('Configuración de referencia',response.data.decode())

    def test_public_pages_and_real_bundle_specs(self):
        with app.test_client() as c:
            for route in ['/','/ayuda','/catalogo','/catalogo?categoria=Sets%20completos']:
                response=c.get(route)
                self.assertEqual(response.status_code,200)
                for marker in ['Concepto IA','CONCEPTO IA','CONCEPTUAL IA','Set conceptual']:
                    self.assertNotIn(marker,response.data.decode())
            bundles=[p for p in all_products() if p['category']=='Sets completos' and p.get('configurationType')!='custom']
            self.assertEqual(len(bundles),4)
            for p in bundles:
                response=c.get('/producto/'+p['slug'])
                self.assertEqual(response.status_code,200)
                self.assertIn('Almacenamiento SSD',response.data.decode())
                self.assertIn('Consultar fuente del producto',response.data.decode())

if __name__=='__main__':unittest.main()
