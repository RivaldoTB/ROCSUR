// Read-only proof against the same private Directus service. No secrets printed.
const crypto = require('node:crypto');
const fields = ['id','slug','name','brand','category','description','specs',
  'image','images','badge','configurationType','descriptionIntro',
  'descriptionSections','editorialRevision','descriptionLayoutSource'];
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') return Object.fromEntries(Object.keys(value).sort().map(k => [k, canonical(value[k])]));
  return value;
}
async function main() {
  const base = 'http://127.0.0.1:8055';
  let token = process.env.ADMIN_TOKEN;
  let response = await fetch(base + '/users/me', {headers:{Authorization:'Bearer '+token}});
  if ([401,403].includes(response.status)) {
    response = await fetch(base+'/auth/login', {method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({email:process.env.ADMIN_EMAIL,password:process.env.ADMIN_PASSWORD})});
    if (!response.ok) throw new Error('Directus authentication failed: HTTP '+response.status);
    token = (await response.json()).data.access_token;
  } else if (!response.ok) throw new Error('Directus unavailable: HTTP '+response.status);
  response = await fetch(base+'/items/products?limit=-1&sort=id&fields=id,slug,name,brand,category,payload',
    {headers:{Authorization:'Bearer '+token}});
  if (!response.ok) throw new Error('Catalog read failed: HTTP '+response.status);
  const rows = (await response.json()).data;
  const products = rows.map(row => {
    const payload = typeof row.payload==='string' ? JSON.parse(row.payload) : row.payload;
    return {...payload,id:row.id,slug:row.slug,name:row.name,brand:row.brand,category:row.category};
  }).sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
  const documents = products.map(p=>Object.fromEntries(fields.map(k=>[k,p[k]??null])));
  const digest = crypto.createHash('sha256').update(JSON.stringify(canonical(documents)),'utf8').digest('hex');
  const report = {platform:'Directus private API',products:products.length,
    materialized:products.filter(p=>p.editorialRevision>=1).length,
    custom_configurations:products.filter(p=>p.configurationType==='custom').length,
    complete_custom_descriptions:products.filter(p=>p.configurationType==='custom' && p.descriptionSections?.length===4 && p.specs?.['Procesador']).length,
    obsolete_labels:products.filter(p=>JSON.stringify(p).includes('Concepto IA')).length,
    editorial_sha256:digest};
  console.log(JSON.stringify(report));
  if (report.products!==2303 || report.materialized!==2303 || report.complete_custom_descriptions!==250 || report.obsolete_labels) process.exitCode=1;
}
if (require.main===module) main().catch(error=>{console.error(error.message);process.exitCode=1;});
module.exports={canonical,fields};
