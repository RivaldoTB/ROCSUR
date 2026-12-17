"""Production entry point; local app.py continues listening on loopback."""
import os,time
from urllib.parse import urlsplit
from waitress import serve
from db import initialize,connect
from app import app
from deployment.proxy_headers import TrustedPagesProxy
from deployment.bootstrap_mysql import bootstrap_mysql

if __name__=='__main__':
    for name,size in [('SECRET_KEY',32),('ADMIN_PASSWORD',16),('ROCSUR_ORIGIN_KEY',32)]:
        if len(os.environ.get(name,''))<size:raise SystemExit(f'Set a production {name} with at least {size} characters')
    public=os.environ.get('PUBLIC_URL','https://rocsur.pages.dev')
    secured=TrustedPagesProxy(app,public,os.environ['ROCSUR_ORIGIN_KEY'],allow_signed_tools=os.getenv('CHATBOT_ENABLED')=='1')
    app.config['SESSION_COOKIE_SECURE']=True
    bootstrap_mysql()
    for attempt in range(18):
        try:initialize();break
        except Exception:
            if attempt==17:raise
            print("Esperando la base MySQL...",flush=True);time.sleep(5)
    @app.get('/healthz')
    def origin_health():
        try:
            with connect(connect_timeout=3) as db,db.cursor() as cur:cur.execute('SELECT 1')
            return {'status':'ok'},200,{'Cache-Control':'no-store'}
        except Exception:return {'status':'unavailable'},503,{'Cache-Control':'no-store'}
    serve(secured,host='0.0.0.0',port=int(os.environ.get('PORT','8080')),threads=int(os.environ.get('WAITRESS_THREADS','8')))
