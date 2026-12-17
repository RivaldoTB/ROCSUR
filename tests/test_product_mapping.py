import unittest
from db import product


class ProductMappingTests(unittest.TestCase):
    def test_editorial_columns_and_commerce_values_override_stale_payload(self):
        payload = {'name': 'Old name', 'brand': 'Old brand', 'price': 1,
                   'stock': 999, 'specs': {'RAM': '32 GB'}, 'image': '/static/pc.webp'}
        row = {'id': 'p1', 'slug': 'new-name', 'name': 'New name', 'brand': 'MSI',
               'category': 'PCs gamer', 'price': 429900, 'original_price': 459900,
               'stock': 3, 'payload': payload}
        mapped = product(row)
        self.assertEqual(mapped['name'], 'New name')
        self.assertEqual(mapped['brand'], 'MSI')
        self.assertEqual(mapped['price'], 429900)
        self.assertEqual(mapped['stock'], 3)
        self.assertEqual(mapped['specs'], {'RAM': '32 GB'})
        self.assertEqual(mapped['image'], '/static/pc.webp')
        self.assertEqual(payload['name'], 'Old name')
        self.assertEqual(payload['stock'], 999)

    def test_missing_product(self):
        self.assertIsNone(product(None))

    def test_invalid_editorial_json_cannot_break_product_rendering(self):
        row={'id':'p','slug':'p','name':'PC','brand':'MSI','category':'PCs gamer',
             'price':100,'original_price':None,'stock':1,'payload':{'specs':{'RAM':32},'image':'javascript:alert(1)'}}
        mapped=product(row)
        self.assertEqual(mapped['specs'],{'RAM':'32'})
        self.assertEqual(mapped['image'],'/static/images/monitor.webp')
        row['payload']=[]
        self.assertEqual(product(row)['specs'],{})
