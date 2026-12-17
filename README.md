# ROCSUR | Tienda virtual de tecnología

ROCSUR es una tienda virtual de Juliaca donde los clientes pueden comparar laptops, computadoras y componentes, solicitar una cotización y consultar el estado de sus pedidos.

[Visitar la tienda](https://rocsur.pages.dev/)

## Cómo funciona la compra

1. **Buscar.** El cliente filtra el catálogo por categoría, marca, presupuesto y disponibilidad.
2. **Comparar.** Puede revisar hasta cuatro productos a la vez, guardar favoritos y pedir una cotización al asistente.
3. **Hacer el pedido.** Al recibir la solicitud, el servidor comprueba las existencias y calcula el total con los precios vigentes.
4. **Pagar.** Al elegir Mercado Pago, el cliente continúa en la página del proveedor. ROCSUR verifica la referencia, la moneda y el importe acreditado antes de confirmar el pedido.
5. **Consultar el estado.** El cliente accede a sus pedidos desde su cuenta. Si compró como invitado, utiliza la referencia del pedido y su correo.

## Diseño y atención al cliente

La portada presenta cada equipo junto a su precio, descuento y enlace a la ficha. El cliente puede pausar las ofertas para revisar los detalles. En el celular, los filtros se abren en un panel y el asistente permite seguir navegando por la tienda.

El asistente atiende consultas como «Busco una laptop MSI de hasta S/ 4 000». Flask consulta el catálogo y n8n dirige cada solicitud a una de cinco rutas según el tema. Las rutas cubren productos y cotizaciones, pedidos, preguntas frecuentes, contacto con un asesor y consultas con Gemini.

## Administración de la tienda

El equipo editorial usa Directus para actualizar fichas y elegir los productos que aparecen en la portada y en cada categoría. Puede cambiar el descuento, ordenar los anuncios o retirar una promoción sin eliminar el producto del catálogo.

Los precios y las existencias del catálogo de demostración son referenciales. El modo de prueba de Mercado Pago permite recorrer el proceso de compra sin descontar inventario.

## Organización del proyecto

| Componente | Función | Archivos |
|---|---|---|
| Interfaz | Presenta el catálogo y el carrito con HTML, CSS y JavaScript. | [Plantillas](templates/) y [recursos](static/) |
| Python y Flask | Procesan las solicitudes de la tienda y los pedidos. | [app.py](app.py) |
| MySQL | Almacena productos, existencias, clientes y pedidos. | [schema.sql](schema.sql) y [db.py](db.py) |
| Directus | Administra el contenido y la publicidad. | [cms.py](cms.py) |
| Asistente de compras | Interpreta consultas y selecciona productos del catálogo. | [shopping_assistant.py](shopping_assistant.py) y [customer_chat.py](customer_chat.py) |
| Mercado Pago | Genera órdenes de pago y verifica las notificaciones del proveedor. | [mercado_pago.py](mercado_pago.py) |
| AWS y Docker | Amazon EC2 aloja los cinco servicios que coordina Docker Compose. | [Configuración de despliegue](deployment/ec2/compose.yaml) |

## Ejecución local en Windows

Instala Python 3.12 y MySQL 8. Abre PowerShell en la carpeta principal del proyecto y ejecuta el siguiente comando.

```powershell
python iniciar.py
```

El iniciador prepara las dependencias y utiliza una instancia local de MySQL en el puerto 3307. Guarda los datos en `runtime/mysql`. Cuando termine el arranque, abre la [tienda local](http://127.0.0.1:3000). Para detener el servidor web, pulsa Ctrl+C.

### Conexión a un servidor MySQL existente

Si prefieres usar tu propio servidor, crea una base de datos llamada `rocsur` con codificación UTF-8 y un usuario exclusivo. Configura las credenciales en `.env` siguiendo la [plantilla](.env.example). Después ejecuta estos comandos en PowerShell.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -c "from db import initialize; initialize()"
.venv\Scripts\python app.py
```

Mantén las credenciales y los respaldos fuera del repositorio. Para consultar el origen de las imágenes y los logotipos, revisa los [créditos visuales](docs/visual-provenance.md).
