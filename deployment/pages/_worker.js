// Pages serves assets; Python/MySQL remains the authoritative application.
export default {
  async fetch(request,env) {
    const url=new URL(request.url);
    // Only human visits. Forward provider notifications unchanged to Flask.
    if (url.pathname === '/api/mercado-pago/webhook' && ['GET','HEAD'].includes(request.method)) {
      const html = `<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Notificaciones de Mercado Pago | ROCSUR</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f5f7;color:#151519;font:17px/1.55 system-ui,sans-serif}
header{background:#101014;color:white;border-bottom:5px solid #d60020;padding:18px 6%;font:bold 25px system-ui;letter-spacing:2px}
main{max-width:650px;margin:8vh auto;padding:clamp(22px,5vw,48px);background:white;border:1px solid #dddde3}
small{color:#ba001c;font-weight:750;letter-spacing:2px}h1{font-size:clamp(28px,5vw,40px);line-height:1.12;margin:14px 0 24px}
p{color:#45454e}aside{border-left:4px solid #d60020;background:#fff4f5;padding:15px;margin:24px 0}
a{display:inline-block;padding:12px 20px;background:#c90020;color:white;text-decoration:none;font-weight:bold}a:hover{background:#980018}
</style><header>ROCSUR</header><main><small>INTEGRACIÓN DE PAGOS</small>
<h1>Notificaciones de Mercado Pago</h1>
<p>Mercado Pago usa esta dirección para avisar a ROCSUR cuando cambia el estado de una operación.</p>
<p>Al recibir una notificación firmada por POST, el servidor verifica la firma y consulta a Mercado Pago para comparar el importe, la moneda y la referencia del pedido.</p>
<aside>Esta página es informativa. Abrirla no realiza un cobro ni confirma el estado de un pago.</aside>
<a href="/">Volver a ROCSUR →</a></main></html>`;
      return new Response(request.method === 'HEAD' ? null : html, {headers:{
        'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store',
        'X-Robots-Tag':'noindex, nofollow','Referrer-Policy':'no-referrer',
        'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
      }});
    }
    if(url.pathname.startsWith('/static/'))return env.ASSETS.fetch(request);
    if(env.ROCSUR_MAINTENANCE==='1'&&!['GET','HEAD','OPTIONS'].includes(request.method))return new Response(JSON.stringify({error:'Estamos actualizando la tienda. Tu carrito se conserva; vuelve a intentarlo en unos minutos.'}),{status:503,headers:{'content-type':'application/json; charset=utf-8','cache-control':'no-store','retry-after':'60'}});
    if(!env.ROCSUR_ORIGIN_URL||!env.ROCSUR_ORIGIN_KEY)return new Response('La tienda está en configuración.',{status:503,headers:{'content-type':'text/plain; charset=utf-8','cache-control':'no-store'}});
    let origin;try{origin=new URL(env.ROCSUR_ORIGIN_URL)}catch{return new Response('Origin configuration unavailable',{status:503})}
    if(origin.protocol!=='https:'||origin.username||origin.password||origin.pathname!=='/'||origin.search||origin.hash||origin.host===url.host)return new Response('Origin configuration unavailable',{status:503});
    origin.pathname=url.pathname;origin.search=url.search;
    const headers=new Headers(request.headers);
    for(const name of ['host','forwarded','x-forwarded-host','x-forwarded-proto','x-rocsur-origin-key'])headers.delete(name);
    headers.set('X-Rocsur-Origin-Key',env.ROCSUR_ORIGIN_KEY);
    headers.set('X-Rocsur-Client-IP',request.headers.get('CF-Connecting-IP')||'');
    try{const response=await fetch(new Request(origin,{method:request.method,headers,body:['GET','HEAD'].includes(request.method)?undefined:request.body,duplex:'half',redirect:'manual'}));const result=new Response(response.body,response);result.headers.set('Cache-Control','no-store');return result}
    catch{return new Response('La tienda no está disponible temporalmente.',{status:503,headers:{'content-type':'text/plain; charset=utf-8','cache-control':'no-store'}})}
  }
};
