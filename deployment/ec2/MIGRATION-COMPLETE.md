# ROCSUR: migración completada

Comprobado el 16 de noviembre de 2026, hora de Lima.

- Sitio público: https://rocsur.pages.dev
- Origen activo: https://rocsur.54-196-163-209.sslip.io
- EC2 existente: `i-0eeaf42cee4f76ec8`, IP `54.196.163.209`.
- Servicios: Flask/Waitress, MySQL, Directus, n8n y Nginx en Docker Compose.
- Los archivos estáticos siguen en Cloudflare Pages; Flask y MySQL son la fuente comercial en AWS.

## Datos y transferencia

Se transfirieron directamente de Railway a EC2 **2303 productos y 1 pedido**;
reviews y storefront_settings tenían cero registros. La copia se tomó en una
transacción consistente y de lectura. La importación parametrizada comparó todas
las filas antes de confirmar su transacción. No ejecutó otra compra ni volvió a
descontar stock. No se borró ni modificó información comercial de Railway.

Los datos no pasaron por el PC: el receptor guardó la copia cifrada dentro de
`/home/ubuntu/rocsur-private/migration`. Solo se obtuvo la clave pública temporal.
La conexión al puerto 22 agotó el tiempo desde Railway. Tras autorización expresa,
se usó SSH cifrado temporal en el puerto 80: identidad de servidor fijada, clave
exclusiva con comando forzado, sin consola ni reenvíos y expiración de 30 minutos.
Se cerró el receptor, revocó la clave y restauró Nginx antes de publicar el origen.
Las claves privadas temporales y sus dependencias se retiraron del origen.

Durante el traslado, Pages rechazó escrituras con 503 y mantuvo lecturas.
Después del cambio se desactivó `ROCSUR_MAINTENANCE`; el chat público ya acepta
consultas. No se crearon pedidos de prueba en el sitio público.

## Verificación

- Inicio, catálogo, cuenta, salud y archivos del chat: HTTP 200 desde Pages.
- Consulta pública real por n8n: cuatro laptops MSI con existencias registradas.
- Consulta de pedidos sin autenticación: sin revelar pedidos ni datos de clientes.
- Historial: cuatro mensajes de la sesión de verificación; cookie segura.
- Solicitud de chat sin CSRF: HTTP 403.
- Recomendación comprobada también desde la interfaz del navegador.
- El respaldo posterior a la importación, `20261117T025824Z`, pasó restauración
  SQL e integridad del archivo n8n dentro de EC2. El respaldo final `20261117T030846Z` incluye también el certificado DNS activo
  y pasó las mismas comprobaciones. Todos permanecen únicamente en EC2.

## HTTPS y paneles

Pages requiere un nombre DNS para sus subpeticiones; no se usa una IP literal
como origen. El nombre gratuito sslip.io resuelve a la misma IP de EC2 y no crea
recursos AWS. El certificado del nombre vence el **15 de febrero de 2027** y el
temporizador `rocsur-cert-renew.timer` renueva únicamente ese certificado activo.
No se deshabilitó la validación TLS. La clave de origen sigue siendo obligatoria.

Directus y n8n continúan privados, sin publicar 8055/5678. Ejecutar
`abrir-paneles.ps1` y dejar abierta su terminal; luego acceder a
http://localhost:8055 y http://localhost:5678. Contraseña Directus en el entorno
privado del servidor; propietario n8n en
`/home/ubuntu/rocsur-private/n8n-owner.json`. No compartir esos archivos.

## Operación y recuperación

```sh
cd /home/ubuntu/rocsur/deployment/ec2
sudo docker compose ps
sudo docker compose config --quiet
df -h /
systemctl is-active rocsur-cert-renew.timer
python3 server_backup.py --test-restore
```

Los respaldos y su clave permanecen solo en EC2, por elección del usuario. No
protegen ante pérdida del volumen completo. El disco autorizado sigue siendo
10 GiB y tiene poco margen; no se amplió ni se hicieron pruebas de carga.

AWS Academy detiene las instancias al terminar su sesión. Después de reiniciar,
verificar ID e IP: si cambia la IP, cambian también el nombre sslip.io y su
certificado. Preparar HTTPS con el script y actualizar las variables cifradas de
Pages, sin sustituir el entorno privado ni volver a importar la semilla:

```sh
sudo python3 enable_https.py --ip NUEVA_IP --hostname NUEVO_NOMBRE --validate-only
# Solo después de verificar identidad y DNS:
sudo python3 enable_https.py --ip NUEVA_IP --hostname NUEVO_NOMBRE --approve-public-web --accept-acme-terms
```

Railway se conserva como referencia y respaldo del origen anterior. Una vez que
entren pedidos nuevos a AWS, no cambiar de vuelta a Railway sin conciliar esos
registros: las dos bases ya no se sincronizan automáticamente.

El chatbot usa reglas y datos del catálogo por APIs; no hay proveedor de LLM
configurado. Los precios/stock siguen siendo referenciales. El CMS editorial
mantiene restricciones sobre precios, inventario y pedidos. Las limitaciones de
cuentas, pagos y SMTP descritas en README siguen aplicando.
