import csv, io, json, os, re, secrets, time, uuid, unicodedata
from collections import defaultdict
from datetime import timedelta
from functools import wraps
from urllib.parse import urlencode, urlparse
from xml.sax.saxutils import escape as xml_escape
from flask import Flask, render_template, request, session, jsonify, abort, g, Response, redirect
from werkzeug.security import check_password_hash, generate_password_hash
from db import ROOT, connect, all_products, find_product, product as product_record, read_ads, setup_ads, advertised_discounts, advertised_price
from catalog_presentation import is_public, technical_specs, public_product
from merchandising import storefront,read_settings,save_settings,navigation_assets
from branding import collections as brand_collections,identity as brand_identity,brand_key,quality
import mercado_pago

app=Flask(__name__)
app.config.update(SECRET_KEY=os.environ['SECRET_KEY'],MAX_CONTENT_LENGTH=128*1024,
 CHATBOT_ENABLED=os.getenv('CHATBOT_ENABLED')=='1',
 SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict',
 SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE')=='1',PERMANENT_SESSION_LIFETIME=timedelta(hours=8))
ADMIN_HASH=generate_password_hash(os.environ['ADMIN_PASSWORD'])
attempts=defaultdict(list)

def money(value): return f'S/ {value/100:,.2f}'
def image(p): return p['image'].replace('/catalog-assets/','/catalog-thumbs/')
def asset(path): return '/static/'+path.lstrip('/')
def features(p,limit=3):
    specs=technical_specs(p)
    structured=[specs[k] for k in ['Procesador','Gráficos','Memoria RAM','Almacenamiento SSD','Pantalla / monitor','Frecuencia de pantalla','Incluye'] if k in specs]
    if structured: return structured[:limit]
    text=p['name']+' '+' '.join(p.get('specs',{}).values())
    patterns=[r'RTX\s*\d{4}(?:\s*Ti)?',r'Ryzen\s*(?:AI\s*)?[3579](?:[ -]+\d{3,5}\w*)?',r'(?:Core\s*(?:Ultra\s*)?i?[3579]|i[3579])(?:[ -]+\d{3,5}\w*)?',r'\d+\s*GB\s*(?:RAM|DDR\d|LPDDR\w*)',r'\d+\s*(?:TB|GB)\s*SSD',r'SSD\s*\d+\s*(?:TB|GB)',r'\d{2,3}\s*Hz',r'\b(?:QD-|W)?OLED\b',r'\b[245]K\b',r'\bIPS\b',r'\d{2}(?:\.\d)?\s*(?:Inch|pulgadas|[\"\u2033])',r'\bM[1-9](?:\s*(?:Pro|Max|Ultra))?\b',r'Bluetooth',r'USB-C',r'\bTKL\b',r'(?<!non-)(?<!non )(?<!sin )(?<!no )\bRGB\b']
    result=[]
    for pattern in patterns:
        hit=re.search(pattern,text,re.I)
        if hit and hit.group().upper() not in [x.upper() for x in result]: result.append(hit.group())
    return result[:limit] or [p['brand'],p['category']][:limit]

@app.context_processor
def context():
    if 'csrf' not in session: session['csrf']=secrets.token_hex(32)
    return dict(money=money,image=image,asset=asset,features=features,csrf=session['csrf'],
        wa='https://wa.me/51950407244',title='Rocsur · Tu siguiente nivel',nav_images=navigation_assets(),brand_identity=brand_identity,
        mp_enabled=mercado_pago.enabled(), mp_test=mercado_pago.test_mode())

@app.before_request
def protect():
    if request.method in ('POST','PATCH','DELETE','PUT'):
        if request.endpoint == 'mercado_pago_webhook':
            return
        if request.endpoint=='customer_chat.tools':
            from customer_chat import verify_tool_request
            verify_tool_request()
            return
        if request.is_json and not isinstance(request.get_json(silent=True),dict): abort(400)
        origin=request.headers.get('Origin')
        if origin and urlparse(origin).netloc!=request.host: abort(403)
        token=request.headers.get('X-CSRF-Token') or request.form.get('csrf','')
        if not session.get('csrf') or not secrets.compare_digest(token,session['csrf']): abort(403)

@app.after_request
def security(response):
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    if request.path.startswith(('/api/','/gestion','/pedido/')): response.headers['Cache-Control']='no-store'
    return response

def limited(key,limit=12):
    now=time.time(); k=(request.remote_addr,key)
    attempts[k]=[t for t in attempts[k] if t>now-900]
    if len(attempts[k])>=limit: abort(429)
    attempts[k].append(now)

def admin(fn):
    @wraps(fn)
    def check(*args,**kw):
        if not session.get('admin'): abort(401)
        return fn(*args,**kw)
    return check

def filtered(products):
    def normalized(value):
        return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold()) if not unicodedata.combining(c))
    a=request.args; terms=normalized(a.get('q','')).split()
    rows=[p for p in products if all(term in normalized(p['name']+' '+p['brand']+' '+p['category']) for term in terms)
      and (not a.get('categoria') or p['category']==a['categoria'])
      and (not a.get('marca') or p['brand'].casefold()==a['marca'].casefold())
      and (not a.get('ofertas') or (p.get('originalPrice') or 0)>p['price'])
      and (not a.get('stock') or (p['stock']==0 if a['stock']=='agotado' else 0<p['stock']<=5 if a['stock']=='bajo' else p['stock']>0))
      and (not a.get('origen') or (p['specs'].get('Origen')=='Concepto IA')==(a['origen']=='concepto'))]
    if a.get('familia')=='perifericos' and not a.get('categoria'):
        rows=[p for p in rows if p['category'] in ['Periféricos','Mouse','Teclados','Audio','Accesorios gaming']]
    if a.get('grupo_marca') and not a.get('marca'):
        rows=[p for p in rows if brand_key(p['brand'])==a['grupo_marca']]
    try:
        if a.get('max'): rows=[p for p in rows if p['price']<=int(a['max'])*100]
        if a.get('min'): rows=[p for p in rows if p['price']>=int(a['min'])*100]
    except ValueError: pass
    order=a.get('orden')
    if order=='precio': rows.sort(key=lambda p:p['price'])
    if order=='precio-desc': rows.sort(key=lambda p:p['price'],reverse=True)
    if order=='descuento': rows.sort(key=lambda p:1-p['price']/p['originalPrice'] if p.get('originalPrice') else 0,reverse=True)
    return rows

@app.get('/arma-tu-setup')
def builder():
    return render_template('builder.html',title='Arma tu setup · Rocsur')

@app.get('/ayuda')
def help_page():
    return render_template('help.html',title='Centro de ayuda · Rocsur')

@app.get('/fragmentos/productos')
def product_fragment():
    rows=filtered(all_products())
    return jsonify(html=render_template('cards.html',products=rows[:20]),count=len(rows))

@app.get('/')
def home():
    with connect() as db, db.cursor() as cursor:
        ads = read_ads(cursor)
    products=all_products(ads=ads); shelves=[];brand_groups=brand_collections(products)
    eligible = {p['id']: p for p in products if p['stock'] > 0 and p['price'] > 0 and p['category'] == 'Sets completos'}
    g.setup_offers = {key: {**eligible[ad['product_id']], 'adTitle': ad['title']}
                      for key, ad in setup_ads(ads).items() if ad['product_id'] in eligible}
    for category in ['Sets completos','Laptops','PCs gamer']:
        candidates=[p for p in products if p['category']==category]
        selected=[]
        for family in ['asus','msi','lenovo','hp','acer']:
            family_items=sorted([p for p in candidates if p['brand'].casefold().startswith(family)],key=quality,reverse=True)
            selected.extend(family_items[:4])
        selected.extend([p for p in candidates if p not in selected])
        shelves.append((category,selected[:20]))
    deals=[p for p in products if p['stock']>0 and (p.get('originalPrice') or 0)>p['price']]
    max_discount=max((round((1-p['price']/p['originalPrice'])*100) for p in deals),default=0)
    # Editorial selections, not a fabricated sales or popularity ranking.
    def balanced(pool):
        result=[]
        for category in ['Sets completos','Laptops','Monitores','Mouse','Teclados','Audio','PCs gamer','Componentes']:
            match=next((p for p in pool if p['category']==category),None)
            if match: result.append(match)
        for p in pool:
            if len(result)>=8: break
            if p not in result: result.append(p)
        return result[:8]
    ranked_deals=sorted(deals,key=lambda p:1-p['price']/p['originalPrice'],reverse=True)
    radar=[('discounts','En descuento',balanced(ranked_deals)),
           ('selection','Selección Rocsur',balanced([p for p in products if p['stock']>0])),
           ('designs','Gaming y rendimiento',balanced([p for p in products if p['stock']>0 and p['category'] in ['PCs gamer','Laptops','Sets completos']])),
           ('peripherals','Periféricos',balanced([p for p in ranked_deals if p['category'] in ['Mouse','Teclados','Audio','Monitores']]))]
    spotlight=[]
    for category,brand in [('Sets completos','ASUS ROG'),('Laptops','ASUS')]:
        candidates=[p for p in deals if p['category']==category and p['brand']==brand]
        if category=='Laptops':
            candidates.sort(key=lambda p:(p['specs'].get('Origen')=='Concepto IA',not any(term in p['name'].casefold() for term in ['gamer','tuf','rog','rtx'])))
        candidates+= [p for p in products if p['category']==category and p['stock']>0]
        candidates+= [p for p in products if p['category']==category]
        if candidates: spotlight.append(candidates[0])
    campaigns,curated=storefront(products)
    featured_tabs=[('all','Todo',curated)]
    for key,label,categories in [('computers','Computadoras',['PCs gamer','Sets completos']),('laptops','Laptops',['Laptops']),('monitors','Monitores',['Monitores']),('components','Componentes',['Componentes']),('peripherals','Periféricos',['Periféricos','Mouse','Teclados','Audio'])]:
        featured_tabs.append((key,label,[p for p in curated if p['category'] in categories]))
    by_brand={b['key']:b for b in brand_groups}
    brand_ads=[by_brand[k]['campaign'] for k in ['acer','gigabyte','lenovo','hp','coolermaster','samsung'] if k in by_brand]
    hero_context=dict(radar=radar,spotlight=spotlight,total_products=len(products),campaigns=campaigns,featured_tabs=featured_tabs,featured_title='Destacados ROCSUR',brand_groups=brand_groups,brand_ads=brand_ads,raw_brand_count=len({p['brand'] for p in products}))
    return render_template('home.html',**hero_context,shelves=shelves,featured=next((p for p in products if p['category']=='Sets completos' and 'Valorant' in p['name'] and p['brand']=='ASUS ROG'),shelves[0][1][0]),deals=deals[:8],max_discount=max_discount,varied=[p for p in products if p['category'] not in ['Sets completos','Laptops','PCs gamer']][:12],shelf_brands={category:sorted({p['brand'] for p in products if p['category']==category},key=lambda name:(next((i for i,family in enumerate(['asus','msi','lenovo','hp','acer']) if name.casefold().startswith(family)),99),name))[:8] for category,_ in shelves},category_images={cat:next((p['image'] for p in products if p['category']==cat),products[0]['image']) for cat in ['Sets completos','Laptops','PCs gamer','Monitores','Teclados','Mouse']})

@app.get('/catalogo')
@app.get('/disponibilidad')
def catalog():
    with connect() as db, db.cursor() as cursor:
        ads = read_ads(cursor)
    products=all_products(ads=ads); rows=filtered(products)
    try: page=max(1,int(request.args.get('pagina',1)))
    except ValueError: page=1
    pages=max(1,(len(rows)+23)//24); page=min(page,pages)
    def page_url(n):
        args=request.args.to_dict();args['pagina']=n
        return request.path+'?'+urlencode(args)
    def without_filter(key):
        args=request.args.to_dict();args.pop(key,None);args.pop('pagina',None)
        return request.path+('?' + urlencode(args) if args else '')
    campaigns,_=storefront(products)
    promo_key='offers' if request.args.get('ofertas') else 'laptops' if request.args.get('categoria')=='Laptops' else 'computers'
    promo_campaign=next((c for c in campaigns if c['key']==promo_key),campaigns[0] if campaigns else None)
    selected_brand=next((b for b in brand_collections(products) if b['key']==request.args.get('grupo_marca')),None) if request.args.get('grupo_marca') and not request.args.get('marca') else None
    if selected_brand:promo_campaign=selected_brand['campaign']
    ad_pool=sorted([p for p in rows if p['stock']>0 and (p['specs'].get('Origen')!='Concepto IA' or p['category']=='Sets completos')],key=quality,reverse=True)
    ad_products=[];ad_brands=set()
    for p in ad_pool:
        if brand_key(p['brand']) not in ad_brands:ad_products.append(p);ad_brands.add(brand_key(p['brand']))
        if len(ad_products)==6:break
    for p in ad_pool:
        if len(ad_products)>=6:break
        if p not in ad_products:ad_products.append(p)
    placement = request.args.get('categoria') or ('familia:perifericos' if request.args.get('familia') == 'perifericos' else 'catalogo')
    rules = [ad for ad in ads if ad['placement'] == placement]
    manual = [ad for ad in rules if ad['product_id']]
    if manual:
        available = {p['id']: p for p in rows if p['stock'] > 0 and p['price'] > 0}
        selected = {}
        for ad in manual:
            pid = ad['product_id']
            if pid in available and pid not in selected:
                selected[pid] = {**available[pid], 'adTitle': ad['title']}
        ad_products = list(selected.values())[:6]
    elif not rules:
        ad_products = []
    return render_template('catalog.html',products=rows[(page-1)*24:page*24],count=len(rows),page=page,pages=pages,page_url=page_url,campaigns=campaigns,promo_campaign=promo_campaign,brand_family_name=selected_brand['name'] if selected_brand else None,ad_products=ad_products,
      categories=sorted({p['category'] for p in products}),brands=sorted({p['brand'] for p in products if not request.args.get('categoria') or p['category']==request.args['categoria']}),without_filter=without_filter,
      availability=request.path=='/disponibilidad',stats={'available':sum(p['stock']>0 for p in products),'low':sum(0<p['stock']<=5 for p in products),'out':sum(p['stock']==0 for p in products),'deals':sum(p['stock']>0 and (p.get('originalPrice') or 0)>p['price'] for p in products)})

@app.get('/api/brand-showcase/<key>')
def brand_showcase(key):
    group=next((b for b in brand_collections(all_products()) if b['key']==key),None)
    if not group:abort(404)
    return jsonify(html=render_template('brand-stage.html',group=group),name=group['name'],count=group['count'],key=group['key'])

@app.get('/producto/<slug>')
def detail(slug):
    p=find_product(slug)
    if not p: abort(404)
    with connect() as db,db.cursor() as c:
        setup_key = next((key for key, ad in setup_ads(read_ads(c)).items() if ad['product_id'] == p['id']), None)
        c.execute('SELECT author,rating,title,body FROM reviews WHERE product_id=%s ORDER BY created_at DESC',(p['id'],)); reviews=c.fetchall()
    related=[x for x in all_products() if x['category']==p['category'] and x['id']!=p['id']][:4]
    return render_template('product.html',p=p,reviews=reviews,related=related,setup_key=setup_key,title=p['name']+' · Rocsur')

@app.get('/checkout')
@app.get('/mis-pedidos')
@app.get('/favoritos')
@app.get('/comparar')
def utility(): return render_template('utility.html',page=request.path.strip('/'))

@app.get('/pedido/<order_id>')
def order_page(order_id):
    with connect() as db,db.cursor() as c:
        c.execute('SELECT * FROM orders WHERE id=%s',(order_id,)); order=c.fetchone()
        payment = None
        if order and order['payment_method'] == 'mercadopago':
            c.execute('SELECT state FROM mp_checkouts WHERE order_id=%s', (order_id,))
            payment = c.fetchone()
    if not order: abort(404)
    order['items']=json.loads(order['items']); order['customer']=json.loads(order['customer'])
    return render_template('order.html',order=order,payment=payment,
                           payment_error=session.pop('mp_payment_error', None))

@app.post('/pedido/<uuid:order_id>/pago')
def mercado_pago_checkout(order_id):
    if not mercado_pago.enabled(): abort(503)
    limited('mp_checkout', 16)
    try:
        target = mercado_pago.process_order(str(order_id), refresh_only=request.form.get('action') == 'refresh')
    except mercado_pago.PaymentError as exc:
        session['mp_payment_error'] = str(exc)
    else:
        if target:
            return redirect(target, code=303)
    return redirect(f'/pedido/{order_id}', code=303)

@app.post('/api/mercado-pago/webhook')
def mercado_pago_webhook():
    if not mercado_pago.enabled(): abort(503)
    provider_id = request.args.get('data.id')
    if not mercado_pago.valid_signature(request.headers.get('x-signature'),
                                        request.headers.get('x-request-id'), provider_id):
        abort(401)
    try:
        mercado_pago.sync_notification(provider_id)
    except mercado_pago.PaymentError:
        return '', 503
    return '', 200

@app.get('/api/products')
def api_products():
    rows=filtered(all_products())
    if request.args.get('ids'):
        ids=set(request.args['ids'].split(',')[:100]); rows=[p for p in rows if p['id'] in ids]
    if request.args.get('limit'): rows=rows[:min(100,max(1,request.args.get('limit',type=int) or 24))]
    return jsonify(rows)

@app.get('/api/health')
def health():
    with connect() as db,db.cursor() as c:c.execute('SELECT 1')
    return jsonify(status='ok',database='MySQL')

@app.get('/robots.txt')
def robots():
    rules='User-agent: *\nDisallow: /\n'
    if os.getenv('ROCSUR_LIVE')=='1':rules='User-agent: *\nDisallow: /gestion\nDisallow: /checkout\nDisallow: /pedido/\nDisallow: /api/\nSitemap: '+os.getenv('APP_URL','http://127.0.0.1:3000').rstrip('/')+'/sitemap.xml\n'
    return Response(rules,mimetype='text/plain')

@app.get('/sitemap.xml')
def sitemap():
    base=os.getenv('APP_URL','http://127.0.0.1:3000').rstrip('/')
    paths=['/','/catalogo','/disponibilidad']+['/producto/'+p['slug'] for p in all_products()]
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+xml_escape(base+p)+'</loc></url>' for p in paths)+'</urlset>',mimetype='application/xml')

@app.post('/api/orders')
def create_order():
    limited('orders',30); data=request.get_json() or {}
    try: request_id=str(uuid.UUID(data.get('requestId','')))
    except (ValueError,TypeError,AttributeError): return jsonify(error='Solicitud inválida'),400
    customer=data.get('customer',{}); items=data.get('items',[]); method=data.get('paymentMethod')
    if not isinstance(customer,dict) or not isinstance(items,list) or not 1<=len(items)<=50 or method not in ['yape','plin','tarjeta','mercadopago']: return jsonify(error='Revisa los datos del pedido'),400
    if method == 'mercadopago' and not mercado_pago.enabled():
        return jsonify(error='El pago en línea todavía no está disponible.'),503
    test_payment = method == 'mercadopago' and mercado_pago.test_mode()
    for key in ['name','email','phone','address','district','city']:
        if not isinstance(customer.get(key),str) or not 2<=len(customer[key].strip())<=200: return jsonify(error='Completa tus datos de entrega'),400
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',customer['email']): return jsonify(error='Correo inválido'),400
    # Never accept customer-supplied ownership metadata or auto-claim old orders.
    customer.pop('account_id',None)
    if session.get('customer_id'):customer['account_id']=session['customer_id']
    wanted={}
    for item in items:
        if not isinstance(item,dict) or type(item.get('quantity')) is not int or not 1<=item['quantity']<=20 or not isinstance(item.get('productId'),str): return jsonify(error='Cantidad inválida'),400
        pid=item['productId']; wanted[pid]=wanted.get(pid,0)+item['quantity']
        if wanted[pid]>20: return jsonify(error='Máximo 20 unidades por producto'),400
    with connect() as db,db.cursor() as c:
        # Serialize retries with the same request ID, even when products differ.
        c.execute('SELECT GET_LOCK(%s,5) AS acquired',('rocsur:'+request_id,))
        if not c.fetchone()['acquired']: return jsonify(error='Vuelve a intentarlo'),409
        try:
            c.execute('SELECT id,order_number,customer,payment_method FROM orders WHERE id=%s',(request_id,)); existing=c.fetchone()
            if existing:
                stored=json.loads(existing['customer'])
                if stored['email'].casefold()!=customer['email'].casefold() or existing['payment_method']!=method: return jsonify(error='Solicitud ya utilizada'),409
                return jsonify(id=existing['id'],orderNumber=existing['order_number'])
            cart=[]; subtotal=0
            active_offers = advertised_discounts(read_ads(c))
            for pid in sorted(wanted):
                c.execute('SELECT * FROM products WHERE id=%s FOR UPDATE',(pid,)); row=c.fetchone(); qty=wanted[pid]
                if not row or row['stock']<qty or row['price']<=0: db.rollback(); return jsonify(error='Producto agotado o cantidad no disponible'),409
                p=public_product(product_record(row))
                if not is_public(p): db.rollback(); return jsonify(error='Producto retirado del catálogo'),409
                price = advertised_price(p, active_offers)['price']
                subtotal+=price*qty
                cart.append(dict(productId=pid,name=p['name'],image=p['image'],price=price,quantity=qty))
                if not test_payment:
                    c.execute('UPDATE products SET stock=stock-%s WHERE id=%s',(qty,pid))
            number='RC-'+(uuid.UUID(request_id).hex.upper() if method=='mercadopago' else secrets.token_hex(5).upper())
            customer_json, cart_json = json.dumps(customer), json.dumps(cart)
            if test_payment:
                db.rollback()
                try:
                    url = mercado_pago.create_test_checkout(dict(id=request_id, order_number=number,
                        customer=json.dumps({'email':'rocsur-test@example.com'}), items=cart_json, total=subtotal))
                except mercado_pago.PaymentError as exc:
                    return jsonify(error=str(exc)),502
                return jsonify(checkoutUrl=url, testPayment=True),201
            c.execute('INSERT INTO orders (id,order_number,customer,items,subtotal,total,payment_method) VALUES (%s,%s,%s,%s,%s,%s,%s)',(request_id,number,customer_json,cart_json,subtotal,subtotal,method))
            result = dict(id=request_id, orderNumber=number)
            if method == 'mercadopago':
                try:
                    result['checkoutUrl'] = mercado_pago.create_provider_order(c, dict(
                        id=request_id, order_number=number, customer=customer_json,
                        items=cart_json, total=subtotal, status='pendiente'))
                except mercado_pago.PaymentError as exc:
                    db.rollback()
                    return jsonify(error=str(exc)),502
            db.commit()
            return jsonify(result),201
        finally: c.execute('SELECT RELEASE_LOCK(%s)',('rocsur:'+request_id,))

@app.post('/api/order-status')
def status():
    limited('status',20); data=request.get_json() or {}
    with connect() as db,db.cursor() as c:
        c.execute("SELECT order_number,status,total,created_at FROM orders WHERE order_number=%s AND LOWER(JSON_UNQUOTE(JSON_EXTRACT(customer,'$.email')))=LOWER(%s)",(str(data.get('orderNumber',''))[:60],str(data.get('email',''))[:200]));row=c.fetchone()
    return (jsonify(row),200) if row else (jsonify(error='No encontramos ese pedido con ese correo'),404)

@app.post('/api/reviews')
def review():
    limited('reviews',4); d=request.get_json() or {}
    if type(d.get('rating')) is not int or not 1<=d['rating']<=5 or not find_product(str(d.get('productId',''))): return jsonify(error='Opinión inválida'),400
    for key,maxlen in [('author',100),('title',150),('body',1500)]:
        if not isinstance(d.get(key),str) or not 2<=len(d[key].strip())<=maxlen: return jsonify(error='Completa tu opinión'),400
    with connect() as db,db.cursor() as c:
        c.execute('INSERT INTO reviews (id,product_id,author,rating,title,body) VALUES (%s,%s,%s,%s,%s,%s)',(str(uuid.uuid4()),d['productId'],d['author'],d['rating'],d['title'],d['body']));db.commit()
    return jsonify(ok=True),201

@app.route('/gestion',methods=['GET','POST'])
def management():
    error=None
    if request.method=='POST':
        limited('login',10)
        if check_password_hash(ADMIN_HASH,request.form.get('password','')):
            session.clear();session['admin']=True;session.permanent=True
            return redirect('/gestion')
        error='Clave incorrecta'
    products=filtered(all_products())[:30] if session.get('admin') else []
    orders=[]
    if session.get('admin'):
        with connect() as db,db.cursor() as c:
            c.execute('SELECT id,order_number,status,total,created_at FROM orders ORDER BY created_at DESC LIMIT 100');orders=c.fetchall()
    marketing_state=read_settings(all_products()) if session.get('admin') else None
    return render_template('admin.html',products=products,orders=orders,error=error,marketing_state=marketing_state)

@app.get('/api/admin/merchandising')
@admin
def merchandising_get():return jsonify(read_settings(all_products()))

@app.put('/api/admin/merchandising')
@admin
def merchandising_save():
    try:return jsonify(save_settings(request.get_json() or {},all_products()))
    except ValueError as error:return jsonify(error=str(error)),400

@app.post('/api/admin/logout')
@admin
def logout(): session.clear();return jsonify(ok=True)

@app.patch('/api/admin/products')
@admin
def edit_product():
    d=request.get_json() or {}
    if type(d.get('price')) is not int or not 0<d['price']<=100000000 or type(d.get('stock')) is not int or not 0<=d['stock']<=100000: return jsonify(error='Precio o stock inválido'),400
    original=d.get('originalPrice')
    if original is not None and (type(original) is not int or original<=d['price'] or original>100000000): return jsonify(error='El precio de lista debe superar al precio de venta'),400
    with connect() as db,db.cursor() as c:
        c.execute('SELECT * FROM products WHERE id=%s FOR UPDATE',(str(d.get('id','')),));row=c.fetchone()
        if not row: abort(404)
        if row['payment_method']=='mercadopago' and new!=row['status']:
            c.execute('SELECT state FROM mp_checkouts WHERE order_id=%s', (row['id'],))
            payment = c.fetchone()
            if new not in ('confirmado','preparando','enviado','entregado') or not payment or payment['state']!='pagado':
                return jsonify(error='Este pedido requiere un pago acreditado. La cancelación se verifica con Mercado Pago.'),409
        p=json.loads(row['payload']);p['specs']['Precio']='Precio referencial · pendiente de validación comercial' if d.get('reference',True) else 'Precio comercial confirmado'
        c.execute('UPDATE products SET price=%s,original_price=%s,stock=%s,payload=%s WHERE id=%s',(d['price'],original,d['stock'],json.dumps(p),row['id']));db.commit()
    return jsonify(ok=True)

@app.patch('/api/admin/orders')
@admin
def edit_order():
    d=request.get_json() or {}; new=d.get('status')
    if new not in ['pendiente','confirmado','preparando','enviado','entregado','cancelado']: return jsonify(error='Estado inválido'),400
    with connect() as db,db.cursor() as c:
        c.execute('SELECT * FROM orders WHERE id=%s FOR UPDATE',(str(d.get('id','')),));row=c.fetchone()
        if not row: abort(404)
        if row['status']=='cancelado' and new!='cancelado': return jsonify(error='No se puede reabrir un pedido cancelado'),409
        if new=='cancelado' and row['status']!='cancelado':
            for item in sorted(json.loads(row['items']),key=lambda x:x['productId']): c.execute('UPDATE products SET stock=stock+%s WHERE id=%s',(item['quantity'],item['productId']))
        c.execute('UPDATE orders SET status=%s WHERE id=%s',(new,row['id']));db.commit()
    return jsonify(ok=True)

@app.get('/api/admin/export')
@admin
def export():
    f=io.StringIO();w=csv.writer(f);w.writerow(['id','nombre','marca','categoria','precio_soles','lista_soles','stock'])
    for p in all_products():w.writerow([p['id'],"'"+p['name'] if p['name'].startswith(('=','+','-','@')) else p['name'],p['brand'],p['category'],p['price']/100,(p.get('originalPrice') or 0)/100,p['stock']])
    return Response('\ufeff'+f.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=rocsur-productos.csv'})

@app.errorhandler(404)
@app.errorhandler(400)
@app.errorhandler(401)
@app.errorhandler(403)
@app.errorhandler(429)
def error(e):
    if request.path.startswith('/api/'):return jsonify(error={401:'Acceso privado',403:'Actualiza la página y vuelve a intentarlo',429:'Demasiados intentos; espera unos minutos'}.get(e.code,'Solicitud no disponible')),e.code
    return render_template('error.html',code=e.code),e.code

from customer_chat import install as install_customer_chat
install_customer_chat(app,limited)
from cms import install as install_cms
install_cms(app)

if __name__=='__main__':
    from waitress import serve
    print('Rocsur Python + MySQL: http://127.0.0.1:'+os.getenv('PORT','3000'),flush=True)
    serve(app,host='127.0.0.1',port=int(os.getenv('PORT','3000')),threads=6)
