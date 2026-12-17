"""Public catalog projection. Preserve stored records and commercial values.

Custom selections are offered as configurations to quote, not official SKUs.
Technical fields are extracted only from an identified model's own title.
"""
import re
import hashlib
from copy import deepcopy
from urllib.parse import urlparse

COMPLETE_SETS = {
    'pc-gamer-amd-ryzen-7-5700g-16gb-ram-ssd-1tb-monitor-24-full-hd-teclado-m-ccdd8920c',
    'pc-gamer-amd-ryzen-7-5700g-16gb-ram-ssd-1tb-monitor-curvo-27-full-hd-tec-3784dc344',
    'pc-gamer-amd-ryzen-7-5700g-16gb-ram-ssd-500gb-hdd-1tb-monitor-curvo-27-f-d04b047a0',
    'pc-intel-core-i7-6th-16gb-ram-1tb-disco-480gb-ssd-monitor-27-fhd-teclado-0704c3d6a',
}
INTERNAL_FIELDS = {'Origen', 'Colección', 'Inspiración visual', 'Fuente', 'Precio', 'Disponibilidad', 'Categoría'}

def is_public(p):
    return bool(p)

def custom_selection(p):
    """Complete reference configurations; never claim they are official SKUs."""
    result=deepcopy(p)
    brand=p.get('brand','ROCSUR')
    match=re.search(r'(\d{2})$',p.get('name',''))
    number=int(match.group(1)) if match else 1
    code=f'R{number:02d}'
    category=p.get('category')
    specs={'Marca de referencia':brand,'Modalidad':'Configuración de referencia para cotización',
           'Imagen':'Imagen referencial','Precio':p['specs'].get('Precio','Precio referencial'),
           'Disponibilidad':'Sujeta a cotización y confirmación','Origen':'Imagen referencial'}
    if category=='Laptops':
        reference=laptop_reference(brand,number)
        declared=technical_specs(reference)
        specs.update({k:v for k,v in declared.items() if k not in ['Marca','Incluye']})
        model=re.split(r'\s+\d{2}(?:[.,]\d)?\s*["”″]',reference['name'],maxsplit=1)[0]
        model=re.sub(r'^(?:Combo:\s*)?Laptop(?: gamer)?\s*','',model,flags=re.I)
        result['name']=f'Laptop {model} · Referencia {code}'
        specs['Modelo de referencia']=reference['name']
        specs['Fuente']=reference.get('specs',{}).get('Fuente','')
        intro=f'Selección portátil {code} con una configuración de referencia basada en {model}. Combina las características declaradas del equipo de referencia para orientar tu elección de hardware, pantalla y sistema operativo.'
        use='Pensada para comparar opciones de estudio, trabajo, creación de contenido y entretenimiento. La compatibilidad y los requisitos de cada aplicación deben revisarse para la versión elegida; no se promete una tasa de cuadros por segundo ni autonomía fija.'
        note='La imagen es referencial y puede mostrar un acabado diferente. La cotización identificará el modelo y número de parte exactos, accesorios, estado del equipo, garantía y licencia del sistema operativo antes de confirmar el pedido.'
    else:
        tier=DESKTOP_REFERENCES[(number-1)%len(DESKTOP_REFERENCES)]
        specs.update(tier['specs'])
        label='Set completo' if category=='Sets completos' else 'PC gamer'
        result['name']=f'{label} ROCSUR {tier["label"]} · {brand} · {code}'
        specs['Estética de referencia']=brand+' · acabado según cotización'
        if category=='Sets completos':
            specs['Monitor propuesto']=tier['monitor']
            specs['Periféricos propuestos']='Teclado USB, mouse USB y audífonos con micrófono; modelos a elegir'
            specs['Composición propuesta']='Torre + monitor + teclado + mouse + audífonos'
        intro=f'{label} {code} de la línea ROCSUR {tier["label"]}, con una propuesta de componentes para una cotización personalizada. La composición visual toma como referencia el estilo {brand}; se trata de un armado multimarca y no de un modelo oficial de esa marca.'
        use=tier['use']+' El desempeño final depende del juego o aplicación, resolución, ajustes gráficos, controladores y componentes confirmados.'
        note='La configuración indicada es una propuesta, no una comprobación del interior del equipo ilustrado. En la cotización se definirán los modelos exactos, compatibilidad, refrigeración, conexiones, accesorios, garantía y disponibilidad. Las marcas de cada componente pueden ser diferentes a la estética de la imagen.'
    hardware='; '.join(f'{k}: {v}' for k,v in specs.items() if k in ['Procesador','Gráficos','Memoria RAM','Almacenamiento SSD','Pantalla / monitor','Frecuencia de pantalla','Placa base propuesta','Fuente propuesta','Monitor propuesto','Periféricos propuestos'])
    os_value=specs.get('Sistema operativo','Windows 11 Home como opción de cotización; licencia no incluida en el precio referencial')
    specs.setdefault('Sistema operativo',os_value)
    software=('El equipo de referencia se comercializa sin Windows preinstalado. Puedes solicitar una cotización de instalación de Windows 11 con licencia válida, separada del precio referencial.' if re.search(r'FreeDOS|sin sistema|sin Windows',os_value,re.I) else f'Sistema de referencia: {os_value}. La edición y licencia incluidas deben figurar en la cotización; no se anuncia una licencia adicional gratuita.')
    result['description']=intro+' '+hardware+'. '+use+' '+software+' '+note
    result['descriptionSections']=[{'title':'Configuración de referencia','text':hardware+'.'}, {'title':'Uso y posibilidades','text':use}, {'title':'Sistema operativo y software','text':software}, {'title':'Contenido y condiciones de entrega','text':note}]
    result['descriptionIntro']=intro
    result['specs']=specs
    result['configurationType']='custom'
    result['badge']='Configurable'
    return result

DESKTOP_REFERENCES=[
    {'label':'Essential','specs':{'Procesador':'AMD Ryzen 5 5600','Gráficos':'NVIDIA GeForce RTX 4060 8 GB','Memoria RAM':'16 GB DDR4 (2 × 8 GB)','Almacenamiento SSD':'SSD NVMe 500 GB','Placa base propuesta':'B550, socket AM4, memoria DDR4','Fuente propuesta':'550 W, 80 PLUS Bronze o superior; modelo por confirmar'},'monitor':'24 pulgadas, Full HD, modelo y frecuencia a elegir','use':'Propuesta equilibrada para uso diario, multitarea y juegos en Full HD, con memoria en doble canal y almacenamiento de estado sólido.'},
    {'label':'Performance','specs':{'Procesador':'AMD Ryzen 5 7600','Gráficos':'NVIDIA GeForce RTX 4060 8 GB','Memoria RAM':'32 GB DDR5 (2 × 16 GB)','Almacenamiento SSD':'SSD NVMe 1 TB','Placa base propuesta':'B650, socket AM5, memoria DDR5','Fuente propuesta':'650 W, 80 PLUS Bronze o superior; modelo por confirmar'},'monitor':'27 pulgadas, QHD, modelo y frecuencia a elegir','use':'Propuesta para combinar juegos, trabajo y creación de contenido, con mayor capacidad de memoria y espacio para bibliotecas y proyectos.'},
    {'label':'Creator Pro','specs':{'Procesador':'AMD Ryzen 7 7700','Gráficos':'NVIDIA GeForce RTX 4070 SUPER 12 GB','Memoria RAM':'32 GB DDR5 (2 × 16 GB)','Almacenamiento SSD':'SSD NVMe 1 TB','Placa base propuesta':'B650, socket AM5, memoria DDR5','Fuente propuesta':'750 W, 80 PLUS Gold; modelo por confirmar'},'monitor':'27 pulgadas, QHD, modelo y frecuencia a elegir','use':'Propuesta para proyectos creativos, multitarea exigente y juegos con gráficos dedicados, orientada a quien necesita más recursos de procesamiento y memoria gráfica.'},
]

from functools import lru_cache
from pathlib import Path
import json

@lru_cache(maxsize=1)
def reference_catalog():
    return json.loads((Path(__file__).parent/'data/catalog.json').read_text(encoding='utf8'))

@lru_cache(maxsize=64)
def laptop_reference(brand,number):
    rows=reference_catalog()
    pool=[p for p in rows if p.get('category')=='Laptops' and p.get('brand','').casefold()==brand.casefold() and p.get('specs',{}).get('Origen')!='Concepto IA' and p.get('configurationType')!='custom']
    complete=[p for p in pool if all(k in technical_specs(p) for k in ['Procesador','Memoria RAM','Almacenamiento SSD'])]
    if complete:pool=complete
    # Existing source records, not specifications inferred from promotional images.
    if brand=='Apple':
        known=[p for p in pool if re.search(r'\bM[12345]\b',p['name'])]
        if known:pool=known
    def score(p):
        s=technical_specs(p)
        return (bool(re.search(r'Windows 11 Home|macOS',p['name'],re.I)),len(s),bool(re.search(r'ROG|Legion|Omen|Nitro|G15|Katana',p['name'],re.I)))
    pool.sort(key=score,reverse=True)
    return pool[(number-1)%min(3,len(pool))]


def technical_specs(p):
    """Extract declared features, without inferring undeclared components."""
    text=p.get('name', '')
    specs={k:v for k,v in p.get('specs',{}).items() if k not in INTERNAL_FIELDS}
    # Once materialized, editorial fields are owned by MySQL/Directus.
    if p.get('editorialRevision',0)>=1:return specs
    patterns={
        'Procesador': r'Apple\s+M[1-5](?:\s*(?:Pro|Max|Ultra))?|\bM[1-5](?:\s*(?:Pro|Max|Ultra))?\b|(?:AMD\s+)?Ryzen\s+(?:AI\s+)?[3579]\s*[- ]\s*\d{3,5}[A-Z0-9]*|(?:Intel\s+)?Core\s+(?:Ultra\s+)?i?[3579]\s*[- ]\s*\d{3,5}[A-Z0-9]*|\bi[3579]-\d{4,5}[A-Z]*',
        'Gráficos': r'(?:GeForce\s+)?RTX\s*\d{4}(?:\s*Ti)?(?:\s*\d+\s*GB)?|Radeon\s+RX\s*\d{3,4}(?:\s*XT)?(?:\s*\d+\s*GB)?',
        'Memoria RAM': r'\d+\s*GB\s*(?:RAM|(?:LP)?DDR[345X]+)(?:\s*\d{4}\s*MHz)?',
        'Almacenamiento SSD': r'(?:SSD\s*\d+\s*(?:TB|GB)|\d+\s*(?:TB|GB)\s*SSD)',
        'Almacenamiento HDD': r'(?:HDD\s*\d+\s*(?:TB|GB)|\d+\s*(?:TB|GB)\s*(?:HDD|Disco))',
        'Pantalla / monitor': r'(?:monitor\s*(?:curvo\s*)?)?\d{2}(?:[.,]\d)?\s*(?:["″]|pulgadas|inch)(?:\s*(?:Full\s*HD|FHD|WUXGA|QHD|WQXGA|UHD|4K))?',
        'Frecuencia de pantalla': r'\b\d{2,3}\s*Hz\b',
        'Panel': r'\b(?:QD-OLED|W-OLED|OLED|IPS)\b',
        'Sistema operativo': r'Windows\s*(?:10|11)\s*(?:Home|Pro)?|macOS|FreeDOS|sin\s+sistema\s+operativo',
    }
    for key,pattern in patterns.items():
        hit=re.search(pattern,text,re.I)
        if hit and key not in specs: specs[key]=hit.group().strip()
    if p.get('id') in COMPLETE_SETS:
        includes=['Torre','Monitor']
        if re.search(r'teclado',text,re.I):includes.append('Teclado')
        if re.search(r'mouse',text,re.I):includes.append('Mouse')
        specs['Incluye']=' · '.join(includes)
    return specs

def public_product(p):
    if not is_public(p): return None
    if not p.get('editorialRevision'):
        if p.get('specs',{}).get('Origen')=='Concepto IA':p=custom_selection(p)
        if '83NN0058LM' in p.get('name',''):p=legion_product(p)
    result=deepcopy(p)
    result['specs'].update(technical_specs(p))
    if not p.get('editorialRevision') and p.get('id') in COMPLETE_SETS:result['category']='Sets completos'
    # A plain-description edit in the CMS must not be hidden by older panels.
    layout_source=p.get('descriptionLayoutSource')
    if layout_source and layout_source!=hashlib.sha256(p.get('description','').encode('utf8')).hexdigest():
        result.pop('descriptionSections',None)
        result.pop('descriptionIntro',None)
    source=p.get('specs',{}).get('Fuente','')
    result['sourceUrl']=source if urlparse(source).scheme=='https' and urlparse(source).netloc else ''
    result['technicalSpecs']=technical_specs(p)
    return result


def legion_product(p):
    """83NN0058LM: source is Lenovo PSREF, not a Windows-equipped variant."""
    result=deepcopy(p)
    result['name']='Laptop Lenovo Legion Pro 5 16IRX10 · Core i9-14900HX · RTX 5060 · 32 GB · SSD 1 TB (83NN0058LM)'
    result['specs'].update({'Modelo':'83NN0058LM','Procesador':'Intel Core i9-14900HX','Gráficos':'NVIDIA GeForce RTX 5060 8 GB GDDR7','Memoria RAM':'32 GB DDR5-5600 (2 × 16 GB)','Almacenamiento SSD':'SSD NVMe PCIe 4.0, 1 TB','Pantalla / monitor':'16 pulgadas, WQXGA (2560 × 1600), IPS','Frecuencia de pantalla':'240 Hz','Sistema operativo':'Sin sistema operativo de fábrica; Windows no incluido','Software opcional':'Instalación de Windows 11 y licencia válida mediante cotización separada','Fuente':'https://psref.lenovo.com/Detail/Legion_Pro_5_16IRX10?M=83NN0058LM'})
    result['description']='Lenovo Legion Pro 5 16IRX10, número de parte 83NN0058LM, con Intel Core i9-14900HX, GeForce RTX 5060 de 8 GB GDDR7, 32 GB DDR5 y SSD NVMe de 1 TB. Su pantalla IPS de 16 pulgadas ofrece resolución WQXGA de 2560 × 1600 y frecuencia de 240 Hz. Esta versión no incluye sistema operativo de fábrica: el precio no contempla una licencia de Windows. Puedes cotizar por separado la instalación de Windows 11 con licencia válida. Confirma accesorios, garantía, disponibilidad y precio final antes de comprar.'
    return result
