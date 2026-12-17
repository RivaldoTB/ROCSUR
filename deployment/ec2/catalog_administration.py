"""Generate scoped Directus metadata SQL for ROCSUR's catalog administration."""
import json
import sys


def sql(value):
    if value is None:
        return 'NULL'
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    return "CONVERT(X'" + value.encode('utf8').hex() + "' USING utf8mb4)"


def names(label):
    return [{'language': code, 'translation': label} for code in ('es-ES', 'es', 'en-US')]


def configure(categories):
    placements = {
        'rog': 'Portada · ASUS ROG', 'predator': 'Portada · Acer Predator',
        'msi': 'Portada · MSI', 'alienware': 'Portada · Alienware',
        'catalogo': 'Catálogo general', 'familia:perifericos': 'Catálogo · Periféricos',
        **{name: 'Catálogo · ' + name for name in categories},
    }
    fields = [
        ('placement','Ubicación','select-dropdown',None,{'choices':[{'text':label,'value':value} for value,label in placements.items()]},'Dónde aparece el anuncio.'),
        ('title','Título','input',None,None,'Título opcional. Si está vacío, se muestra el nombre del catálogo.'),
        ('product_id','Producto','select-dropdown-m2o','m2o',{'template':'{{name}} · {{brand}}'},'Selecciona un producto. En portada elige un set completo.'),
        ('discount','Descuento (%)','input',None,None,'Descuento sobre el precio actual del catalogo. Si hay varios anuncios activos para el mismo producto, se aplica el mayor porcentaje. Con 0 se conserva el precio del catalogo.'),
        ('active','Activo','boolean','cast-boolean',None,'Desactiva para ocultar el anuncio.'),
        ('sort','Orden','input',None,None,'En portada se usa el primer anuncio activo de cada marca.'),
    ]
    print('START TRANSACTION;')
    cols = ('storefront_ads','campaign','Edita o retira anuncios de portada y de las franjas del catálogo.',names('Publicidad'),'sort')
    print('INSERT IGNORE INTO directus_collections (collection,icon,note,translations,sort_field) VALUES ('+', '.join(map(sql,cols))+');')
    for i,(key,label,interface,special,options,note) in enumerate(fields,1):
        cols = ('storefront_ads',key,interface,special,options,names(label),note)
        print('INSERT INTO directus_fields (collection,field,interface,special,options,translations,note,sort) '
              'SELECT '+', '.join(map(sql,cols))+f', {i} '
              f"WHERE NOT EXISTS (SELECT 1 FROM directus_fields WHERE collection='storefront_ads' AND field={sql(key)});")
    print("INSERT INTO directus_relations (many_collection,many_field,one_collection) "
          "SELECT 'storefront_ads','product_id','products' WHERE NOT EXISTS "
          "(SELECT 1 FROM directus_relations WHERE many_collection='storefront_ads' AND many_field='product_id');")
    product_cols = ['name','brand','category','price','stock']
    ad_cols = ['placement','title','product_id','discount','active','sort']
    brands = ['ASUS ROG','MSI','Acer Predator','Dell Alienware','Lenovo Legion','HP OMEN']
    views = [('products','Categoría · '+v,{'category':{'_eq':v}},product_cols) for v in categories]
    views += [('products','Marca · '+v,{'brand':{'_eq':v}},product_cols) for v in brands]
    views += [('storefront_ads','Portada',{'placement':{'_in':['rog','predator','msi','alienware']}},ad_cols),
              ('storefront_ads','Franjas del catálogo',{'placement':{'_nin':['rog','predator','msi','alienware']}},ad_cols)]
    views += [('storefront_ads','Franja · '+p,{'placement':{'_eq':p}},ad_cols) for p in ('PCs gamer','Sets completos','Laptops','Componentes')]
    for collection,title,filters,columns in views:
        values = [collection,title,'tabular',filters,{'tabular':{'fields':columns}}]
        print('INSERT INTO directus_presets (collection,bookmark,layout,filter,layout_query) '
              'SELECT '+', '.join(map(sql,values))+' WHERE NOT EXISTS (SELECT 1 FROM directus_presets '
              f'WHERE collection={sql(collection)} AND bookmark={sql(title)} AND user IS NULL AND role IS NULL);')
    print('COMMIT;')


if __name__ == '__main__':
    configure([line.strip() for line in sys.stdin if line.strip()])

