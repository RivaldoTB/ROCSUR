# ROCSUR / AWS Academy

**La migración está publicada en https://rocsur.pages.dev.** Estado vigente,
accesos y recuperación en [MIGRATION-COMPLETE.md](MIGRATION-COMPLETE.md).
Origen activo: `https://rocsur.54-196-163-209.sslip.io`, IP `54.196.163.209`.
Los apartados siguientes incluyen el historial de instalación y sus IP anteriores.

## Instalación existente

- Instancia elegida por el usuario: `aws-toledo`, `i-0eeaf42cee4f76ec8`, us-east-1.
- Ubuntu 24.04.4 LTS, 2 vCPU, 3907 MiB RAM.
- Volumen original `vol-04a06fd3a84496e25`, ampliado **solo a 10 GiB** con autorización.
- Raíz ext4 ampliada a 8.7G útiles. Aproximadamente 822 MiB libres tras el despliegue de prueba: **91% ocupado**. No es un margen adecuado para crecimiento ni operaciones de producción sostenidas. No se amplió más el volumen.
- El MySQL del sistema y sus bases existentes se conservaron activos. El MySQL de ROCSUR usa un volumen Docker y una red interna independientes, sin publicar 3306.
- Directorio del servidor: `/home/ubuntu/rocsur`; Compose en `deployment/ec2`.
- Imágenes fijadas por digest linux/amd64. Docker Engine 29.10.0, Compose 5.7.1, almacenamiento overlay2 y registros limitados.

## Estado real y publicación

Los cinco servicios iniciaron en EC2. MySQL, Flask y Directus tienen comprobación de salud. n8n se verificó mediante una consulta real Flask → webhook con credencial → API Flask con capacidad HMAC de 60 segundos → respuesta al cliente. No hay un proveedor LLM configurado: el asistente usa reglas, filtros y datos reales del catálogo, no generación de texto con IA.

**Es una instalación privada de prueba.** La base AWS se inicializó desde el catálogo incluido (2303 productos); no se han migrado los pedidos ni las modificaciones de la base de producción Railway. `rocsur.pages.dev` sigue usando su infraestructura anterior. No se modificaron reglas de seguridad para publicar el origen EC2, ni se configuró un certificado HTTPS público. No cambiar el Worker a este origen hasta completar licencia, pruebas finales, copia de producción y HTTPS.

La licencia Open Innovation Grant fue aplicada desde el archivo privado indicado por el usuario, sin mostrarla ni copiarla a los archivos locales de preparación. Se crearon el rol `ROCSUR Editor` y el lector API `ROCSUR API`. La publicación de banners, lectura por Flask, edición de productos e imágenes públicas/privadas se probaron de extremo a extremo. La tienda nunca utiliza un token administrador del CMS.

La clave está únicamente en el `.env` privado del servidor y en el archivo original del usuario. No sobrescribir el `.env` de EC2 con el antiguo `runtime/ec2.env` local: esa copia de preparación no contiene la licencia. Directus dispone de salida a Internet para activar y renovar la licencia. Su `PUBLIC_URL` actual es `http://localhost:8055`, pensado para acceso por túnel SSH; cambiarlo requiere gestionar de nuevo la vinculación de la licencia.

## Acceso privado

En PowerShell, mantener este comando abierto:

```powershell
ssh -i C:/Users/rival/Downloads/toledo.pem -N -L 8055:127.0.0.1:8055 -L 5678:127.0.0.1:5678 -L 8080:127.0.0.1:8080 ubuntu@3.90.201.229
```

- Directus: `http://localhost:8055`. El administrador técnico de prueba usa `admin@example.com`; contraseña en el archivo privado local `runtime/ec2-secrets.json`. Cambiarlo al correo real desde el panel antes de usar recuperación de acceso. No hay SMTP configurado.
- n8n: `http://localhost:5678`. El usuario autorizó y se creó la cuenta técnica propietaria `admin@example.com`, con contraseña aleatoria guardada solo en `/home/ubuntu/rocsur-private/n8n-owner.json`, modo 600. Se verificó que ya no aparece la configuración inicial y que el chat sigue funcionando. No se reemplazaron usuarios existentes ni se contrataron servicios. No publicar este puerto. Su cookie no exige HTTPS únicamente porque se usa sobre localhost y túnel SSH.
- Salud de Flask: `http://localhost:8080/healthz`. La tienda requiere la clave de origen y espera su host público HTTPS para proteger cookies y CSRF; abrir este puerto local no convierte la instalación en una web pública funcional.
- Si AWS Academy detiene/reinicia la instancia, comprobar nuevamente la IP y el ID por IMDSv2 antes de operar.

El túnel fue abierto y se comprobaron en el navegador las dos páginas de inicio de sesión. Si deja de estar activo, ejecutar `abrir-paneles.ps1` y mantener su terminal abierta. Las contraseñas no se muestran en el chat. Las cuentas técnicas usan un correo de ejemplo; el usuario debe sustituirlo por su correo real y configurar SMTP antes de depender de recuperación por correo.

## Límites de acceso

Flask conserva carrito, precios, stock, pedidos, pagos coordinados y cuentas de clientes. Se añadieron `customers` y `chat_sessions` mediante `CREATE TABLE IF NOT EXISTS`; no se eliminaron registros.

Los nuevos pedidos autenticados se vinculan al ID de la sesión del servidor, ignorando cualquier `account_id` enviado por el cliente. Un registro nuevo con el mismo correo no reclama pedidos antiguos. Los pedidos invitados conservan la consulta anterior. Las cuentas todavía no tienen verificación de correo ni recuperación de contraseña; no presentar esas funciones como implementadas.

El CMS comparte los productos existentes, sin otra tabla de productos. Puede actualizar nombre, marca, categoría y JSON editorial. MySQL le deniega cambios de precios/stock y acceso a pedidos/clientes. Estas denegaciones se comprobaron realmente. Los productos nuevos y sus precios requieren un flujo de alta comercial adicional; no se habilitó creación directa de inventario desde Directus. Los nombres editados también llegan correctamente al carrito; el lector normaliza JSON editorial inválido para evitar errores en el catálogo.

Flask tiene permisos solo sobre sus seis tablas y no puede leer `directus_users`; se comprobó que su inicialización sigue funcionando. Directus administra tres colecciones: productos, configuración de campañas y contenido tipado para páginas, banners, marcas y categorías. El lector API accede solo al contenido publicado y a archivos de la carpeta `ROCSUR Public`. Los archivos de otras carpetas permanecen privados, comprobado mediante carga y lectura de imágenes temporales. Nunca usar el token administrador como sustituto.

n8n no tiene contraseña MySQL ni pertenece a la red de base de datos. Su propia configuración usa SQLite persistente, adecuado para esta prueba con concurrencia 1. El único callback acepta una capacidad firmada y expirable, emitida por Flask y vinculada a la sesión/cliente. No hay herramientas para modificar información comercial. El historial conserva los últimos 12 mensajes y limpia sesiones de más de siete días.

## Archivos y comandos

- `compose.yaml`: servicios, redes, volúmenes y límites. `Dockerfile`: imagen pequeña sin duplicar las imágenes de productos, que siguen alojadas en Pages.
- `preflight.sh`: inspección de solo lectura y verificación de ID por IMDSv2.
- `install-docker-ubuntu.sh`: instalación oficial del motor, tras comprobar SO y espacio. Su umbral de 2 GiB aplica solo a instalar el motor, no a alojar la plataforma completa.
- `image_budget.py`: consultas de manifiestos/capas oficiales sin descargarlas completas. El tamaño gzip es un límite inferior; n8n contiene capas no medidas por este método. Se verificó después el consumo real con Docker.
- `cms_database.py bootstrap`: solo para la nueva base aislada; concede permisos temporales de instalación al CMS. Ejecutar `harden` al terminar y `harden-app` para limitar Flask. No dejar la cuenta de instalación con permisos amplios.
- `setup_integrations.py`: metadatos/roles CMS y flujo n8n. `configure-services.sh chat` configura solo el chatbot; el modo completo requiere licencia.
- `prepare_release.py`: empaquetado explícito sin `.env`, `.pem`, archivos runtime ni medios originales.

En EC2:

```sh
cd /home/ubuntu/rocsur/deployment/ec2
sudo docker compose config --quiet
sudo docker compose ps
sudo docker stats --no-stream
df -h /
sudo docker compose logs --tail 30 app
```

Usar siempre `config --quiet`, no volcar la configuración expandida con secretos. No ejecutar `docker compose down -v`, `docker volume prune`, reinicialización de MySQL ni restauración sobre la base activa.

Los servicios tienen `restart: unless-stopped` y Docker inicia con systemd. Si se detuvo n8n para importar/restaurar, volver a arrancarlo explícitamente. No depender del reinicio automático para corregir errores de configuración o disco lleno.

## HTTPS y cambios de IP del laboratorio

El origen actual es `https://13.220.120.230`, correspondiente a la misma instancia
`i-0eeaf42cee4f76ec8`. Se comprobó `/healthz` con respuesta 200 y validación normal
del certificado. Los puertos 80/443 ya estaban abiertos; no se cambiaron reglas
AWS. La tienda exige la clave privada de origen. Los paneles siguen accesibles
únicamente mediante túneles locales, restablecidos tras el reinicio.

El certificado de IP vence el 23 de noviembre de 2026.
`rocsur-cert-renew.timer` comprueba su renovación dos veces al día. Si AWS Academy
cambia la IP, verificar ID e IP con IMDSv2 y actualizar certificado y origen de
Pages. Renovar el certificado antiguo no adapta el sitio a una IP nueva.
Conservar `COMPOSE_FILE=compose.yaml:public.compose.yaml` en el entorno privado;
no sustituirlo por la copia local anterior a HTTPS.

Al agotarse la sesión del laboratorio, la instancia se detiene. No se crearon
recursos adicionales para evitarlo. El respaldo interno más reciente es
`/home/ubuntu/rocsur-backups/20261116T195035Z`: incluye TLS y su restauración pasó.

## Respaldo y restauración

**Preferencia explícita del usuario: todos los respaldos permanecen dentro de EC2.** No se descargó ninguna base, archivo de entorno, volumen ni clave de cifrado al PC. `backup.py`, la alternativa fuera de EC2, está deshabilitada por defecto y no debe ejecutarse sin una nueva autorización específica.

Comando en el servidor:

```sh
python3 /home/ubuntu/rocsur/deployment/ec2/server_backup.py --test-restore
```

El respaldo verificado más reciente está en `/home/ubuntu/rocsur-backups/20261116T165056Z`, con archivos AES-256-GCM y manifiesto. Incluye también las credenciales técnicas de n8n, únicamente dentro de EC2. El directorio tiene modo 700; los archivos y la clave `/home/ubuntu/rocsur-backups/.backup-key`, modo 600. La clave no se imprime ni sale del servidor.

El script detiene brevemente Directus/n8n para capturar sus archivos, realiza un volcado SQL consistente, reinicia ambos servicios y verifica las etiquetas de cifrado. Se comprobó la integridad de SQLite de n8n. La restauración MySQL se hizo en una base temporal nueva y luego se eliminó solo esa base: se verificaron 2303 productos con cero diferencias en sus diez columnas y el conteo de otras seis tablas. No se sobrescribió ninguna base activa. Los intentos incompletos se identifican por `status: incomplete_or_verification_failed`; no deben usarse como respaldos completos.

Para recuperación real: verificar etiquetas GCM y SHA256, descifrar con esa clave, restaurar SQL en una base nueva, restaurar volúmenes n8n/CMS detenidos, recuperar el entorno y la misma `N8N_ENCRYPTION_KEY`, probar, y solo entonces cambiar el servicio activo. Se probó la restauración SQL y la integridad de la copia n8n; no se arrancó una segunda instancia de n8n restaurada. No hay respaldo automático programado ni se crearon recursos de backup AWS. El script no elimina respaldos antiguos y exige margen de disco antes de operar.

Estos respaldos están en el mismo volumen de 10 GiB: permiten recuperar errores lógicos, pero perder el volumen también perdería el respaldo y su clave. Esta limitación corresponde a la ubicación elegida por el usuario; no presentar la copia interna como protección ante pérdida total del servidor.

## Pruebas ejecutadas

### Sincronización del catálogo editorial

`products` es la misma tabla MySQL que consulta Directus; no existe una segunda
copia del catálogo en el CMS. Los nombres y categorías se guardan en columnas y
la descripción, imágenes, configuración y especificaciones en `payload` (JSON).
En Directus, abrir **Productos → producto → payload** permite consultar esos datos.
Precios y stock siguen siendo responsabilidad de Flask.

La sincronización preparada se ejecuta desde esta carpeta, después de levantar
el laboratorio y verificar la identidad de la instancia existente:

```sh
sudo python3 server_backup.py --test-restore
sudo docker compose run --rm -T --no-deps app python -m deployment.ec2.sync_editorial_catalog
sudo docker compose run --rm -T --no-deps app python -m deployment.ec2.sync_editorial_catalog --apply
sudo docker compose cp verify_directus_catalog.cjs directus:/tmp/verify_directus_catalog.cjs
sudo docker compose exec -T directus node /tmp/verify_directus_catalog.cjs
```

El primer comando de sincronización solo presenta el plan. `--apply` materializa
los cambios aprobados en una transacción y comprueba que identificadores, slugs,
precios, precios de lista, stock, posiciones y número de pedidos no cambien.
Una segunda ejecución debe indicar cero filas por modificar. El verificador de
Directus solo lee su API privada y muestra conteos y una huella SHA-256 editorial;
no imprime credenciales ni registros de clientes. Esa huella debe coincidir con
la de MySQL y con la calculada sobre `/api/products`.

`editorialRevision=1` indica que el contenido ya está persistido: Flask respeta las
ediciones posteriores del CMS y no vuelve a imponer las transformaciones antiguas.
Si se edita `description` en Directus, se muestra ese texto y se omiten los paneles
anteriores de la descripción. Las características se administran en `payload.specs`.
Los registros y mensajes históricos de pedidos/chat no se reescriben.

Después de verificar el despliegue, actualizar también la semilla del código con
`python -m deployment.ec2.sync_editorial_catalog --seed data/catalog.json` y volver
a preparar la entrega. La semilla solo sirve para instalaciones nuevas; el arranque
continúa usando `INSERT IGNORE` y nunca sustituye los datos comerciales existentes.

**Estado 2026-11-17:** aplicado en aws-toledo (54.152.170.23). MySQL, la API privada de Directus y la API pública de Flask coinciden en 2303 productos y 250 configuraciones completas. SHA-256 editorial: `93f43636a644619fbefb108cd44aeba5542545f49b757932f2390bfd2c460160`. Precios, existencias y el pedido existente se conservaron. Respaldo cifrado verificado: `/home/ubuntu/rocsur-backups/20261117T191327Z`, exclusivamente en EC2.

20 pruebas pasaron en la base aislada de EC2: catálogo, marcas, anuncios/filtros, merchandising, carrito, reintentos, concurrencia de stock, administración, cuentas, privacidad de pedidos, sesiones de chat, normalización de datos editoriales, consulta real por n8n y permisos/contenidos/archivos del CMS. La batería completa pasó con la licencia activa y después de configurar el propietario de n8n. Los datos temporales se limpian al terminar. Cuatro pruebas locales del proxy y cuatro del Worker también pasaron.

La batería final pasó después de restringir la cuenta SQL de Flask y corregir la lectura editorial del carrito. Tras aplicar la licencia pasó también la prueba real de CMS: edición de nombre, denegación de precio/stock/pedidos, borrador no visible, banner publicado y separación de archivos públicos/privados. Se comprobó además la restauración del respaldo dentro de EC2. No se hicieron pruebas de carga ni se puede afirmar capacidad de producción para el t2.medium con este disco.
# Mercado Pago Checkout Pro

La tienda redirige al comprador a Mercado Pago mediante Orders API. El botón aparece
cuando `MP_ENABLED=true`, la URL de la tienda usa HTTPS y ambas credenciales están
configuradas. Los datos de tarjeta se introducen en Mercado Pago.

1. Crear o seleccionar una integración de ROCSUR en Mercado Pago Perú con Checkout Pro.
   Para la prueba, usar la cuenta y el comprador de prueba indicados por Mercado Pago.
2. Desde `deployment/ec2/` aplicar la tabla y el permiso específico con MySQL root.

   ```bash
   sudo docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -u root "$MYSQL_DATABASE"' < mercado-pago.sql
   ```

3. Registrar `https://rocsur.pages.dev/api/mercado-pago/webhook` para eventos de
   **Orders** en el panel de Mercado Pago. Guardar el Access Token como
   `MP_ACCESS_TOKEN` y la firma secreta como `MP_WEBHOOK_SECRET` en el `.env`
   privado de EC2. Configurar `MP_ENABLED=true` en ese mismo archivo.
4. Reconstruir `app` con Compose y publicar el JavaScript de esta versión en Pages.
   Verificar la compra de prueba y su estado en ROCSUR antes de habilitar cobros reales.
   Antes de usar credenciales reales, confirmar los precios y las condiciones de entrega.

