"""Catalog-based, price-independent brand curation. Product records are never changed."""
import json,re,unicodedata
from pathlib import Path
from urllib.parse import urlencode

ROOT=Path(__file__).parent
def token(value):return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',value).encode('ascii','ignore').decode().lower())
ALIASES={'asusrog':'asus','lenovolegion':'lenovo','hpomen':'hp','hpvictus':'hp','dellalienware':'dell','alienware':'dell','acerpredator':'acer','gigabyteaorus':'gigabyte','fifineofficial':'fifine','fifinemicrophone':'fifine','cosmicbyte':'cosmicbyte','kingstontechnology':'kingston'}
LABELS={'msi':'MSI','asus':'ASUS','lenovo':'Lenovo','hp':'HP','dell':'Dell / Alienware','acer':'Acer','gigabyte':'Gigabyte / AORUS','coolermaster':'Cooler Master','apple':'Apple','lg':'LG','nzxt':'NZXT','fifine':'FIFINE','amd':'AMD','nvidia':'NVIDIA','intel':'Intel','epomaker':'Epomaker','deepcool':'DeepCool','kingston':'Kingston'}
PRIORITY=['msi','lenovo','gigabyte','hp','acer','dell','asus','coolermaster','samsung','lg','apple','razer','corsair','nzxt','logitech','kingston']
PREFERRED={'msi':'Katana 15 HX','lenovo':'Legion Pro 5 16IRX10','hp':'Omen 17-DB1002LA','gigabyte':'MO32U2','acer':'Nitro V ANV15','dell':'Alienware AW2525HM','asus':'ROG STRIX G18','coolermaster':'Cosmos Pro Gaming PC','samsung':'Odyssey G8','lg':'27UP850K','apple':'MacBook Air 15'}
try:LOGOS=json.loads((ROOT/'static/brands/manifest.json').read_text(encoding='utf8'))
except FileNotFoundError:LOGOS={}

def brand_key(value):
 key=token(value)
 return ALIASES.get(key,key) or 'multimarca'

def identity(product):
 key=brand_key(product['brand']);entry=LOGOS.get(key,{})
 rog='ROG' in product['brand'].upper() or ' ROG ' in product['name'].upper()
 return {'key':key,'name':product['brand'],'logo':'/static/brands/rog.svg' if rog else entry.get('logo'),'color':entry.get('color','E4002B'),'rog':rog,'wordmark':entry.get('wordmark',False) or rog}

def quality(p):
 """Relative editorial signal from explicit catalog specs, never demonstration prices."""
 text=p['name'].upper()
 gpu=re.search(r'RTX\s*(\d{4})',text); hz=re.search(r'(\d{2,3})\s*HZ',text)
 ram=re.search(r'(\d+)\s*GB\s*(?:RAM|DDR)',text)
 cpu=9 if re.search(r'(?:CORE\s*(?:ULTRA\s*)?I?9|RYZEN\s*(?:AI\s*)?9)',text) else 7 if re.search(r'(?:CORE\s*(?:ULTRA\s*)?I?7|RYZEN\s*(?:AI\s*)?7)',text) else 5 if re.search(r'(?:CORE\s*I?5|RYZEN\s*5)',text) else 0
 score=(int(gpu[1]) if gpu else 0)*10+cpu*250+(min(int(ram[1]),128)*5 if ram else 0)
 score+=2200*bool(re.search(r'\b(?:QD-|W)?OLED\b',text))+1200*bool(re.search(r'\b[45]K\b',text))+(int(hz[1])*3 if hz else 0)
 score+=500*any(t in text for t in ['GAMING','GAMER','LEGION','OMEN','ROG','NITRO','KATANA'])
 return (p['specs'].get('Origen')!='Concepto IA',p['stock']>0,p['category'] in ['Laptops','PCs gamer','Monitores'],score,len(p.get('specs',{})))

def short_name(p):
 name=re.sub(r'^(?:Laptop(?: gamer)?|Monitor(?: plano| curvo| gamer)*|Computadora de escritorio|Tarjeta grafica)\s+','',p['name'],flags=re.I)
 name=re.split(r',|\s[–—]\s',name)[0]
 return name if len(name)<=72 else name[:69].rsplit(' ',1)[0]+'…'

def campaign_for(group):
 p=group['product'];concept=p['specs'].get('Origen')=='Concepto IA'
 copy={'Laptops':'Movilidad y rendimiento. Compara procesador, gráfica, memoria y almacenamiento.','PCs gamer':'El centro de tu próximo setup. Revisa los componentes y la configuración del equipo.','Monitores':'Detalle, fluidez y una nueva perspectiva. Elige por resolución, panel y frecuencia.'}
 return {'key':'brand-'+group['key'],'product':p,'kicker':('DISEÑO CONCEPTUAL' if concept else 'SELECCIÓN '+group['name'].upper()),'title':short_name(p),'text':'Diseño visual inspirado en la marca. La configuración se confirma con un asesor.' if concept else copy.get(p['category'],'Completa tu equipo con una selección de la marca. Revisa sus características antes de elegir.'),'button':'Ver equipo' if p['category'] in ['Laptops','PCs gamer'] else 'Ver producto','href':'/producto/'+p['slug']}

def collections(products):
 groups={}
 for p in products:
  key=brand_key(p['brand']);g=groups.setdefault(key,{'key':key,'name':LABELS.get(key,p['brand']),'members':set(),'items':[]})
  g['members'].add(p['brand']);g['items'].append(p)
 result=[]
 for key,g in groups.items():
  pool=sorted(g.pop('items'),key=quality,reverse=True)
  preferred=PREFERRED.get(key,'').casefold()
  selected=next((p for p in pool if preferred and preferred in p['name'].casefold() and p['stock']>0 and p['specs'].get('Origen')!='Concepto IA'),pool[0])
  g.update(count=len(pool),members=sorted(g['members']),product=selected,logo=LOGOS.get(key,{}).get('logo'),color=LOGOS.get(key,{}).get('color','E4002B'),href='/catalogo?'+urlencode({'grupo_marca':key}))
  g['campaign']=campaign_for(g);result.append(g)
 return sorted(result,key=lambda g:(PRIORITY.index(g['key']) if g['key'] in PRIORITY else 999,g['name'].casefold()))
