import os
import unittest
from unittest.mock import patch
from app import app
from customer_chat import answer, signer


class ChatSecurityTests(unittest.TestCase):
    def test_callback_rejects_unsigned_requests_even_without_csrf(self):
        with app.test_client() as client:
            response = client.post('/api/internal/chat-tools', json={'message': 'mis pedidos', 'customer_id': 'victim'})
            self.assertEqual(response.status_code, 401)

    def test_signed_callback_uses_signed_message_not_workflow_overrides(self):
        with patch.dict(os.environ, {'CHATBOT_TOOL_SECRET': 't'*48}), app.test_request_context():
            capability = signer().dumps({'message': 'mis pedidos', 'customer_id': None})
        with patch.dict(os.environ, {'CHATBOT_TOOL_SECRET': 't'*48}), app.test_client() as client:
            response = client.post('/api/internal/chat-tools', json={'capability': capability, 'customer_id': 'victim'})
            self.assertEqual(response.status_code, 200)
            self.assertIn('Inicia sesión', response.json['reply'])

    def test_chat_requires_csrf_and_rejects_cross_origin(self):
        with app.test_client() as client:
            with client.session_transaction() as session:
                session['csrf'] = 'token'
            self.assertEqual(client.post('/api/chat', json={'message': 'hola'}).status_code, 403)
            self.assertEqual(client.post('/api/chat', json={'message': 'hola'}, headers={'X-CSRF-Token': 'token', 'Origin': 'https://evil.example'}).status_code, 403)

    def test_recommendations_use_registered_stock_prices_and_budget(self):
        products = [dict(id='1', slug='a', name='MSI laptop', category='Laptops', brand='MSI', price=300000, stock=2, image='/a'),
                    dict(id='2', slug='b', name='MSI expensive', category='Laptops', brand='MSI', price=500000, stock=2, image='/b'),
                    dict(id='3', slug='c', name='MSI unavailable', category='Laptops', brand='MSI', price=200000, stock=0, image='/c')]
        with patch('customer_chat.all_products', return_value=products):
            result = answer('Una laptop MSI hasta 4000')
        self.assertEqual([p['id'] for p in result['products']], ['1'])
        self.assertEqual(result['products'][0]['price'], 300000)

    def test_guest_order_query_does_not_read_database(self):
        with patch('customer_chat.connect', side_effect=AssertionError('private database accessed')):
            self.assertIn('Inicia sesión', answer('mi pedido')['reply'])

    def test_gateway_service_exception_still_requires_hmac_in_flask(self):
        from deployment.proxy_headers import TrustedPagesProxy
        from werkzeug.test import Client
        from werkzeug.wrappers import Response
        client = Client(TrustedPagesProxy(app, 'https://rocsur.pages.dev', 'k'*48, allow_signed_tools=True), Response)
        self.assertEqual(client.post('/api/internal/chat-tools', json={}).status_code, 401)
        self.assertEqual(client.post('/api/orders', json={}).status_code, 403)
