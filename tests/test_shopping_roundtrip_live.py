"""Real private n8n roundtrip. Creates only its own temporary chat session."""
import hashlib
import json
import unittest
from app import app
from db import connect

def commerce_snapshot():
    with connect() as db,db.cursor() as cur:
        cur.execute('SELECT id,price,original_price,stock FROM products ORDER BY id')
        products=cur.fetchall()
        cur.execute('SELECT COUNT(*) AS count FROM orders')
        orders=cur.fetchone()['count']
    return hashlib.sha256(json.dumps(products,sort_keys=True).encode()).hexdigest(),orders

class ShoppingRoundtripLiveTests(unittest.TestCase):
    def test_guidance_memory_compare_quote_cart_orders_history_and_reset(self):
        before=commerce_snapshot();chat_id=None
        try:
            with app.test_client() as client:
                client.get('/cuenta')
                with client.session_transaction() as s:token=s['csrf']
                def ask(**payload):
                    result=client.post('/api/chat',json=payload,headers={'X-CSRF-Token':token})
                    self.assertEqual(result.status_code,200,result.data[:300])
                    self.assertEqual(result.json.get('transport'),'n8n')
                    return result.json
                first=ask(message='Una laptop MSI hasta S/ 4000')
                self.assertGreaterEqual(len(first['products']),2)
                with client.session_transaction() as s:chat_id=s['chat_id']
                ids=[p['id'] for p in first['products'][:2]]
                narrowed=ask(message='Con 32 GB de RAM')
                self.assertEqual(narrowed['context']['filters']['ram'],32)
                self.assertEqual(narrowed['context']['filters']['max_price'],400000)
                self.assertEqual(narrowed['context']['filters']['brand'],'msi')
                self.assertTrue(all(p['price']<=400000 and p['stock']>0 for p in narrowed['products']))
                compared=ask(action='compare',productIds=ids)
                self.assertEqual(len(compared['comparison']['products']),2)
                quoted=ask(action='quote',productIds=ids)
                self.assertEqual(quoted['quote']['total'],sum(p['price'] for p in quoted['quote']['items']))
                self.assertFalse(quoted['quote']['fromCart'])
                cart=ask(action='cart',items=[{'id':ids[0],'quantity':2}])
                self.assertEqual(cart['quote']['total'],cart['quote']['items'][0]['price']*2)
                self.assertTrue(cart['quote']['fromCart'])
                orders=ask(action='orders')
                self.assertIn('Inicia sesión',orders['reply'])
                history=client.get('/api/chat/history').json['messages']
                self.assertEqual(len(history),12)
                self.assertTrue(any(m.get('result',{}).get('quote') for m in history))
                self.assertEqual(client.post('/api/chat/reset',json={},headers={'X-CSRF-Token':token}).status_code,200)
                self.assertEqual(client.get('/api/chat/history').json['messages'],[])
            with app.test_client() as other:
                self.assertEqual(other.get('/api/chat/history').json['messages'],[])
            self.assertEqual(before,commerce_snapshot(),'Read-only assistance changed commerce data')
        finally:
            if chat_id:
                with connect() as db,db.cursor() as cur:
                    cur.execute('DELETE FROM chat_sessions WHERE id=%s',(chat_id,));db.commit()

if __name__=='__main__':unittest.main()
