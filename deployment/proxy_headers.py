"""Trust Pages forwarding only after verifying the shared origin key."""
import hmac,ipaddress
from urllib.parse import urlsplit

class TrustedPagesProxy:
    def __init__(self, app, public_url, shared_key, allow_signed_tools=False):
        public=urlsplit(public_url)
        if public.scheme!='https' or not public.hostname or public.username or public.password or public.path not in ('','/') or public.query or public.fragment:
            raise ValueError('PUBLIC_URL must be an HTTPS origin without path or credentials')
        if len(shared_key)<32:raise ValueError('ROCSUR_ORIGIN_KEY must contain at least 32 characters')
        self.app=app;self.host=public.netloc;self.shared_key=shared_key
        self.allow_signed_tools=allow_signed_tools
    def __call__(self,environ,start_response):
        supplied=environ.pop('HTTP_X_ROCSUR_ORIGIN_KEY','')
        health=environ.get('PATH_INFO')=='/healthz' and environ.get('REQUEST_METHOD') in ('GET','HEAD')
        # This single read-only endpoint performs its own expiring HMAC check in Flask.
        signed_tools=self.allow_signed_tools and environ.get('PATH_INFO')=='/api/internal/chat-tools' and environ.get('REQUEST_METHOD')=='POST'
        trusted=hmac.compare_digest(supplied.encode(),self.shared_key.encode())
        if not health and not trusted and not signed_tools:
            start_response('403 Forbidden',[('Content-Type','text/plain; charset=utf-8'),('Cache-Control','no-store')])
            return [b'Origin access denied']
        client_ip=environ.pop('HTTP_X_ROCSUR_CLIENT_IP','')
        if trusted and client_ip:
            try:environ['REMOTE_ADDR']=str(ipaddress.ip_address(client_ip))
            except ValueError:pass
        environ['HTTP_HOST']=self.host
        environ['wsgi.url_scheme']='https'
        for name in ('HTTP_X_FORWARDED_HOST','HTTP_X_FORWARDED_PROTO','HTTP_FORWARDED'):
            environ.pop(name,None)
        return self.app(environ,start_response)
