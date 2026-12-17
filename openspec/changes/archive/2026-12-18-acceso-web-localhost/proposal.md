# Abrir la misma instancia de Trama en el navegador local

## Why

Quien ya está trabajando en Trama necesita poder pasar al navegador del mismo ordenador sin configurar un servidor, buscar un puerto libre ni volver a abrir el proyecto.

## What Changes

- Al iniciar Trama, reservar un puerto libre para `http://localhost:<puerto>/` y mantenerlo hasta salir. La vista web estará disponible incluso antes del primer clic.
- Añadir un icono pequeño en el extremo superior derecho de la terminal. Su ayuda mostrará la dirección y un clic abrirá la vista en el navegador predeterminado.
- Compartir la interfaz en curso entre terminal y navegador. Abrir, recargar o cerrar la pestaña web conservará el trabajo y las sesiones existentes.
- Limitar el acceso al propio equipo. El clic autorizará la apertura directamente. Si se escribe la dirección en un navegador sin autorización, se podrá confirmar el acceso desde la terminal.
- Explicar en el README cómo entrar manualmente y cuándo se necesita Tailscale para clientes remotos.

## Capabilities

### New Capabilities

- `acceso-web-local` — Disponibilidad en localhost, acceso a la instancia activa, aislamiento y cierre de la vista web.

### Modified Capabilities

- `espacio-de-trabajo` — Añadir un requisito para el icono de apertura en la barra superior y su comportamiento en ventanas estrechas.

## Impact

Afecta al ciclo de vida y al renderizado de Textual, los controles de la barra, las traducciones, el empaquetado de recursos web locales, la documentación y las pruebas. Se mantienen los datos locales, la gestión de sesiones en tmux y el panel de Servicios.

El cambio activo `conexiones-remotas-tailscale` exige Tailscale para clientes web en el contexto remoto. Esta propuesta se limita al navegador del propio equipo. Mantiene independientes el protocolo remoto, sus invitaciones y el botón Conexiones.
