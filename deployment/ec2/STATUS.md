# ROCSUR: comprobaciones previas a EC2

## Recuperación de espacio y origen: 17 de noviembre de 2026

IP vigente: **18.208.141.86**. Origen Pages: `https://rocsur.18-208-141-86.sslip.io`. El disco llegó a 76 MiB libres. Se limpiaron solo paquetes descargados e índices regenerables de APT, conservando bases, volúmenes y respaldos. Quedaron 653 MiB libres. HTTPS se completó y Pages se publicó con el origen actualizado; salud, inicio y catálogo devolvieron 200. Los cinco servicios siguen en ejecución. No se amplió el volumen de 10 GiB ni se desactivaron actualizaciones. El margen sigue siendo reducido.

## Resultado final: migración publicada

**rocsur.pages.dev ya usa AWS**. Se importaron y compararon 2303 productos y el
pedido existente, sin duplicar el descuento de stock ni descargar datos al PC.
El origen actual es `https://rocsur.54-196-163-209.sslip.io`, sobre la misma EC2
autorizada, IP `54.196.163.209`. HTTPS, páginas públicas, consulta real de chat por
n8n, historial y CSRF pasaron las comprobaciones. Mantenimiento desactivado.
Receptor temporal cerrado, clave revocada y proxy restaurado. Railway se conserva.
Consultar **MIGRATION-COMPLETE.md** para acceso, evidencia, respaldos y límites.
Las secciones restantes son historial y contienen IP/estados anteriores.

## Estado actualizado: 16 de noviembre, 19:50 UTC

La sesión del laboratorio expiró y se reactivó. La misma instancia autorizada
`i-0eeaf42cee4f76ec8` tiene ahora IP **13.220.120.230**. Se verificó su clave SSH
contra la identidad ya registrada y su ID/IP mediante IMDSv2. Los cinco servicios
volvieron a arrancar. HTTPS tiene un certificado válido para la IP nueva y
`/healthz` respondió 200 desde fuera de AWS con validación TLS normal.

Se limpió únicamente la caché de paquetes APT; quedaron unos 759 MiB libres.
No se borraron volúmenes, bases ni respaldos. El respaldo cifrado interno
`/home/ubuntu/rocsur-backups/20261116T195035Z` incluye TLS y pasó la prueba de
restauración. Los datos y claves siguen exclusivamente en EC2.

Las tres pruebas de migración pasaron en EC2, incluyendo importación/reintento
de un pedido sintético sin descontar stock dos veces. El registro de prueba se
limpió. La nueva lectura por consola MySQL pasó además su prueba unitaria local.

El usuario autorizó la transferencia directa Railway→EC2 del catálogo y pedido
existente, una clave receptora restringida de 30 minutos, mantenimiento breve
y cambio de Pages tras verificar. **Todavía no se ejecutó la migración ni se
cambió Pages**. La consola Railway de Flask falla; la de MySQL conecta y se
cargaron en `/tmp` únicamente los dos scripts públicos de migración. Preparar
Python mediante microdnf cerró repetidamente la consola; no se verificó una
instalación completada. Railway muestra una incidencia de despliegues. No repetir
instalaciones a ciegas. No se generó ni habilitó la clave temporal, ni se exportó
el pedido. No se activó mantenimiento ni se cambió Pages. La autorización para
migrar permanece vigente; no pedirla de nuevo para el mismo alcance y duración.

Las secciones siguientes documentan el historial; sus IP/espacio iniciales no
representan el estado actual.

## Observado en la consola de AWS

El 16 de noviembre de 2026, en us-east-1:

| Instancia | ID | Estado observado | IPv4 pública | Par de claves |
|---|---|---|---|---|
| aws-portal-xyz | i-08d4450d6e2857e09 | Detenida | Sin asignar | aws-toledo |
| aws-toledo | i-0eeaf42cee4f76ec8 | En ejecución, 2/2 comprobaciones aprobadas | 3.90.201.229 | aws-toledo1 |

Ambas figuran como t2.medium. El estado y la IP pueden cambiar al reiniciar el laboratorio. El usuario proporcionó la ruta local de `toledo.pem`; todavía no se comprobó que corresponda al par de claves de la instancia elegida. Nunca copiar esta clave al proyecto, al contenedor o al servidor.

## Pendiente antes de instalar

1. Resolver cuál de las dos instancias alojará ROCSUR.
2. Confirmar acceso SSH con la clave existente y comprobar la identidad del servidor.
3. Ejecutar `preflight.sh` indicando el ID exacto esperado. El script verifica el ID mediante IMDSv2 antes de consultar el sistema operativo, memoria, disco, puertos y contenedores existentes. No consulta credenciales IAM ni instala componentes.
4. Preparar la instalación según el sistema operativo realmente observado y respaldar cualquier instalación existente antes de desplegar.

## Servidor elegido y acceso comprobado

El usuario eligió `aws-toledo`, ID `i-0eeaf42cee4f76ec8`. Se comprobó acceso SSH con `ubuntu` y la clave proporcionada. La identidad exacta se verificó por IMDSv2; el script terminó con código 0. Informe local: `runtime/ec2-preflight.txt` (no incluye claves ni contraseñas).

- Ubuntu 24.04.4 LTS, x86_64, 2 CPU.
- Memoria total 3907 MiB; disponible aproximadamente 3091 MiB durante la inspección; sin swap.
- Volumen raíz 8 GiB; sistema de archivos raíz 6.8 GiB, 2.8 GiB libres.
- Docker no instalado.
- MySQL del sistema activo, accesible solo en loopback; contiene bases existentes ajenas a ROCSUR. No se modificó ni se debe sustituir su directorio de datos.

## Límite de almacenamiento autorizado

El usuario autorizó **solo 10 GB**, en lugar de los 30 GiB propuestos. Se amplió el volumen existente `vol-04a06fd3a84496e25` de 8 a 10 GiB, sin cambiar tipo gp3, IOPS (3000) ni rendimiento (125 MiB/s), ni crear otro recurso. AWS confirmó tamaño 10 GiB y estado `optimizing`.

Después de verificar por SSH `/dev/xvda` de 10G y raíz ext4 en `/dev/xvda1`, se ejecutaron `growpart /dev/xvda 1` y `resize2fs /dev/xvda1`, ambos correctamente. El sistema de archivos muestra 8.7G de capacidad y 4.8G libres; el resto corresponde a particiones del sistema y metadatos. MySQL siguió activo.

## Avance posterior

Se consultaron manifiestos oficiales y se separó el presupuesto de instalación del motor del de las imágenes. Se instaló Docker Engine 29.10.0 y Compose 5.7.1 desde el repositorio oficial, usando overlay2, registros acotados y sin modificar las bases del sistema.

Se levantaron MySQL, Flask/Waitress, Directus 12.6, n8n 2.47.7 y Nginx en una instalación privada de prueba. El catálogo AWS se inicializó desde el archivo semilla con 2303 productos. No se migraron registros de la producción anterior ni se cambió `rocsur.pages.dev`.

20 pruebas pasaron en EC2, incluida una consulta real por n8n, privacidad de pedidos por cuenta y publicación/permisos/archivos del CMS licenciado. Se comprobaron las restricciones SQL del CMS y de Flask. Queda aproximadamente 0.8 GiB libre (91% ocupado): este límite exige tratar el despliegue como prueba y no afirmar que está listo para producción.

La licencia Open Innovation Grant se aplicó desde el archivo privado indicado por el usuario. El rol editorial y la API de lectura ya están configurados y probados. La API editorial no usa un token administrador como sustituto.

El usuario eligió mantener los respaldos solo dentro de EC2. Se creó y verificó un respaldo AES-256-GCM en `/home/ubuntu/rocsur-backups/20261116T165056Z`; su restauración SQL temporal y la integridad de SQLite pasaron. No se descargaron datos ni secretos de respaldo al PC. El usuario autorizó específicamente la cuenta técnica propietaria de n8n, que ya está creada y cuya contraseña permanece en EC2. Las páginas privadas de acceso a ambos paneles se abrieron mediante túnel SSH local. Detalles y comandos en `README.md` de esta carpeta.
