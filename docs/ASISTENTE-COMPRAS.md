# Asistente de compras ROCSUR

## Funciones incorporadas

- Recomendaciones por categoría, marca, presupuesto, uso, RAM y gráficos, conservando preferencias durante la consulta.
- Más alternativas y ofertas sin aumentar automáticamente el presupuesto ni cambiar la marca solicitada.
- Selección y comparación de dos a cuatro productos con sus características registradas.
- Incorporación de la selección al carrito, validando precio, cantidad y existencias contra el catálogo.
- Resumen del carrito y cotización descargable en texto; enlace con mensaje preparado para el WhatsApp comercial. El cliente decide cuándo enviarlo.
- Consulta de pedidos propios para clientes autenticados; los visitantes deben iniciar sesión.
- Historial por sesión y opción de empezar una consulta nueva.

## Implementación

`shopping_assistant.py` contiene la búsqueda y comparación deterministas. `customer_chat.py` valida las solicitudes y conserva el contexto en el servidor. El flujo existente de n8n recibe la consulta firmada y utiliza la API privada de Flask; no accede directamente a MySQL. Si n8n no responde, Flask usa el mismo motor de lectura. No se requieren credenciales de un modelo de lenguaje.

La interfaz está en `templates/chat-widget.html`, `static/customer-chat.js` y `static/customer-chat.css`. `static/shop.js` conecta el asistente con el carrito y el comparador existentes. Los módulos nuevos están incluidos en las listas de empaquetado de Docker y despliegue.

El asistente no crea pedidos, realiza cobros ni modifica el inventario. Los datos ausentes se muestran como no especificados; no se inventan características o plazos de garantía y entrega. Los precios y existencias conservan su condición referencial.

## Verificación realizada el 17 de noviembre de 2026

Pasaron 17 pruebas locales de recomendaciones, presupuestos, contexto, comparación, cotizaciones y seguridad. También se verificó en EC2 el recorrido real a través de n8n, incluyendo aislamiento de pedidos e historial; el control anterior y posterior confirmó que precios, existencias y cantidad de pedidos no cambiaron.

En el navegador de producción se comprobaron recomendaciones MSI, seguimiento por RAM, comparación, descarga de cotización, incorporación de dos artículos al carrito y cálculo del total. Ambos artículos de prueba se retiraron y el carrito volvió a su estado inicial vacío.

El servicio Flask recibió los ajustes finales. La última publicación de Pages figura como `6444f833-3131-4680-8c68-bcf4846696a5`. La comprobación posterior quedó limitada: SSH dejó de responder y las peticiones públicas devolvieron HTTP 403. No se confirmó la disponibilidad final ni se completó la comprobación visual móvil después de los últimos ajustes. El paquete actualizado queda en `runtime/ec2-update.tar.gz`; los recursos públicos, en `runtime/cloudflare-pages`.

## Pruebas

Locales: `python -m unittest tests.test_shopping_assistant tests.test_customer_chat`.

Dentro del contenedor configurado, el recorrido real se ejecuta con `python -m unittest discover -s tests -p test_shopping_roundtrip_live.py`. Crea y retira únicamente su sesión temporal de prueba; no genera pedidos.
