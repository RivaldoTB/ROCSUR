"""Materialize approved storefront edits in the existing shared MySQL catalog.

Defaults to a read-only plan. --apply changes only name/category/payload in one
transaction. Never alters prices, stock, identifiers, orders or customer data.
Run the encrypted server-only backup before --apply.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from catalog_presentation import public_product

EDITORIAL_FIELDS=('id','slug','name','brand','category','description','specs',
                  'image','images','badge','configurationType','descriptionIntro',
                  'descriptionSections','editorialRevision','descriptionLayoutSource')

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'))

def materialize(p):
    result=public_product(p)
    if result is None:raise ValueError('Refusing to remove a catalog record')
    # Derived API fields remain derived; specs/Fuente are the editorial source.
    result.pop('technicalSpecs',None)
    result.pop('sourceUrl',None)
    if result.get('descriptionSections'):
        result.setdefault('descriptionLayoutSource',hashlib.sha256(result.get('description','').encode('utf8')).hexdigest())
    result['editorialRevision']=1
    return result

def editorial_document(p):
    return {key:p.get(key) for key in EDITORIAL_FIELDS}

def editorial_digest(products):
    rows=[editorial_document(p) for p in sorted(products,key=lambda p:p['id'])]
    return hashlib.sha256(canonical(rows).encode('utf8')).hexdigest()

def commerce_digest(rows):
    values=[(r['id'],r['slug'],r['price'],r['original_price'],r['stock'],r['position']) for r in sorted(rows,key=lambda r:r['id'])]
    return hashlib.sha256(canonical(values).encode('utf8')).hexdigest()

def sync(apply=False,expected_count=2303):
    if os.getenv('MYSQL_HOST')!='mysql' or os.getenv('MYSQL_DATABASE')!='rocsur':
        raise RuntimeError('Refusing to synchronize outside the isolated ROCSUR database')
    from db import connect,product
    with connect() as db,db.cursor() as cur:
        cur.execute("SELECT GET_LOCK('rocsur:editorial-sync-v1',5) AS acquired")
        if not cur.fetchone()['acquired']:raise RuntimeError('Another catalog synchronization is running')
        try:
            cur.execute('SELECT * FROM products ORDER BY id'+(' FOR UPDATE' if apply else ''))
            rows=cur.fetchall()
            if len(rows)!=expected_count:raise RuntimeError('Unexpected product count; inspect before applying')
            before_commerce=commerce_digest(rows)
            cur.execute('SELECT COUNT(*) AS count FROM orders')
            orders=cur.fetchone()['count']
            wanted=[materialize(product(row)) for row in rows]
            changed=[]
            for row,p in zip(rows,wanted):
                old=json.loads(row['payload']) if isinstance(row['payload'],str) else row['payload']
                if row['name']!=p['name'] or row['category']!=p['category'] or canonical(old)!=canonical(p):
                    changed.append((p['name'],p['category'],canonical(p),row['id']))
            report={'mode':'applied' if apply else 'plan','products':len(rows),
                    'custom_configurations':sum(p.get('configurationType')=='custom' for p in wanted),
                    'editorial_rows_changed':len(changed),'orders_preserved':orders,
                    'editorial_sha256':editorial_digest(wanted)}
            if apply:
                if changed:cur.executemany('UPDATE products SET name=%s,category=%s,payload=%s WHERE id=%s',changed)
                cur.execute('SELECT * FROM products ORDER BY id')
                stored=cur.fetchall()
                if commerce_digest(stored)!=before_commerce:raise RuntimeError('Commerce invariant failed; rolling back')
                if editorial_digest([product(row) for row in stored])!=report['editorial_sha256']:
                    raise RuntimeError('Stored editorial verification failed; rolling back')
                cur.execute('SELECT COUNT(*) AS count FROM orders')
                if cur.fetchone()['count']!=orders:raise RuntimeError('Order invariant failed; rolling back')
                db.commit()
                report['commerce_unchanged']=True
            else:db.rollback()
            return report
        except BaseException:
            db.rollback()
            raise
        finally:
            cur.execute("SELECT RELEASE_LOCK('rocsur:editorial-sync-v1')")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--expected-count',type=int,default=2303)
    parser.add_argument('--seed',type=Path,help='Materialize a local seed file; does not access MySQL')
    args=parser.parse_args()
    if args.seed:
        if args.apply:parser.error('--seed cannot be combined with --apply')
        rows=json.loads(args.seed.read_text(encoding='utf8'))
        result=[materialize(p) for p in rows]
        args.seed.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf8')
        print(json.dumps({'seed_products':len(result),'editorial_sha256':editorial_digest(result)}))
    else:print(json.dumps(sync(args.apply,args.expected_count)))

if __name__=='__main__':main()
