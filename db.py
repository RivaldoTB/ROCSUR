"""MySQL persistence; money is stored as integer cents."""
import os, json, ssl
from pathlib import Path
import pymysql
from dotenv import load_dotenv
from catalog_presentation import public_product

ROOT = Path(__file__).parent
load_dotenv(ROOT / '.env')

SETUP_OFFERS = {
    'rog': ('set-completo-asus-rog-counter-strike-2-10-6771dd345', 20),
    'predator': ('set-completo-acer-predator-apex-legends-06-7d4d69e97', 25),
    'msi': ('set-completo-msi-apex-legends-09-fec6e9ac2', 25),
    'alienware': ('set-completo-dell-alienware-apex-legends-03-62ecfb9fd', 30),
}
def read_ads(cursor):
    cursor.execute('SELECT placement,title,product_id,discount FROM storefront_ads WHERE active=1 ORDER BY sort,id')
    return cursor.fetchall()


def setup_ads(ads):
    result = {}
    used = set()
    for ad in ads:
        key, pid = ad['placement'], ad['product_id']
        if key in SETUP_OFFERS and key not in result and pid and pid not in used:
            result[key] = ad
            used.add(pid)
    return result


def advertised_discounts(ads):
    discounts = {}
    for ad in ads:
        pid, discount = ad['product_id'], ad['discount']
        if pid and 1 <= discount <= 90:
            discounts[pid] = max(discounts.get(pid, 0), discount)
    return discounts


def advertised_price(p, discounts):
    if not p or p['stock'] <= 0 or p['price'] <= 0 or not (discount := discounts.get(p['id'])):
        return p
    price = p['price']
    original = p.get('originalPrice')
    if original and original > price and round((1 - price / original) * 100) == discount:
        return {**p, 'setupDiscount': discount}
    return {**p, 'price': max(1, (price * (100 - discount) + 50) // 100),
            'originalPrice': price, 'setupDiscount': discount}

def connect(database=True, **overrides):
    cfg = dict(host=os.getenv('MYSQL_HOST','127.0.0.1'), port=int(os.getenv('MYSQL_PORT','3306')),
               user=os.environ['MYSQL_USER'], password=os.environ['MYSQL_PASSWORD'],
               charset='utf8mb4', cursorclass=pymysql.cursors.DictCursor, autocommit=False)
    if os.getenv('MYSQL_TLS','0')=='1':cfg['ssl']=ssl.create_default_context(cafile=os.getenv('MYSQL_SSL_CA') or None)
    if database: cfg['database'] = os.getenv('MYSQL_DATABASE','rocsur')
    cfg.update(overrides)
    return pymysql.connect(**cfg)

def initialize():
    with connect() as db, db.cursor() as c:
        for stmt in (ROOT/'schema.sql').read_text(encoding='utf8').split(';'):
            if stmt.strip(): c.execute(stmt)
        rows = json.loads((ROOT/'data/catalog.json').read_text(encoding='utf8'))
        c.executemany('INSERT IGNORE INTO products (id,slug,name,brand,category,price,original_price,stock,position,payload) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
            [(p['id'],p['slug'],p['name'],p['brand'],p['category'],p['price'],p.get('originalPrice'),p['stock'],i,json.dumps(p,ensure_ascii=False)) for i,p in enumerate(rows)])
        db.commit()

def product(row):
    if not row: return None
    payload=json.loads(row['payload']) if isinstance(row['payload'],str) else row['payload']
    p=dict(payload) if isinstance(payload,dict) else {}
    # SQL columns are canonical; a CMS edit must not be hidden by legacy JSON.
    for field in ('id','slug','name','brand','category'):
        if field in row:p[field]=row[field]
    p.update(price=row['price'],originalPrice=row['original_price'],stock=row['stock'])
    specs=p.get('specs')
    p['specs']={str(k):str(v) for k,v in specs.items()} if isinstance(specs,dict) else {}
    if not isinstance(p.get('image'),str) or not p['image'].startswith(('/catalog-assets/','/catalog-thumbs/','/static/','/media/cms/')):
        p['image']='/static/images/monitor.webp'
    return p

def all_products(include_archived=False, ads=None):
    with connect() as db, db.cursor() as c:
        offers = {} if include_archived else advertised_discounts(read_ads(c) if ads is None else ads)
        c.execute('SELECT * FROM products ORDER BY position')
        rows=[product(r) for r in c.fetchall()]
        return rows if include_archived else [advertised_price(p, offers) for row in rows if (p:=public_product(row)) is not None]

def find_product(slug, include_archived=False):
    with connect() as db, db.cursor() as c:
        c.execute('SELECT * FROM products WHERE slug=%s OR id=%s LIMIT 1',(slug,slug))
        p=product(c.fetchone())
        return p if include_archived else advertised_price(public_product(p), advertised_discounts(read_ads(c)))
