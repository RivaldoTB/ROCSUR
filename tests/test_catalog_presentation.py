import copy
import json
import unittest
from pathlib import Path
from catalog_presentation import public_product, technical_specs, COMPLETE_SETS

class PublicCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=json.loads((Path(__file__).resolve().parents[1]/'data/catalog.json').read_text(encoding='utf8'))

    def test_custom_selections_are_restored_without_changing_source(self):
        before=copy.deepcopy(self.rows)
        public=[r for p in self.rows if (r:=public_product(p)) is not None]
        self.assertEqual(len(public),len(self.rows))
        custom=[p for p in public if p.get("configurationType")=="custom"]
        self.assertEqual(len(custom),250)
        for p in custom:
            self.assertIn("cotización",p["description"])
            self.assertIn("Procesador",p["technicalSpecs"])
            self.assertGreaterEqual(len(p["descriptionSections"]),4)
            self.assertIn("referencia",p["specs"]["Modalidad"])
            self.assertNotIn("generada con IA",p["description"])
            self.assertNotIn("Concepto IA",json.dumps(p,ensure_ascii=False))
        self.assertEqual(self.rows,before)
        self.assertFalse(any(p['specs'].get('Origen')=='Concepto IA' for p in public))
        for p in public:
            original=next(r for r in self.rows if r['id']==p['id'])
            self.assertEqual((p['price'],p['stock'],p['id']), (original['price'],original['stock'],original['id']))

    def test_complete_bundles_retain_declared_components(self):
        bundles=[public_product(p) for p in self.rows if p['id'] in COMPLETE_SETS]
        self.assertEqual(len(bundles),4)
        for p in bundles:
            self.assertEqual(p['category'],'Sets completos')
            self.assertIn('Monitor',p['technicalSpecs']['Incluye'])
            self.assertIn('Almacenamiento SSD',p['technicalSpecs'])
            self.assertTrue(p['sourceUrl'].startswith('https://www.coolbox.pe/'))
            self.assertNotIn('Gráficos',p['technicalSpecs'])

    def test_no_specs_borrowed_from_another_sku(self):
        p={'name':'Laptop MSI Katana 15 HX i7-14650HX, 16 GB RAM, 512 GB SSD, RTX 5060 8 GB','specs':{}}
        specs=technical_specs(p)
        self.assertEqual(specs['Memoria RAM'],'16 GB RAM')
        self.assertEqual(specs['Gráficos'],'RTX 5060 8 GB')
        self.assertNotIn('Frecuencia de pantalla',specs)
        self.assertNotIn('Sistema operativo',specs)
        self.assertEqual(technical_specs({'name':'Monitor ASUS','specs':{}}),{})

    def test_lenovo_factory_os_is_not_replaced_by_an_unlicensed_windows_claim(self):
        original=next(p for p in self.rows if '83NN0058LM' in p['name'])
        p=public_product(original)
        self.assertIn('Sin sistema operativo de fábrica',p['technicalSpecs']['Sistema operativo'])
        self.assertIn('Windows no incluido',p['technicalSpecs']['Sistema operativo'])
        self.assertIn('240 Hz',p['technicalSpecs']['Frecuencia de pantalla'])
        self.assertIn('cotizar por separado',p['description'])
        self.assertNotIn('sin Sistema Operativo',p['name'])

    def test_source_link_rejects_non_https(self):
        p={'name':'Monitor ASUS','specs':{'Fuente':'javascript:alert(1)'}}
        self.assertEqual(public_product(p)['sourceUrl'],'')

if __name__=='__main__':unittest.main()
