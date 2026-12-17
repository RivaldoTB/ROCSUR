"""Customer sessions and read-only, signed n8n tools; no workflow DB access."""
import json
import os
import re
import secrets
import unicodedata
import uuid
from urllib.error import URLError
from urllib.request import Request, urlopen
from flask import Blueprint, abort, current_app, jsonify, render_template, request, session, redirect
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import generate_password_hash, check_password_hash
from db import connect, all_products

bp = Blueprint('customer_chat', __name__)


def signer():
    key = os.getenv('CHATBOT_TOOL_SECRET', '')
    if len(key) < 32:
        abort(503)
    return URLSafeTimedSerializer(key, salt='rocsur-read-only-tools-v1')


def verify_tool_request():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get('capability'), str):
        abort(401)
    try:
        signed = signer().loads(data['capability'], max_age=60)
    except (BadSignature, SignatureExpired):
        abort(401)
    if not isinstance(signed, dict) or not isinstance(signed.get('message'), str):
        abort(401)
    return signed


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if not unicodedata.combining(c))


def answer(message, customer_id=None, context=None, action=None, product_ids=None, cart_items=None):
    from shopping_assistant import respond, response, base_context, action as suggestion
    q=normalize(message);ctx=base_context(context)
    if action=='orders' or re.search(r'\b(?:mis? pedidos?|mi orden|compra realizada|seguimiento|estado (?:del?|de mi) pedido)\b',q):
        if not customer_id:
            return response('Inicia sesión en Mi cuenta para consultar tus pedidos. Los pedidos anteriores como invitado se consultan en Consulta tu pedido.',ctx,
                actions=[suggestion('Iniciar sesión',kind='account'),suggestion('Consultar pedido invitado',kind='tracking')],intent='orders')
        with connect() as db, db.cursor() as cursor:
            cursor.execute("SELECT order_number,status,total,created_at FROM orders WHERE JSON_UNQUOTE(JSON_EXTRACT(customer,'$.account_id'))=%s ORDER BY created_at DESC LIMIT 5", (customer_id,))
            orders=cursor.fetchall()
        labels={'pendiente':'Pendiente de confirmación','confirmado':'Confirmado','preparando':'En preparación','enviado':'Enviado','entregado':'Entregado','cancelado':'Cancelado'}
        result=[{'number':o['order_number'],'status':labels.get(o['status'],o['status']),'total':o['total'],'date':o['created_at'].isoformat() if hasattr(o['created_at'],'isoformat') else str(o['created_at'])} for o in orders]
        text='\n'.join(f"{o['number']}: {o['status']} · S/ {o['total']/100:,.2f}" for o in result)
        return response(text or 'Todavía no tienes pedidos asociados a esta cuenta.',ctx,orders=result,
            actions=[suggestion('Consultar seguimiento',kind='tracking'),suggestion('Hablar con asesor',kind='advisor')],intent='orders')
    return respond(message,all_products,ctx,action,product_ids,cart_items)


@bp.get('/cuenta')
def account():
    return render_template('account.html', title='Mi cuenta · ROCSUR')


@bp.post('/api/customer/register')
def register_customer():
    current_app.extensions['rocsur_limited']('customer-register', 5)
    data = request.get_json() or {}
    email = str(data.get('email', '')).strip().lower()
    password = data.get('password', '')
    name = str(data.get('name', '')).strip()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email) or len(email) > 200 or not isinstance(password, str) or not 12 <= len(password) <= 128 or not 2 <= len(name) <= 100:
        return jsonify(error='Revisa el nombre, correo y contraseña de al menos 12 caracteres.'), 400
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT id FROM customers WHERE email=%s', (email,))
        if cursor.fetchone():
            return jsonify(error='No se pudo crear la cuenta con esos datos.'), 409
        customer_id = str(uuid.uuid4())
        cursor.execute('INSERT INTO customers(id,email,name,password_hash) VALUES (%s,%s,%s,%s)', (customer_id, email, name, generate_password_hash(password)))
        db.commit()
    session.clear()
    session.update(customer_id=customer_id, customer_name=name, csrf=secrets.token_hex(32))
    return jsonify(ok=True), 201


@bp.post('/api/customer/login')
def login_customer():
    current_app.extensions['rocsur_limited']('customer-login', 10)
    data = request.get_json() or {}
    email = str(data.get('email', '')).strip().lower()[:200]
    password = data.get('password', '')
    if not isinstance(password, str) or len(password) > 128:
        abort(400)
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT id,name,password_hash FROM customers WHERE email=%s', (email,))
        customer = cursor.fetchone()
    # Same expensive hash check for unknown accounts.
    valid = check_password_hash(customer['password_hash'] if customer else current_app.extensions['customer_dummy_hash'], password)
    if not customer or not valid:
        return jsonify(error='Correo o contraseña incorrectos.'), 401
    session.clear()
    session.update(customer_id=customer['id'], customer_name=customer['name'], csrf=secrets.token_hex(32))
    return jsonify(ok=True)


@bp.post('/api/customer/logout')
def logout_customer():
    session.clear()
    return jsonify(ok=True)


@bp.post('/api/internal/chat-tools')
def tools():
    signed = verify_tool_request()
    return jsonify(answer(signed['message'],signed.get('customer_id'),signed.get('context'),signed.get('action'),signed.get('product_ids'),signed.get('cart_items')))


def conversation_history(conversation):
    if not conversation:return []
    with connect() as db,db.cursor() as cursor:
        cursor.execute('SELECT history FROM chat_sessions WHERE id=%s',(conversation,))
        row=cursor.fetchone()
    data=json.loads(row['history']) if row and isinstance(row['history'],str) else row['history'] if row else []
    return data[-12:] if isinstance(data,list) else []


from threading import BoundedSemaphore
_webhook_slots=BoundedSemaphore(2)


def workflow_answer(signed):
    """Reserve workers for n8n callbacks; same read-only engine on outage."""
    url=os.getenv('N8N_WEBHOOK_URL','');secret=os.getenv('CHATBOT_WEBHOOK_SECRET','')
    if not url or len(secret)<32:
        return answer(signed['message'],signed.get('customer_id'),signed.get('context'),signed.get('action'),signed.get('product_ids'),signed.get('cart_items'))
    acquired=_webhook_slots.acquire(blocking=False)
    if acquired:
        try:
            body=json.dumps({'capability':signer().dumps(signed)}).encode()
            req=Request(url,body,{'Content-Type':'application/json','X-Rocsur-Webhook':secret})
            with urlopen(req,timeout=8) as response:result=json.loads(response.read(65536))
            if not isinstance(result,dict) or not isinstance(result.get('reply'),str) or not isinstance(result.get('products'),list):raise ValueError('Unexpected workflow response')
            result['transport']='n8n'
            return result
        except (URLError,TimeoutError,ValueError,OSError):
            current_app.logger.warning('Shopping assistant used the local read-only fallback')
        finally:_webhook_slots.release()
    result=answer(signed['message'],signed.get('customer_id'),signed.get('context'),signed.get('action'),signed.get('product_ids'),signed.get('cart_items'))
    result['transport']='local'
    return result


@bp.post('/api/chat')
def chat():
    current_app.extensions['rocsur_limited']('chat',60)
    data=request.get_json() or {};message=data.get('message','');requested_action=data.get('action')
    allowed={'guide','details','compare','quote','cart','orders'}
    if not isinstance(message,str) or len(message)>600 or requested_action is not None and (not isinstance(requested_action,str) or requested_action not in allowed):
        return jsonify(error='Revisa la consulta o la acción solicitada.'),400
    if not message.strip() and not requested_action:return jsonify(error='Escribe una consulta.'),400
    ids=data.get('productIds',[]);items=data.get('items',[])
    if not isinstance(ids,list) or len(ids)>4 or any(not isinstance(pid,str) or not 1<=len(pid)<=180 for pid in ids):
        return jsonify(error='Elige hasta cuatro productos válidos.'),400
    if not isinstance(items,list) or len(items)>20 or any(not isinstance(x,dict) or not isinstance(x.get('id'),str) or not 1<=len(x['id'])<=180 or type(x.get('quantity')) is not int or not 1<=x['quantity']<=20 for x in items):
        return jsonify(error='Revisa las cantidades del carrito.'),400
    if len({x['id'] for x in items})!=len(items):return jsonify(error='El carrito contiene productos repetidos.'),400
    conversation=session.setdefault('chat_id',str(uuid.uuid4()))
    history=conversation_history(conversation)
    previous=next((m.get('result',{}).get('context') for m in reversed(history) if m.get('role')=='assistant' and isinstance(m.get('result'),dict)),None)
    signed={'message':message.strip(),'customer_id':session.get('customer_id'),'session':conversation,
            'context':previous,'action':requested_action,'product_ids':ids,'cart_items':[{'id':x['id'],'quantity':x['quantity']} for x in items]}
    result=workflow_answer(signed)
    with connect() as db,db.cursor() as cursor:
        cursor.execute('SELECT history FROM chat_sessions WHERE id=%s FOR UPDATE',(conversation,))
        row=cursor.fetchone()
        latest=json.loads(row['history']) if row and isinstance(row['history'],str) else row['history'] if row else []
        history=(latest+[{'role':'user','text':message.strip() or {'cart':'Revisar mi carrito','compare':'Comparar mi selección','quote':'Preparar mi cotización','orders':'Consultar mis pedidos','details':'Ver características','guide':'Ayúdame a elegir'}.get(requested_action,'Mi consulta')},{'role':'assistant','text':result['reply'],'result':result}])[-12:]
        cursor.execute('INSERT INTO chat_sessions(id,history) VALUES(%s,%s) ON DUPLICATE KEY UPDATE history=VALUES(history)',(conversation,json.dumps(history)))
        cursor.execute('DELETE FROM chat_sessions WHERE updated_at < NOW() - INTERVAL 7 DAY LIMIT 100')
        db.commit()
    return jsonify(result)


@bp.get('/api/chat/history')
def history():
    return jsonify(messages=conversation_history(session.get('chat_id')))


@bp.post('/api/chat/reset')
def reset_chat():
    current_app.extensions['rocsur_limited']('chat-reset',20)
    session.pop('chat_id',None)
    return jsonify(ok=True)


def install(app, limited):
    app.extensions['rocsur_limited'] = limited
    app.extensions['customer_dummy_hash'] = generate_password_hash(secrets.token_urlsafe(32))
    app.register_blueprint(bp)
