"""Runs only in the explicitly marked isolated Compose test database."""
import json
import os
import re
import unittest
import uuid
from app import app
from db import connect
from customer_chat import answer


@unittest.skipUnless(os.getenv('ROCSUR_TEST_ISOLATED') == '1' and os.getenv('MYSQL_HOST') == 'mysql', 'isolated EC2 test database required')
class CustomerFlowTests(unittest.TestCase):
    def token(self, client):
        response = client.get('/cuenta')
        self.assertEqual(response.status_code, 200)
        return re.search(rb'name="csrf-token" content="([^"]+)"', response.data)[1].decode()

    def test_accounts_own_only_new_bound_orders(self):
        suffix = uuid.uuid4().hex
        email = 'account-' + suffix + '@example.invalid'
        created_orders = []
        customer_id = None
        try:
            with app.test_client() as client:
                token = self.token(client)
                response = client.post('/api/customer/register', json={'name': 'Prueba temporal', 'email': email, 'password': 'Test-only-passphrase-2026!'}, headers={'X-CSRF-Token': token})
                self.assertEqual(response.status_code, 201, response.data)
                with client.session_transaction() as session:
                    customer_id = session['customer_id']
                with connect() as db, db.cursor() as cursor:
                    for label, owner in [('own', customer_id), ('other', str(uuid.uuid4())), ('guest', None)]:
                        order_id = str(uuid.uuid4()); created_orders.append(order_id)
                        customer = {'email': email}
                        if owner:
                            customer['account_id'] = owner
                        cursor.execute('INSERT INTO orders(id,order_number,customer,items,subtotal,total,payment_method) VALUES (%s,%s,%s,%s,100,100,%s)',
                                       (order_id, label+'-'+suffix, json.dumps(customer), '[]', 'plin'))
                    db.commit()
                result = answer('mis pedidos', customer_id)['reply']
                self.assertIn('own-'+suffix, result)
                self.assertNotIn('other-'+suffix, result)
                self.assertNotIn('guest-'+suffix, result)
                token = self.token(client)
                self.assertEqual(client.post('/api/customer/logout', json={}, headers={'X-CSRF-Token': token}).status_code, 200)
                token = self.token(client)
                self.assertEqual(client.post('/api/customer/login', json={'email': email, 'password': 'wrong'}, headers={'X-CSRF-Token': token}).status_code, 401)
                self.assertEqual(client.post('/api/customer/login', json={'email': email, 'password': 'Test-only-passphrase-2026!'}, headers={'X-CSRF-Token': token}).status_code, 200)
        finally:
            with connect() as db, db.cursor() as cursor:
                for order_id in created_orders:
                    cursor.execute('DELETE FROM orders WHERE id=%s', (order_id,))
                if customer_id:
                    cursor.execute('DELETE FROM customers WHERE id=%s AND email=%s', (customer_id, email))
                db.commit()

    def test_real_n8n_roundtrip_and_session_history(self):
        conversation = None
        try:
            with app.test_client() as client:
                token = self.token(client)
                response = client.post('/api/chat', json={'message': 'Laptop MSI hasta 5000'}, headers={'X-CSRF-Token': token})
                self.assertEqual(response.status_code, 200, response.data)
                self.assertTrue(response.json['products'])
                self.assertTrue(all(p['price'] <= 500000 and p['stock'] > 0 for p in response.json['products']))
                self.assertEqual(len(client.get('/api/chat/history').json['messages']), 2)
                with client.session_transaction() as session:
                    conversation = session['chat_id']
            with app.test_client() as other:
                self.assertEqual(other.get('/api/chat/history').json['messages'], [])
        finally:
            if conversation:
                with connect() as db, db.cursor() as cursor:
                    cursor.execute('DELETE FROM chat_sessions WHERE id=%s', (conversation,)); db.commit()
