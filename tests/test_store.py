"""Integration tests against the configured MySQL database; changes are restored."""
import json,os,re,sys,uuid,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import app
from db import connect,all_products,find_product

class StoreTests(unittest.TestCase):
    def token(self,c,url='/'):
        r=c.get(url)
        return re.search(rb'name="csrf-token" content="([^"]+)"',r.data).group(1).decode()

    def test_mysql_checkout_admin_and_concurrency(self):
        app.config['TESTING']=True
        p=next(p for p in all_products() if p['stock']>3)
        order_ids=[]
        with connect() as db,db.cursor() as cur:
            cur.execute('SELECT * FROM products WHERE id=%s',(p['id'],));original=cur.fetchone()
        customer=dict(name='Prueba técnica temporal',email='mysql-test@example.invalid',phone='900000000',address='Dirección de prueba',district='Prueba',city='Lima')
        try:
            with app.test_client() as c:
                token=self.token(c);headers={'X-CSRF-Token':token}
                self.assertEqual(c.get('/api/admin/export').status_code,401)
                self.assertEqual(c.post('/api/orders',json={}).status_code,403)
                self.assertEqual(c.post('/gestion',data={'csrf':token,'password':os.environ['ADMIN_PASSWORD']}).status_code,302)
                token=self.token(c,'/gestion');headers={'X-CSRF-Token':token}
                d=dict(id=p['id'],price=149900,originalPrice=169900,stock=2,reference=True)
                self.assertEqual(c.patch('/api/admin/products',json=d,headers=headers).status_code,200)
                self.assertEqual(find_product(p['slug'])['stock'],2)
                self.assertEqual(c.patch('/api/admin/products',json={**d,'stock':-1},headers=headers).status_code,400)
                request_id=str(uuid.uuid4());order_ids.append(request_id)
                payload=dict(requestId=request_id,customer=customer,items=[{'productId':p['id'],'quantity':1}],paymentMethod='plin')
                result=c.post('/api/orders',json=payload,headers=headers)
                self.assertEqual(result.status_code,201,result.data);order=result.json
                self.assertEqual(c.post('/api/orders',json=payload,headers=headers).status_code,200)
                self.assertEqual(find_product(p['slug'])['stock'],1)
                self.assertEqual(c.post('/api/order-status',json={'orderNumber':order['orderNumber'],'email':'wrong@example.invalid'},headers=headers).status_code,404)
                self.assertEqual(c.post('/api/order-status',json={'orderNumber':order['orderNumber'],'email':customer['email']},headers=headers).json['total'],149900)
                self.assertEqual(c.get('/pedido/'+request_id).status_code,200)
                for _ in range(2):self.assertEqual(c.patch('/api/admin/orders',json={'id':request_id,'status':'cancelado'},headers=headers).status_code,200)
                self.assertEqual(find_product(p['slug'])['stock'],2)
                self.assertEqual(c.patch('/api/admin/orders',json={'id':request_id,'status':'confirmado'},headers=headers).status_code,409)
                self.assertEqual(c.patch('/api/admin/products',json={**d,'stock':1},headers=headers).status_code,200)
                def competing_order(_):
                    with app.test_client() as cc:
                        tok=self.token(cc);oid=str(uuid.uuid4());order_ids.append(oid)
                        r=cc.post('/api/orders',json={**payload,'requestId':oid},headers={'X-CSRF-Token':tok})
                        return r.status_code
                with ThreadPoolExecutor(2) as executor:codes=list(executor.map(competing_order,range(2)))
                self.assertEqual(sorted(codes),[201,409])
                self.assertEqual(find_product(p['slug'])['stock'],0)
                self.assertEqual(c.post('/api/reviews',json={'productId':p['id'],'rating':0},headers=headers).status_code,400)
                self.assertIn(p['name'],c.get('/catalogo?marca='+p['brand']).data.decode())
                self.assertEqual(len(c.get('/api/products?ids='+p['id']).json),1)
        finally:
            with connect() as db,db.cursor() as cur:
                for oid in order_ids:cur.execute("DELETE FROM orders WHERE id=%s AND JSON_UNQUOTE(JSON_EXTRACT(customer,'$.email'))=%s",(oid,customer['email']))
                cur.execute('UPDATE products SET price=%s,original_price=%s,stock=%s,payload=%s WHERE id=%s',(original['price'],original['original_price'],original['stock'],original['payload'],p['id']));db.commit()

    def test_templates_and_media(self):
        with app.test_client() as c:
            for url in ['/','/catalogo','/disponibilidad','/checkout','/mis-pedidos','/gestion','/favoritos','/comparar','/arma-tu-setup','/ayuda']:
                self.assertEqual(c.get(url).status_code,200,url)
            html=c.get('/').data
            self.assertNotIn(b'_next/',html)
            self.assertNotIn(b'Vista r\xc3\xa1pida',html)
            self.assertGreaterEqual(html.count(b'class="product-card"'),80)
            for path in ['/static/shop.js','/static/style.css']:
                with c.get(path) as response:self.assertEqual(response.status_code,200)

    def test_search_facets_and_fragments(self):
        from urllib.parse import urlencode
        with app.test_client() as c:
            data=c.get('/api/products?'+urlencode({'q':'Ásús monitor','min':300,'max':1000,'stock':'disponible','orden':'precio'})).json
            self.assertTrue(data)
            self.assertEqual([p['price'] for p in data],sorted(p['price'] for p in data))
            for p in data:
                self.assertIn('asus',(p['name']+' '+p['brand']).lower())
                self.assertIn('monitor',(p['name']+' '+p['category']).lower())
                self.assertTrue(30000<=p['price']<=100000 and p['stock']>0)
            concepts=c.get('/api/products?origen=concepto').json
            self.assertEqual(len(concepts),0)
            self.assertTrue(all(p['specs']['Origen']=='Concepto IA' for p in concepts))
            data=c.get('/fragmentos/productos?'+urlencode({'categoria':'Sets completos','marca':'AMD'})).json
            self.assertEqual(data['count'],3)
            self.assertEqual(data['html'].count('class="product-card"'),3)
            r=c.get('/catalogo?marca=MSI&min=1000&max=5000')
            self.assertIn('Desde S/',r.data.decode())
            token=self.token(c)
            self.assertEqual(c.post('/api/orders',json=[],headers={'X-CSRF-Token':token}).status_code,400)

    def test_editorial_selection_and_no_discount_fallback(self):
        from flask import template_rendered
        from unittest.mock import patch
        captured=[]
        def rendered(sender,template,context,**extra):
            if template.name=='home.html':captured.append(context)
        template_rendered.connect(rendered,app)
        try:
            with app.test_client() as c:
                self.assertEqual(c.get('/').status_code,200)
                ctx=captured[-1]
                self.assertEqual(len(ctx['spotlight']),2)
                for key,_,items in ctx['radar']:
                    self.assertLessEqual(len(items),8)
                    self.assertEqual(len(items),len({p['id'] for p in items}))
                    self.assertTrue(all(p['stock']>0 for p in items))
                    if key=='discounts':self.assertTrue(all(p['originalPrice']>p['price'] for p in items))
                unavailable=[{**p,'stock':0,'originalPrice':None} for p in all_products()]
                with patch('app.all_products',return_value=unavailable):
                    r=c.get('/')
                    self.assertEqual(r.status_code,200)
                    self.assertNotIn('−0%',r.data.decode())
                    self.assertIn('Explorar todo el catálogo',r.data.decode())
        finally:template_rendered.disconnect(rendered,app)

    def test_merchandising_admin_and_catalog_integrity(self):
        import copy,hashlib
        from merchandising import ensure_table
        from app import features
        ensure_table()
        before=hashlib.sha256(json.dumps(all_products(),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        with connect() as db,db.cursor() as cur:
            cur.execute("SELECT payload FROM storefront_settings WHERE setting_key='home_merchandising'")
            original=cur.fetchone()
        try:
            with app.test_client() as c:
                self.assertEqual(c.get('/api/admin/merchandising').status_code,401)
                token=self.token(c)
                self.assertEqual(c.post('/gestion',data={'csrf':token,'password':os.environ['ADMIN_PASSWORD']}).status_code,302)
                token=self.token(c,'/gestion');headers={'X-CSRF-Token':token}
                settings=c.get('/api/admin/merchandising').json
                changed=copy.deepcopy(settings);changed['campaigns'][0]['title']='Prueba temporal de campaña';changed['featured_ids'].reverse()
                self.assertEqual(c.put('/api/admin/merchandising',json=changed,headers=headers).status_code,200)
                self.assertEqual(c.get('/api/admin/merchandising').json,changed)
                self.assertIn('Destacados <em>ROCSUR.',c.get('/').data.decode())
                broken=copy.deepcopy(changed);broken['campaigns'][0]['productId']='missing-product'
                self.assertEqual(c.put('/api/admin/merchandising',json=broken,headers=headers).status_code,400)
                broken=copy.deepcopy(changed);broken['campaigns'][0]['link']='javascript:alert(1)'
                self.assertEqual(c.put('/api/admin/merchandising',json=broken,headers=headers).status_code,400)
                broken=copy.deepcopy(changed);broken['featured_ids']*=2
                self.assertEqual(c.put('/api/admin/merchandising',json=broken,headers=headers).status_code,400)
                broken=copy.deepcopy(changed);broken['campaigns'][0]['title']='<script>window.bad=1</script>'
                self.assertEqual(c.put('/api/admin/merchandising',json=broken,headers=headers).status_code,200)
                html=c.get('/').data.decode()
                self.assertNotIn('<script>window.bad=1</script>',html)
                self.assertNotIn('RGB',features({'category':'Componentes','name':'Non-RGB PWM fan','specs':{}}))
                self.assertTrue(all(p['category'] in ['Periféricos','Mouse','Teclados','Audio','Accesorios gaming'] for p in c.get('/api/products?familia=perifericos').json))
        finally:
            with connect() as db,db.cursor() as cur:
                if original:cur.execute("UPDATE storefront_settings SET payload=%s WHERE setting_key='home_merchandising'",(original['payload'],))
                else:cur.execute("DELETE FROM storefront_settings WHERE setting_key='home_merchandising'")
                db.commit()
        after=hashlib.sha256(json.dumps(all_products(),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(before,after)

if __name__=='__main__':unittest.main(verbosity=2)
