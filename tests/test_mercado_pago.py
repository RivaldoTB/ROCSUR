import hashlib
import hmac
import time
import unittest
from collections import defaultdict
from unittest.mock import MagicMock, Mock, patch

from app import app
import mercado_pago as mp


class MercadoPagoTests(unittest.TestCase):
    order = dict(id='a09d0c24-09ed-440d-8536-d9bb2da2d681',
                 order_number='RC-ABC', total=125050, status='pendiente',
                 customer='{"email":"test@example.invalid"}',
                 items='[{"name":"Laptop","price":125050,"quantity":1,"productId":"laptop"}]')
    provider_id = 'ORDTST01TESTING'

    def test_provider_payload_uses_cents_and_return_url(self):
        with patch.dict('os.environ', {'APP_URL': 'https://rocsur.pages.dev'}):
            payload = mp.checkout_payload(self.order)
        self.assertEqual(payload['total_amount'], '1250.50')
        self.assertEqual(payload['items'][0]['unit_price'], '1250.50')
        self.assertTrue(payload['config']['online']['success_url'].endswith(self.order['id']))

    def test_approval_requires_exact_amount_and_currency(self):
        result = dict(id=self.provider_id, external_reference='RC-ABC', currency='PEN',
                      total_amount='1250.50', total_paid_amount='1250.50',
                      status='processed', status_detail='accredited')
        self.assertEqual(mp.payment_state(result, self.order, self.provider_id), 'pagado')
        for change in ({'currency': 'USD'}, {'total_paid_amount': '1250.49'},
                       {'external_reference': 'RC-OTHER'}):
            with self.assertRaises(mp.PaymentError):
                mp.payment_state(result | change, self.order, self.provider_id)

    def test_paid_order_does_not_release_stock_on_stale_event(self):
        cursor = Mock()
        self.assertEqual(mp.apply_state(cursor, self.order, 'pagado', 'cancelado'), 'pagado')
        self.assertFalse(any('UPDATE products' in call.args[0] for call in cursor.execute.call_args_list))

    def test_webhook_requires_fresh_valid_signature(self):
        def headers(ts):
            message = f'id:{self.provider_id.lower()};request-id:test-request;ts:{ts};'
            digest = hmac.new(b'test-only', message.encode(), hashlib.sha256).hexdigest()
            return {'X-Request-Id': 'test-request', 'X-Signature': f'ts={ts},v1={digest}'}

        with patch.dict('os.environ', {'MP_WEBHOOK_SECRET': 'test-only'}), \
             patch.object(mp, 'enabled', return_value=True), \
             patch.object(mp, 'sync_notification') as sync, app.test_client() as client:
            endpoint = '/api/mercado-pago/webhook?data.id=' + self.provider_id
            self.assertEqual(client.post(endpoint, json={}).status_code, 401)
            self.assertEqual(client.post(endpoint, headers=headers(int(time.time()) - 400)).status_code, 401)
            self.assertEqual(client.post(endpoint, headers=headers(int(time.time())), json={'status': 'fake'}).status_code, 200)
            sync.assert_called_once_with(self.provider_id)

    def test_branded_checkout_option_respects_feature_flag(self):
        images = defaultdict(lambda: 'images/monitor.webp')
        with app.test_client() as client, patch('app.navigation_assets', return_value=images):
            with patch.object(mp, 'enabled', return_value=False):
                response = client.get('/checkout')
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(b'value="mercadopago"', response.data)
            with patch.object(mp, 'enabled', return_value=True):
                self.assertIn(b'value="mercadopago" checked', client.get('/checkout').data)

    def test_order_reserves_stock_only_when_provider_accepts(self):
        customer = dict(name='Prueba de checkout', email='test@example.invalid',
                        phone='900000000', address='Calle ejemplo 100', district='Centro', city='Lima')
        product = dict(id='laptop', name='Laptop', price=125050, stock=2, image='/static/images/laptop.png')
        for simulated_failure in (False, True):
            with self.subTest(provider_failure=simulated_failure):
                db = MagicMock()
                cursor = db.cursor.return_value.__enter__.return_value
                cursor.fetchone.side_effect = [{'acquired': 1}, None, product]
                connection = MagicMock()
                connection.__enter__.return_value = db
                checkout = 'https://www.mercadopago.com.pe/checkout/v1/redirect?order_id=' + self.provider_id
                action = mp.PaymentError('Error temporal') if simulated_failure else None
                with patch('app.connect', return_value=connection), \
                     patch('app.product_record', return_value=product), \
                     patch('app.public_product', return_value=product), \
                     patch('app.is_public', return_value=True), \
                     patch.object(mp, 'enabled', return_value=True), \
                     patch.object(mp, 'create_provider_order', return_value=checkout, side_effect=action) as create, \
                     app.test_client() as client:
                    with client.session_transaction() as session:
                        session['csrf'] = 'test-only'
                    result = client.post('/api/orders', headers={'X-CSRF-Token': 'test-only'},
                                         json={'requestId': self.order['id'], 'customer': customer,
                                               'paymentMethod': 'mercadopago',
                                               'items': [{'productId': 'laptop', 'quantity': 1, 'price': 1}]})
                self.assertEqual(create.call_args.args[1]['total'], 125050)
                if simulated_failure:
                    self.assertEqual(result.status_code, 502)
                    db.rollback.assert_called_once()
                    db.commit.assert_not_called()
                else:
                    self.assertEqual(result.status_code, 201)
                    self.assertEqual(result.json['checkoutUrl'], checkout)
                    db.commit.assert_called_once()
