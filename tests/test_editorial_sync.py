import copy
import json
import unittest
from pathlib import Path
from catalog_presentation import public_product
from deployment.ec2.sync_editorial_catalog import materialize, editorial_digest, commerce_digest

class EditorialSyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=json.loads((Path(__file__).resolve().parents[1]/'data/catalog.json').read_text(encoding='utf8'))

    def test_materialization_is_idempotent_and_preserves_commercial_values(self):
        before=copy.deepcopy(self.rows)
        saved=[materialize(p) for p in self.rows]
        self.assertEqual(len(saved),2303)
        self.assertEqual(sum(p.get('configurationType')=='custom' for p in saved),250)
        self.assertEqual(saved,[materialize(p) for p in saved])
        self.assertEqual(self.rows,before)
        for old,new in zip(before,saved):
            for key in ['id','slug','price','originalPrice','stock']:
                self.assertEqual(old.get(key),new.get(key))
        self.assertNotIn('Concepto IA',json.dumps(saved,ensure_ascii=False))

    def test_directus_edits_are_not_overwritten_by_presentation_rules(self):
        p=materialize(next(p for p in self.rows if '83NN0058LM' in p['name']))
        p['name']='Lenovo · título editorial actualizado'
        p['description']='Descripción actualizada desde Directus.'
        p['specs']['Sistema operativo']='Windows 11 Home con licencia incluida en esta oferta'
        shown=public_product(p)
        self.assertEqual(shown['name'],p['name'])
        self.assertEqual(shown['description'],p['description'])
        self.assertEqual(shown['technicalSpecs']['Sistema operativo'],p['specs']['Sistema operativo'])
        custom=materialize(next(p for p in self.rows if p.get('configurationType')=='custom' or p.get('specs',{}).get('Origen')=='Concepto IA'))
        custom['description']='Nueva descripción editorial del comercio.'
        shown=public_product(custom)
        self.assertEqual(shown['description'],custom['description'])
        self.assertNotIn('descriptionSections',shown)

    def test_editorial_digest_ignores_commerce_but_detects_copy_changes(self):
        p=materialize(self.rows[0]);changed=copy.deepcopy(p)
        changed.update(stock=99,price=123456)
        self.assertEqual(editorial_digest([p]),editorial_digest([changed]))
        changed['description']='Actualizado'
        self.assertNotEqual(editorial_digest([p]),editorial_digest([changed]))
        row=dict(id='p',slug='p',price=100,original_price=None,stock=2,position=1)
        self.assertNotEqual(commerce_digest([row]),commerce_digest([{**row,'stock':1}]))

if __name__=='__main__':unittest.main()
