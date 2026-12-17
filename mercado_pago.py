"""Hosted Mercado Pago Checkout Pro using the Orders API."""

import hashlib
import hmac
import json
import os
import re
import time
from decimal import Decimal, InvalidOperation
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from db import connect

ORDER_ID = re.compile(r'ORD[A-Za-z0-9]{5,77}', re.I)


class PaymentError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def public_origin():
    origin = os.getenv('APP_URL', '').rstrip('/')
    try:
        url = urlsplit(origin)
    except ValueError:
        return ''
    if url.scheme == 'https' and url.hostname and not any(
        (url.username, url.password, url.path, url.query, url.fragment)
    ):
        return origin
    return ''


def enabled():
    return (os.getenv('MP_ENABLED') == 'true' and bool(public_origin())
            and bool(os.getenv('MP_ACCESS_TOKEN', '').strip())
            and bool(os.getenv('MP_WEBHOOK_SECRET', '').strip()))


def test_mode():
    return os.getenv('MP_TEST_MODE') == 'true'


def provider(path='', *, payload=None, key=None):
    headers = {'Authorization': 'Bearer ' + os.environ['MP_ACCESS_TOKEN']}
    data = None
    if payload is not None:
        headers.update({'Content-Type': 'application/json', 'X-Idempotency-Key': key})
        data = json.dumps(payload).encode()
    request = Request('https://api.mercadopago.com/v1/orders' + path,
                      data=data, headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            result = json.load(response)
    except (URLError, OSError, ValueError) as exc:
        raise PaymentError('Mercado Pago no está disponible. Vuelve a intentarlo en unos minutos.') from exc
    if not isinstance(result, dict):
        raise PaymentError('Mercado Pago devolvió una respuesta inesperada.')
    return result


def amount(cents):
    return f'{Decimal(cents) / 100:.2f}'


def cents(value):
    try:
        result = Decimal(str(value)) * 100
        if result.is_finite() and result == result.to_integral_value():
            return int(result)
    except (InvalidOperation, ValueError):
        pass
    return None


def checkout_url(value):
    if not isinstance(value, str):
        raise PaymentError('Mercado Pago no devolvió el enlace de pago.')
    try:
        url = urlsplit(value)
    except ValueError as exc:
        raise PaymentError('Mercado Pago devolvió un enlace de pago inválido.') from exc
    if (url.scheme != 'https' or url.netloc != 'www.mercadopago.com.pe'
            or not url.path.startswith('/checkout/')):
        raise PaymentError('Mercado Pago devolvió un enlace de pago inválido.')
    return value


def checkout_payload(order):
    target = (f"{public_origin()}/checkout?mp_prueba=1" if test_mode()
              else f"{public_origin()}/pedido/{order['id']}")
    return {
        'type': 'online', 'processing_mode': 'manual',
        'total_amount': amount(order['total']), 'external_reference': order['order_number'],
        'expiration_time': 'P1D',
        'payer': {'email': json.loads(order['customer'])['email']},
        'items': [
            {'title': item['name'][:256], 'quantity': item['quantity'],
             'unit_price': amount(item['price'])}
            for item in json.loads(order['items'])
        ],
        'config': {'online': {'success_url': target, 'pending_url': target,
                              'failure_url': target, 'auto_return': 'all'}},
    }


def payment_state(resource, order, provider_id):
    if (resource.get('id') != provider_id
            or resource.get('external_reference') != order['order_number']
            or resource.get('currency') != 'PEN'
            or cents(resource.get('total_amount')) != order['total']):
        raise PaymentError('El monto, moneda o referencia del pago no coincide con el pedido.')
    status = resource.get('status')
    detail = resource.get('status_detail')
    if status == 'processed' and detail == 'accredited':
        if cents(resource.get('total_paid_amount')) != order['total']:
            raise PaymentError('El importe acreditado no coincide con el total.')
        return 'pagado'
    if status == 'refunded':
        return 'reembolsado'
    if detail in ('partially_refunded', 'charged_back') or status == 'charged_back':
        return 'en_revision'
    if status in ('canceled', 'cancelled', 'expired'):
        if cents(resource.get('total_paid_amount')) != 0:
            return 'en_revision'
        return 'cancelado'
    if status == 'failed':
        return 'rechazado'
    return 'pendiente'


def valid_signature(signature, request_id, data_id):
    if not signature or not request_id or not isinstance(data_id, str) or not ORDER_ID.fullmatch(data_id):
        return False
    values = {}
    for part in signature.split(','):
        key, separator, value = part.strip().partition('=')
        if not separator or key in values:
            return False
        values[key] = value
    ts, digest = values.get('ts', ''), values.get('v1', '')
    if not re.fullmatch(r'\d{10}|\d{13}', ts) or not re.fullmatch(r'[0-9a-fA-F]{64}', digest):
        return False
    if abs(time.time() - int(ts) / (1000 if len(ts) == 13 else 1)) > 300:
        return False
    manifest = f'id:{data_id.lower()};request-id:{request_id};ts:{ts};'
    expected = hmac.new(os.environ['MP_WEBHOOK_SECRET'].encode(), manifest.encode(), hashlib.sha256)
    return hmac.compare_digest(expected.hexdigest(), digest.lower())


def apply_state(cursor, order, previous, state):
    if previous in ('reembolsado', 'en_revision'):
        state = previous if state in ('pendiente', 'pagado', 'rechazado', 'cancelado') else state
    elif previous == 'pagado' and state in ('pendiente', 'rechazado', 'cancelado'):
        state = previous
    if order['status'] == 'cancelado' and state == 'pagado':
        state = 'en_revision'
    if state == 'cancelado' and order['status'] == 'pendiente':
        for item in sorted(json.loads(order['items']), key=lambda item: item['productId']):
            cursor.execute('UPDATE products SET stock=stock+%s WHERE id=%s',
                           (item['quantity'], item['productId']))
        cursor.execute("UPDATE orders SET status='cancelado' WHERE id=%s", (order['id'],))
    elif state == 'pagado' and order['status'] == 'pendiente':
        cursor.execute("UPDATE orders SET status='confirmado' WHERE id=%s", (order['id'],))
    cursor.execute('UPDATE mp_checkouts SET state=%s WHERE order_id=%s', (state, order['id']))
    return state


def create_provider_order(cursor, order):
    result = provider(payload=checkout_payload(order), key=order['id'])
    provider_id = result.get('id', '')
    if not isinstance(provider_id, str) or not ORDER_ID.fullmatch(provider_id):
        raise PaymentError('Mercado Pago no devolvió una referencia válida.')
    state = payment_state(result, order, provider_id)
    url = checkout_url(result.get('checkout_url'))
    cursor.execute('INSERT INTO mp_checkouts (order_id,provider_id,checkout_url,state) VALUES (%s,%s,%s,%s)',
                   (order['id'], provider_id, url, 'pendiente'))
    state = apply_state(cursor, order, 'pendiente', state)
    return url if state in ('pendiente', 'rechazado') else None


def create_test_checkout(order):
    result = provider(payload=checkout_payload(order), key=order['id'])
    provider_id = result.get('id')
    if not isinstance(provider_id, str) or not provider_id.startswith('ORDTST') or not ORDER_ID.fullmatch(provider_id):
        raise PaymentError('Mercado Pago no confirmó que la orden sea de prueba.')
    payment_state(result, order, provider_id)
    return checkout_url(result.get('checkout_url'))


def process_order(order_id, *, refresh_only=False):
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT * FROM orders WHERE id=%s FOR UPDATE', (order_id,))
        order = cursor.fetchone()
        if not order or order['payment_method'] != 'mercadopago':
            raise PaymentError('Pedido de Mercado Pago no encontrado.')
        cursor.execute('SELECT * FROM mp_checkouts WHERE order_id=%s', (order_id,))
        saved = cursor.fetchone()
        if saved:
            resource = provider('/' + saved['provider_id'])
            state = apply_state(cursor, order, saved['state'],
                                payment_state(resource, order, saved['provider_id']))
            db.commit()
            if not refresh_only and state in ('pendiente', 'rechazado') and order['status'] == 'pendiente':
                return checkout_url(saved['checkout_url'])
            return None
        if refresh_only or order['status'] != 'pendiente':
            return None
        url = create_provider_order(cursor, order)
        db.commit()
        return url


def sync_notification(provider_id):
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT order_id FROM mp_checkouts WHERE provider_id=%s', (provider_id,))
        saved = cursor.fetchone()
    if saved:
        process_order(saved['order_id'], refresh_only=True)
