# Rocsur — Python, HTML, CSS y MySQL

Tienda migrada desde Next.js: Python 3.12, Flask, plantillas HTML/Jinja, CSS, JavaScript sin frameworks y MySQL 8/InnoDB. No requiere Node.js, React, TypeScript ni una compilación del frontend. Servidor WSGI Waitress.

## Abrir en este equipo

Ejecuta `python iniciar.py` o abre `iniciar.cmd`. Abre http://127.0.0.1:3000. Administración: http://127.0.0.1:3000/gestion. La contraseña privada está en `.env` (ADMIN_PASSWORD); no compartas ese archivo.

El iniciador utiliza el MySQL 8 ya instalado, con datos separados en `runtime/mysql`, escucha únicamente en 127.0.0.1:3307 y crea una cuenta propia para la tienda. No modifica las bases ni los servicios MySQL existentes. Si falta el entorno virtual, lo crea e instala requirements.txt. Requiere Python y MySQL 8 instalados. MYSQLD_PATH permite señalar otro ejecutable de MySQL.

Ctrl+C detiene la web. MySQL permanece activo para conservar la disponibilidad de la base. Puedes volver a ejecutar el iniciador. No ejecutes dos servidores web en el mismo puerto.

## Usar un servidor MySQL existente

1. Crea una base UTF-8 llamada rocsur y un usuario exclusivo con permisos SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX y REFERENCES sobre esa base.
2. Crea `.env` a partir de `.env.example`. Define SECRET_KEY aleatoria, ADMIN_PASSWORD y datos MySQL reales. No uses las claves de ejemplo.
3. `python -m venv .venv`
4. `.venv\Scripts\python -m pip install -r requirements.txt`
5. `.venv\Scripts\python -c "from db import initialize; initialize()"`
6. `.venv\Scripts\python app.py`

El archivo schema.sql contiene las tablas y data/catalog.json los 2.303 productos. La inicialización es idempotente: no reemplaza precios ni stock ajustados posteriormente. El catálogo inicial mantiene 3.050 imágenes originales y 2.281 miniaturas locales. Los 250 diseños conceptuales están identificados como IA. Imágenes, video y fuentes locales se conservan.

## Funciones

- Portada con estructura visual basada en ROG Perú: cabecera negra compacta, franja roja, campañas panorámicas y categorías blancas. Sets ASUS primero, laptops y PCs con colecciones desplazables.
- Búsqueda con sugerencias, categoría, marca, presupuesto, ordenación, descuentos y disponibilidad; paginación real.
- Características derivadas de datos disponibles, fichas con galería/ampliación, especificaciones y opiniones.
- Favoritos, comparación de hasta cuatro productos, historial reciente y carrito persistido en el navegador.
- Pedidos MySQL con importes calculados en servidor, bloqueo de filas para evitar sobreventa y clave idempotente contra duplicados.
- Consulta de estado por referencia y correo; panel privado para precios, listas, stock, estados y exportación CSV. Cancelar devuelve existencias una sola vez.
- Sesión firmada, cookies HTTP-only/SameSite, CSRF, validación y consultas parametrizadas.

WhatsApp comercial: +51 950407244. Yape y Plin se coordinan con el comercio; para tarjeta se solicita un enlace de pago seguro. No hay una pasarela integrada ni cobros automáticos. Precios, descuentos y existencias son referenciales pendientes de revisión comercial, igual que la configuración de los conceptos, cobertura de entrega y garantía.

## Archivos

app.py: rutas y lógica de servidor. db.py: conexión e importación. schema.sql: tablas MySQL. templates/: HTML. static/style.css: diseño adaptable. static/shop.js: interacciones. data/catalog.json: catálogo inicial. runtime/: datos privados locales, excluidos de la entrega. tests/: pruebas de integración MySQL.

## Pruebas y publicación

` .venv\Scripts\python -m unittest discover -s tests -v ` valida páginas, acceso privado, CSRF, edición, pedido, reintentos, consulta, cancelación y dos compras simultáneas de la última unidad. Las pruebas crean datos temporales y restauran los registros afectados; ejecútalas sobre una base de desarrollo.

Para publicar, configura MySQL con copias de seguridad, credenciales propias, HTTPS/reverse proxy, APP_URL y COOKIE_SECURE=1. Ajusta el enlace de escucha WSGI al entorno del hosting; app.py escucha por defecto solo en localhost. Los límites de intentos son locales al proceso: en un despliegue con varios procesos, usa límites compartidos en el proxy o Redis. Confirma datos comerciales y condiciones legales antes de recibir pagos.

No publiques `.env`, `.venv` ni `runtime`. Para respaldar MySQL usa mysqldump o copias consistentes con el servidor detenido. La versión Next.js anterior se conserva por separado como respaldo.

## Actualización de experiencia de compra

Se añadieron un menú de categorías con grupos y accesos, búsqueda por palabras y sin distinción de acentos, sugerencias navegables con flechas/Enter/Escape y búsquedas recientes. El catálogo permite precio mínimo/máximo, disponibilidad, tipo de imagen, ordenación, filtros activos eliminables y vistas cuadrícula/lista. Filtrado y paginación actualizan resultados y URL sin recargar la página; Atrás/Adelante restaura el estado. Las marcas se limitan a la categoría elegida.

Las colecciones de portada cambian por marca y existencias. Las tarjetas ofrecen otra vista al pasar el cursor cuando existe una imagen adicional, manteniendo el acceso a la ficha sin Vista rápida.

Setup Studio (/arma-tu-setup) permite combinar una PC completa, monitor, teclado, mouse y audio; suma precios, contrasta un presupuesto y añade la selección al carrito. No garantiza compatibilidad no verificada: esta se confirma con el comercio. La selección se conserva en el navegador. El botón de consulta prepara la combinación para WhatsApp y el usuario decide enviarla.

La comparación ahora usa una tabla con diferencias resaltadas, un filtro Solo diferencias y una vista para imprimir; muestra hasta cuatro productos. La barra de comparación puede ocultarse sin perder la selección. El carrito lateral permite guardar para después y deshacer la eliminación. En móviles hay navegación inferior; la compra del producto tiene una barra contextual al alejarse de sus controles principales. El Centro de ayuda (/ayuda) aclara pagos, entrega, precios y conceptos IA con condiciones reales pendientes de confirmación.

La paleta actual utiliza blanco, negro y rojo, con fotografías del catálogo, estados activos y diseño para movimiento reducido. Continúa usando Python/Flask, HTML, CSS, JavaScript sin frameworks y MySQL.

## Diseño basado en ROG Perú

Referencia de estructura y proporciones: https://rog.asus.com/pe/ . La versión actual adapta su cabecera negra de 50 px, navegación condensada en mayúsculas, franja roja, banner panorámico, banda de precio y producto, CTA inferior, indicadores y explorador blanco de categorías. Se mantiene la marca ROCSUR y el catálogo proporcionado por el propietario. Las campañas no añaden promesas de envío gratuito, cuotas o regalos.

Roboto Condensed variable se sirve localmente con licencia OFL. Es la familia observada en el menú del sitio de referencia; se utiliza también para aproximar sus titulares condensados. La fuente comercial Trade Gothic de los títulos de ROG no se distribuye en este proyecto. ROCSUR conserva su identidad de tienda. Las marcas de productos se usan para identificar el catálogo; no se incorporan cuentas ni servicios de ASUS como servicios de ROCSUR.

La fotografía de montañas tiene licencia CC BY-SA 2.0 y sus créditos completos están en static/CREDITS.txt, enlazado en el pie de página. Las imágenes de los productos se conservan. En el banner se componen sobre el paisaje; las fotografías del catálogo permanecen en su fondo original.

El buscador se abre desde el icono de la cabecera. Productos abre el megamenú; en móvil se usa el botón de menú. Hay controles manuales y pausa para el carrusel principal, flechas y gestos para categorías y colecciones, pestañas en destacados y filtros del catálogo con actualización sin recargar.

En /gestion, «Portada, campañas y destacados» permite editar textos, activar campañas, elegir el producto y el destino del botón y ordenar hasta 24 destacados. MySQL almacena la configuración en storefront_settings. Los banners entre secciones reutilizan esa configuración; no altera precios ni stock. «Destacados ROCSUR» es una selección editorial, no un ranking de ventas.

Código actual: templates/rog-header.html, templates/rog-hero.html, templates/rog-discovery.html, static/rog.css y static/rog.js. cinema.css/js conserva la estructura y las interacciones compartidas; rog.css aplica la presentación actual. Las variantes anteriores quedan conservadas como archivos de referencia y no se cargan como portada.

## Banners de producto con panel translúcido

Los banners intermedios ahora usan una cuadrícula explícita de texto y equipo. El panel del equipo es translúcido, muestra la foto original a mayor tamaño, nombre, precio, ahorro y avisos de confirmación. Las tarjetas dobles aprovechan hasta 1.760 px de portada y se apilan en tablet y móvil. El logotipo ROG se muestra sólo cuando la marca o el nombre del producto indica ROG; una laptop ASUS V16 conserva su marca ASUS. Las fotografías originales conservan su fondo. Las características se extraen del nombre y de los datos existentes; los sets conceptuales no incorporan CPU, RAM ni GPU inventadas. El botón de cada campaña conserva su destino editable desde administración. Enlace directo: /#campanas-destacadas. Código adicional: static/banners.css y static/brands/rog.svg.

## Selección multimarca
La portada incorpora un selector con las 135 familias normalizadas del catálogo (153 nombres y líneas comerciales), búsqueda de marcas y enlaces filtrados. Las selecciones priorizan fotografía de catálogo, disponibilidad y especificaciones explícitas, sin usar precios de demostración para determinar rendimiento. MSI, Lenovo, HP, Acer, Dell/Alienware, Gigabyte, ASUS y Cooler Master tienen acceso directo. Los logotipos disponibles son locales; para fabricantes sin recurso se muestra su nombre. Las campañas y los destacados continúan editables desde Gestión. Los conceptos IA conservan su advertencia.

## Portada de video
La portada usa el video aportado por el propietario (15 segundos, 1280x720, MP4) y un recorte transparente del setup conceptual. El fondo se reproduce sin sonido; puede pausarse y se detiene fuera de pantalla o con la pestaña oculta. Respeta reducción de movimiento y ahorro de datos al inicio. Ver película abre un reproductor con controles. Los accesos llevan al catálogo de sets y Setup Studio; se retiraron las franjas inferiores para compactar la portada. No se alteraron productos, precios ni stock.

La portada muestra cuatro setups conceptuales (ROG, Acer Predator, MSI y Alienware) con logotipos ampliados y cambio automático cada 2.000 ms. La selección manual pausa la rotación; se puede reanudar. Incluye gesto lateral y controles discretos de pausa. La rotación se detiene fuera de pantalla, con pestaña oculta, reproductor abierto o preferencia inicial de movimiento reducido. El video conserva su control independiente.

## Cabecera compacta del catálogo
La cabecera distribuye título, accesos y dos anuncios horizontales. En móvil muestra un anuncio a la vez. La publicidad rota cada 4,5 segundos, con pausa, respeto a movimiento reducido y detención fuera de pantalla. Los productos publicitados pertenecen a los resultados filtrados, tienen existencias y usan sus imágenes de catálogo; los sets conceptuales mantienen su etiqueta IA; no se publicitan productos ajenos a la búsqueda ni descuentos inventados. Se renueva también al filtrar sin recargar la página.

La portada se compactó a aproximadamente 508 px de altura en escritorio (antes 712 px). Se retiraron la barra de navegación de marcas y la franja blanca de campañas que aparecían debajo. Los cuatro setups siguen rotando cada 2 segundos; los controles de pausa quedan superpuestos en el propio banner.

## Cloudflare Pages
Se preparó el despliegue en rocsur.pages.dev con un proxy de Pages y un backend Python/MySQL independiente. Consulta deployment/README.md, Dockerfile y deployment/production.env.example. No se ha sustituido la tienda por una exportación estática. Los archivos públicos preparados están en runtime/cloudflare-pages, excluidos del ZIP de código. El servidor de desarrollo local no se expone mediante un túnel temporal.

La tienda quedó publicada en https://rocsur.pages.dev, con backend Python y MySQL privados en el proyecto Railway rocsur-backend. Detalles operativos y actualización: deployment/PRODUCTION.md. Se usa la prueba de Railway sin activar un plan de pago; la disponibilidad depende del plazo/crédito de esa prueba. El acceso administrativo se guarda localmente en runtime/rocsur-admin-access.txt y nunca se incluye en archivos públicos ni ZIP de código.
