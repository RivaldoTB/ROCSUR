"""Editable merchandising backed by MySQL; product records remain untouched."""
import json
from threading import Lock
from urllib.parse import urlencode
from db import connect,all_products

_ready=False
_lock=Lock()
_navigation=None

def navigation_assets():
    global _navigation
    if _navigation is None:
        products=all_products();_navigation={}
        for category in ['PCs gamer','Sets completos','Laptops','Componentes','Monitores','Mouse','Teclados','Audio']:
            pool=[p for p in products if p['category']==category]
            pool.sort(key=lambda p:(p['specs'].get('Origen')=='Concepto IA',not any(t in p['name'].casefold() for t in ['gamer','gaming','tuf','rog'])))
            if pool:_navigation[category]=pool[0]['image']
    return _navigation

def ensure_table():
    global _ready
    if _ready:return
    with _lock:
        if _ready:return
        with connect() as db,db.cursor() as c:
            c.execute('CREATE TABLE IF NOT EXISTS storefront_settings (setting_key VARCHAR(80) PRIMARY KEY, payload JSON NOT NULL, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4')
            db.commit()
        _ready=True

def defaults(products):
    from branding import collections,short_name
    groups=collections(products);lookup={g['key']:g for g in groups}
    campaigns=[]
    for key,brand,kicker,button in [('laptops','msi','RENDIMIENTO MSI','Descubrir MSI'),('computers','coolermaster','POTENCIA COOLER MASTER','Ver computadora'),('offers','gigabyte','PANTALLAS GIGABYTE','Ver monitor')]:
        p=lookup[brand]['product']
        campaigns.append(dict(key=key,productId=p['id'],kicker=kicker,title=short_name(p),text=lookup[brand]['campaign']['text'],button=button,link='product',active=key!='offers' or p['stock']>0 and (p.get('originalPrice') or 0)>p['price']))
    ids=[g['product']['id'] for g in groups if g['product']['stock']>0 and g['product']['specs'].get('Origen')!='Concepto IA'][:24]
    return dict(campaigns=campaigns,featured_ids=ids)

def read_settings(products):
    ensure_table()
    with connect() as db,db.cursor() as c:
        c.execute("SELECT payload FROM storefront_settings WHERE setting_key='home_merchandising'")
        row=c.fetchone()
    return json.loads(row['payload']) if row else defaults(products)

def validate_settings(data,products):
    if not isinstance(data,dict):raise ValueError('Configuración inválida.')
    lookup={p['id']:p for p in products}; campaigns=data.get('campaigns');ids=data.get('featured_ids')
    if not isinstance(campaigns,list) or not 1<=len(campaigns)<=3:raise ValueError('Configura entre una y tres campañas.')
    clean=[];keys=set()
    for entry in campaigns:
        if not isinstance(entry,dict):raise ValueError('Campaña inválida.')
        key=entry.get('key');pid=entry.get('productId')
        if key not in ['computers','laptops','offers'] or key in keys or not isinstance(pid,str) or pid not in lookup:raise ValueError('Elige un producto existente para cada campaña.')
        keys.add(key)
        if type(entry.get('active')) is not bool or entry.get('link') not in ['category','product','offers']:raise ValueError('Revisa el estado y el destino de la campaña.')
        item={k:entry[k] for k in ['key','productId','active','link']}
        for field,maxlength in [('kicker',45),('title',85),('text',180),('button',35)]:
            value=entry.get(field)
            if not isinstance(value,str) or not 2<=len(value.strip())<=maxlength:raise ValueError('Revisa la longitud del texto de la campaña.')
            item[field]=value.strip()
        p=lookup[pid]
        if item['active'] and (key=='offers' or item['link']=='offers') and (not p['stock'] or (p.get('originalPrice') or 0)<=p['price']):raise ValueError('La campaña de ofertas necesita un producto con existencias y un descuento calculable.')
        clean.append(item)
    if not any(c['active'] for c in clean):raise ValueError('Mantén al menos una campaña activa.')
    if not isinstance(ids,list) or not 1<=len(ids)<=24 or any(not isinstance(pid,str) or pid not in lookup for pid in ids) or len(ids)!=len(set(ids)):raise ValueError('Elige de 1 a 24 destacados distintos del catálogo.')
    return dict(campaigns=clean,featured_ids=ids)

def save_settings(data,products):
    clean=validate_settings(data,products);ensure_table()
    with connect() as db,db.cursor() as c:
        c.execute("INSERT INTO storefront_settings (setting_key,payload) VALUES ('home_merchandising',%s) ON DUPLICATE KEY UPDATE payload=VALUES(payload)",(json.dumps(clean,ensure_ascii=False),));db.commit()
    return clean

def storefront(products):
    settings=read_settings(products);lookup={p['id']:p for p in products};campaigns=[]
    for raw in settings['campaigns']:
        p=lookup.get(raw['productId'])
        if not raw['active'] or not p:continue
        if (raw['key']=='offers' or raw['link']=='offers') and (not p['stock'] or (p.get('originalPrice') or 0)<=p['price']):continue
        href='/producto/'+p['slug'] if raw['link']=='product' else '/catalogo?ofertas=1' if raw['link']=='offers' else '/catalogo?'+urlencode({'categoria':p['category']})
        campaigns.append({**raw,'product':p,'href':href})
    featured=[lookup[pid] for pid in settings['featured_ids'] if pid in lookup]
    return campaigns,featured
