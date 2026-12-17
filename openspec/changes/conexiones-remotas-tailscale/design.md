# Diseño de las conexiones remotas

## Context

`panel/app.py` compone la barra global, ajusta los controles al ancho y libera recursos en `on_unmount`. Las pestañas comparten la aplicación, mientras que tmux puede sobrevivir a ella. F12 consulta puertos y contenedores del proyecto. Ninguna de esas sesiones o vistas representa una conexión entrante.

## Goals / Non-Goals

- **Objetivo.** Dar a Android y a un navegador un contrato común que funcione con un único dato introducido por la persona y permita comprobar a qué ejecución se conectaron.
- **Límites.** El servicio solo conoce el estado de conexión. Carece de acceso a la base de sesiones, las credenciales, los agentes, Git y los directorios de trabajo. Se probará con clientes de prueba, sin crear las aplicaciones finales ni un servicio central de descubrimiento.

## Decisions

### Un servicio por ejecución, bajo demanda

La aplicación será propietaria de un gestor asíncrono con un identificador aleatorio por ejecución, una invitación pendiente como máximo y un registro en memoria de canales activos. La primera petición de código iniciará la escucha. Abrir la vista, cerrarla o cambiar de pestaña conservará el estado. Al agotarse la última invitación sin clientes activos se retirará la escucha. Un proceso permanente en tmux permitiría conexiones después de salir.

El gestor notificará los cambios a Textual sin bloquear la interfaz. La barra `#bar` abrirá un diálogo con estado, identificador de instancia, lista, botón de generación y tiempo restante. El modo compacto mantendrá el control enfocable, con etiqueta traducida y ayuda. Los mensajes de error distinguirán instalación, sesión de Tailscale, permisos y disponibilidad del servicio. El panel de F12 seguirá siendo independiente.

### Entrada privada con TLS

Se propone usar [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) en primer plano, con HTTPS habilitado en la tailnet y un puerto permitido y libre por instancia. El destino interno escuchará solo en bucle local. Serve se encargará del certificado para el nombre DNS del equipo. Esto permite a un navegador usar WebSocket seguro (WSS) sin instalar certificados manuales. Un servidor HTTP expuesto en la LAN admitiría rutas de acceso ajenas a Tailscale.

Antes de emitir un código, comprobar el estado de Tailscale, el nombre DNS, los permisos de Serve y la disponibilidad de la ruta privada. Reservar un puerto sin alterar rutas de otras aplicaciones. Rechazar conflictos con Funnel, configuraciones públicas o estados ambiguos. Nunca solicitar privilegios, cambiar políticas de red ni activar servicios públicos automáticamente.

Exigir que la política de acceso permita el puerto a los dispositivos previstos. Verificar el origen del par que comunica el proxy de confianza contra la información local de Tailscale y excluir nodos externos compartidos. Descartar cabeceras aportadas por el cliente como prueba de identidad. Si no se puede acreditar la pertenencia, denegar el intento antes de consumir el código. La identidad declarada por una aplicación solo sirve como etiqueta.

### Un código que localiza y autoriza

El código tendrá la forma `T1/<nombre-DNS>/<puerto>/<secreto>`. El destino corresponde al nombre completo de Tailscale y al puerto reservado para esa ejecución. El secreto tendrá 128 bits aleatorios en Base32 sin relleno. Presentar el código como un único texto seleccionable que también se pueda transcribir. Un PIN sin destino exigiría un directorio compartido o buscar otras instancias en la red.

La aplicación cliente compatible interpretará la versión, validará el nombre de Tailscale y el puerto, y abrirá exclusivamente `wss://<nombre-DNS>:<puerto>/trama/v1` con validación TLS y sin redirecciones. Enviará el secreto en el primer mensaje, nunca en la URL. La instancia solo aceptará su propia invitación pendiente. El reloj monotónico marcará el vencimiento a los 300 segundos. La comparación del secreto y su consumo serán una operación indivisible. Eliminar el secreto al consumirlo, sustituirlo, caducar o detener el servicio.

### Contrato mínimo para los dos clientes

Usar una biblioteca WebSocket compatible con asyncio y Python 3.11, con versión bloqueada en el proyecto. El canal persistente permite detectar desconexiones sin guardar credenciales de reanudación. Los mensajes de aplicación serán JSON de texto.

| Intercambio | Resultado |
| --- | --- |
| Primer mensaje `{"type":"pair","client":"android","secret":"…"}` o su variante con `"client":"web"` | Si se acepta, responder `{"type":"connected","instance":"…","connection":"…"}`. Ambos identificadores coinciden con los del panel. |
| Secreto inválido, ausente, repetido o fuera de plazo | Cerrar con error genérico sin confirmar la identidad de la instancia ni crear una fila. |
| Canal aceptado | Usar ping y pong del protocolo para detectar la pérdida del cliente. El cierre o el vencimiento del plazo de respuesta elimina la fila. |
| Otras operaciones | Rechazar y cerrar el canal sin reenviar mensajes al resto de Trama. |

Validar destino, ruta y formato antes de procesar mensajes. Exigir un origen HTTPS válido cuando el navegador envíe `Origin` y permitir su ausencia en clientes nativos. No usar cookies, autenticación ambiental ni el origen como sustituto del código. Limitar tamaño, tiempo de autenticación e intentos fallidos por par. Excluir mensajes y secretos de trazas y errores.

### Cierre y recuperación

Ante la salida, la pérdida de la tailnet, un cambio de identidad de red o la caída de Serve, bloquear nuevas admisiones, invalidar el código, cerrar los canales y liberar únicamente los recursos propios. Supervisar la sesión de Serve y vincular su final al proceso de Trama. Descartar resultados tardíos de un arranque cancelado. Al reintentar se creará una invitación nueva. El cierre no dependerá del estado de tmux.

## Risks / Trade-offs

- **Código más largo que un PIN** → Dar prioridad a que se pueda seleccionar completo y leer íntegro en una terminal estrecha. No copiarlo automáticamente al portapapeles.
- **Tailscale conectado sin HTTPS, permisos de Serve o acceso entre dispositivos** → Documentar estos requisitos previos y ofrecer un diagnóstico local sin emitir una invitación si falla la preparación del servidor.
- **Restricciones del navegador para conexiones privadas** → Verificar el contrato desde un origen HTTPS de prueba, con los permisos ordinarios del navegador y sin excepciones TLS.
- **Robo del código antes del uso** → Mostrarlo solo en el diálogo local, acotar su duración y permitir invalidarlo generando otro. Una desconexión requerirá otra invitación.

## Migration Plan

El uso local seguirá siendo el estado inicial. No habrá migración de SQLite ni cambios en el instalador para instalar Tailscale. Para volver a una versión anterior bastará con cerrar la instancia y sustituir la aplicación. La configuración de red y las sesiones locales se conservarán.
