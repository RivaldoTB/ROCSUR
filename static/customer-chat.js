(()=>{'use strict';if(window.rocsurChatLoaded)return;window.rocsurChatLoaded=true;
const $=s=>document.querySelector(s),token=()=>$('meta[name="csrf-token"]').content;
const money=n=>new Intl.NumberFormat('es-PE',{style:'currency',currency:'PEN'}).format(n/100);
async function post(url,data){const c=new AbortController(),timer=setTimeout(()=>c.abort(),22000);try{const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':token()},body:JSON.stringify(data),signal:c.signal});let v;try{v=await r.json()}catch{throw Error('No pudimos completar la consulta. Inténtalo de nuevo.')}if(!r.ok)throw Error(v.error||'No se pudo completar la solicitud.');return v}finally{clearTimeout(timer)}}
const account=$('#customer-account'),status=$('#account-status');
account?.addEventListener('submit',async e=>{e.preventDefault();try{await post('/api/customer/'+e.submitter.value,Object.fromEntries(new FormData(account)));location.reload()}catch(err){status.textContent=err.message}});
$('#account-logout')?.addEventListener('click',async()=>{try{await post('/api/customer/logout',{});location.reload()}catch(err){status.textContent=err.message}});
const dialog=$('#rocsur-chat'),messages=$('#chat-messages');if(!dialog)return;
let busy=false,loaded=false,selected=new Set();
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=String(text);return n}
function button(label,fn,cls='chat-action'){const b=el('button',cls,label);b.type='button';b.addEventListener('click',fn);return b}
function link(label,href,cls='chat-action'){const a=el('a',cls,label);a.href=href;return a}
function scroll(){messages.scrollTop=messages.scrollHeight}
function line(text,role='assistant'){const n=el('p','chat-message '+role,text);messages.append(n);return n}
function media(p){if(typeof p!=='string')return '/static/images/monitor.webp';if(p.startsWith('/media/cms/')||p.startsWith('/static/'))return p;return '/static/'+p.replace(/^\//,'').replace(/^catalog-assets\//,'catalog-thumbs/')}
function preferences(ctx){const f=ctx?.filters||{},bar=$('#chat-preferences');bar.replaceChildren();for(const v of [f.category,f.brand?.toUpperCase(),f.max_price?'Hasta '+money(f.max_price):null,f.ram?f.ram+' GB RAM mínimo':null,f.gpu?.toUpperCase(),f.discount?'En descuento':null])if(v)bar.append(el('span','',v));bar.hidden=!bar.children.length}
function selection(){const bar=$('#chat-selection');bar.hidden=!selected.size;$('#chat-selection-count').textContent=selected.size+'/4 seleccionados';$('#chat-compare').disabled=selected.size<2;for(const c of messages.querySelectorAll('[data-chat-select]'))c.checked=selected.has(c.dataset.chatSelect)}
async function feedback(fn){try{await fn()}catch(err){line(err.message||'No pudimos completar esta acción.');scroll()}}
function productCard(p){if(!p||typeof p.id!=='string'||typeof p.slug!=='string'||typeof p.name!=='string')return null;
 const card=el('article','chat-product-card'),top=el('div','chat-product-main'),img=el('img');img.src=media(p.image);img.alt=p.name;img.loading='lazy';img.width=76;img.height=76;
 const copy=el('div','chat-product-copy');copy.append(el('small','chat-product-brand',p.brand+(p.custom?' · Configurable':'')),link(p.name,'/producto/'+encodeURIComponent(p.slug),'chat-product-title'),el('strong','chat-product-price',money(p.price)),el('small','chat-product-stock',(p.stock?'Stock ref.: '+p.stock+' unid.':'Sin existencias registradas')+(p.discount?' · −'+p.discount+'% ref.':'')));top.append(img,copy);card.append(top);
 const facts=el('div','chat-product-facts');for(const [k,v] of ['Procesador','Gráficos','Memoria RAM','Almacenamiento SSD','Pantalla','Frecuencia'].filter(k=>p.specs?.[k]).slice(0,3).map(k=>[k,p.specs[k]])){const n=el('span','',v);n.title=k;facts.append(n)}card.append(facts);if(p.reason)card.append(el('p','chat-product-reason',p.reason));
 const controls=el('div','chat-product-controls'),label=el('label','chat-check'),check=el('input');check.type='checkbox';check.dataset.chatSelect=p.id;check.checked=selected.has(p.id);check.setAttribute('aria-label','Seleccionar '+p.name);check.addEventListener('change',()=>{if(check.checked&&selected.size>=4){check.checked=false;line('Puedes seleccionar hasta cuatro equipos. Quita uno para elegir otro.');scroll();return}check.checked?selected.add(p.id):selected.delete(p.id);selection()});label.append(check,document.createTextNode(' Seleccionar'));
 const add=button('Añadir al carrito ＋',()=>feedback(async()=>{add.disabled=true;try{if(!window.rocsurAssistantShop)throw Error('Actualiza la página para usar el carrito.');await window.rocsurAssistantShop.addMany([{id:p.id,quantity:1}]);line('Añadí '+p.name+' a tu carrito. Puedes revisarlo desde “Mi carrito”.');scroll()}finally{add.disabled=!p.stock}}),'chat-add');add.disabled=!p.stock;
 controls.append(label,add,button('Detalles',()=>send({action:'details',productIds:[p.id]},'Ver características de '+p.name)));card.append(controls);return card}
function comparison(data){const box=el('section','chat-comparison'),table=el('table');table.append(el('caption','','Comparación de tu selección'));const head=el('tr');head.append(el('th','','Característica'));for(const p of data.products||[])head.append(el('th','',p.name));const thead=el('thead');thead.append(head);table.append(thead);const body=el('tbody');for(const row of [{label:'Precio referencial',values:data.products.map(p=>money(p.price))},...(data.rows||[])]){const tr=el('tr');tr.append(el('th','',row.label));for(const v of row.values)tr.append(el('td','',v));body.append(tr)}table.append(body);box.append(table);messages.append(box)}
function download(text){const blob=new Blob(['ROCSUR · SOLICITUD DE COTIZACIÓN\n\n'+text+'\n\nDocumento referencial. No constituye pedido ni comprobante de pago.'],{type:'text/plain;charset=utf-8'}),url=URL.createObjectURL(blob),a=link('Descargar',url);a.download='ROCSUR-cotizacion-referencial.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function quote(data){const box=el('section','chat-quote');box.append(el('small','chat-quote-label','TU SELECCIÓN / A CONFIRMAR'),el('h3','','Resumen de cotización'));for(const p of data.items||[]){const row=el('div','chat-quote-row');row.append(el('span','',p.quantity+' × '+p.name),el('strong','',money(p.price*p.quantity)));box.append(row)}const total=el('div','chat-quote-total');total.append(el('span','','Total referencial'),el('strong','',money(data.total)));box.append(total);if(data.warnings?.length)box.append(el('p','chat-quote-warning','La cantidad supera el stock registrado de '+data.warnings.length+' producto(s). Confirma disponibilidad con el asesor.'));
 const controls=el('div','chat-actions');controls.append(button('Descargar resumen',()=>download(data.text)));try{const url=new URL(data.whatsapp);if(url.origin==='https://wa.me'&&url.pathname==='/51950407244'){const a=link('Solicitar por WhatsApp ↗',url.href,'chat-primary-action');a.target='_blank';a.rel='noopener noreferrer';controls.append(a)}}catch{}
 if(data.fromCart)controls.append(link('Continuar al pedido →','/checkout','chat-primary-action'));else controls.append(button('Añadir selección al carrito',()=>feedback(async()=>{if(!window.rocsurAssistantShop)throw Error('Actualiza la página para usar el carrito.');await window.rocsurAssistantShop.addMany(data.items.map(p=>({id:p.id,quantity:p.quantity})));line('Tu selección ya está en el carrito. Revisa cantidades y disponibilidad antes de continuar.');scroll()}),'chat-primary-action'));
 box.append(controls,el('small','chat-quote-note','WhatsApp abre un mensaje preparado: tú decides cuándo enviarlo. Envío, licencia y garantía se confirman por separado.'));messages.append(box)}
function actions(items){const row=el('div','chat-actions');for(const a of (items||[]).slice(0,6)){let b;if(a.kind==='advisor'){b=link(a.label,'https://wa.me/51950407244?text=Hola%20ROCSUR%2C%20necesito%20asesor%C3%ADa%20para%20elegir%20un%20equipo.');b.target='_blank';b.rel='noopener noreferrer'}else if(a.kind==='account')b=link(a.label,'/cuenta');else if(a.kind==='tracking')b=link(a.label,'/mis-pedidos');else if(a.kind==='reset')b=button(a.label,reset);else if(a.kind==='store_compare')b=button(a.label,()=>feedback(async()=>{await window.rocsurAssistantShop.compare(a.productIds||[...selected]);location.href='/comparar'}));else if(a.kind==='cart')b=button(a.label,reviewCart);else if(['compare','quote','details'].includes(a.kind))b=button(a.label,()=>send({action:a.kind,productIds:a.productIds?.length?a.productIds:[...selected]},a.label));else if(a.kind==='message'&&typeof a.message==='string')b=button(a.label,()=>send({message:a.message},a.message));if(b)row.append(b)}if(row.children.length)messages.append(row)}
function render(result,restoring=false){line(result.reply);for(const p of result.products||[]){const n=productCard(p);if(n)messages.append(n)}if(result.comparison)comparison(result.comparison);if(result.quote)quote(result.quote);if(!restoring){actions(result.actions);preferences(result.context)}if(result.catalogUrl?.startsWith('/catalogo'))messages.append(link('Ver resultados en el catálogo ↗',result.catalogUrl,'chat-catalog-link'));selection()}
async function send(data,label){if(busy)return;busy=true;$('#chat-form button').disabled=true;$('#chat-working').hidden=false;messages.setAttribute('aria-busy','true');line(label||data.message||'Mi consulta','user');scroll();try{render(await post('/api/chat',data))}catch(err){line(err.name==='AbortError'?'La consulta tardó más de lo esperado. Puedes intentarlo de nuevo o contactar al asesor.':err.message);actions([{label:'Contactar a un asesor',kind:'advisor'}])}finally{busy=false;$('#chat-form button').disabled=false;$('#chat-working').hidden=true;messages.removeAttribute('aria-busy');scroll();$('#chat-input').focus()}}
function reviewCart(){let items=[];try{items=window.rocsurAssistantShop?.cart()||[]}catch{}send({action:'cart',items},'Revisar mi carrito y calcular el total')}
function welcome(){line('Hola. Te ayudo a encontrar tu equipo, comparar opciones y preparar tu compra. ¿Por dónde empezamos?');actions([{label:'Ayúdame a elegir',kind:'message',message:'Ayúdame a elegir'},{label:'Revisar mi carrito',kind:'cart'},{label:'Mis pedidos',kind:'message',message:'Mis pedidos'}])}
async function reset(){if(busy)return;try{await post('/api/chat/reset',{});messages.replaceChildren();selected.clear();preferences({});selection();welcome();scroll();$('#chat-input').focus()}catch(err){line(err.message)}}
const launcher = $('#chat-open');
const panelState = 'rocsur-chat-open';

function setPanelOpen(open) {
  dialog.hidden = !open;
  launcher.setAttribute('aria-expanded', String(open));
  try { sessionStorage.setItem(panelState, String(open)); } catch {}
}

async function openPanel(focusInput) {
  setPanelOpen(true);
  if (focusInput) $('#chat-input').focus({preventScroll: true});
  if(!loaded){loaded=true;try{const r=await fetch('/api/chat/history',{cache:'no-store'});if(!r.ok)throw Error();const data=await r.json();let last;for(const m of data.messages||[]){if(m.role==='assistant'&&m.result){render(m.result,true);last=m.result}else line(m.text,m.role)}if(last){preferences(last.context);actions(last.actions)}}catch{}if(!messages.children.length)welcome();scroll()}
}

function closePanel() {
  setPanelOpen(false);
  launcher.focus({preventScroll: true});
}

launcher.addEventListener('click', () => openPanel(true));
$('#chat-close').addEventListener('click', closePanel);
dialog.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !event.defaultPrevented) {
    event.preventDefault();
    closePanel();
  }
});
try {
  if (sessionStorage.getItem(panelState) === 'true') openPanel(false);
} catch {}
$('#chat-reset').addEventListener('click',reset);
$('#chat-form').addEventListener('submit',e=>{e.preventDefault();const input=$('#chat-input'),message=input.value.trim();if(!message||busy)return;input.value='';if(/\bcarrito\b/i.test(message)){reviewCart();return}send({message},message)});
for(const b of dialog.querySelectorAll('[data-chat-quick]'))b.addEventListener('click',()=>{const k=b.dataset.chatQuick;if(k==='cart')reviewCart();else if(k==='orders')send({action:'orders'},'Consultar mis pedidos');else if(k==='offers')send({message:'Mostrar opciones solo con descuento'},'Buscar ofertas');else send({action:'guide'},'Ayúdame a elegir')});
$('#chat-compare').addEventListener('click',()=>send({action:'compare',productIds:[...selected]},'Comparar mi selección'));$('#chat-quote').addEventListener('click',()=>send({action:'quote',productIds:[...selected]},'Preparar cotización de mi selección'));$('#chat-clear-selection').addEventListener('click',()=>{selected.clear();selection()});
})();
