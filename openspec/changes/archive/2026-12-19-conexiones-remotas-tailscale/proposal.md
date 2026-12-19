# Conectar clientes Android y web a Trama mediante Tailscale

## Why

Quien tiene Trama abierta en el ordenador necesita poder identificarla y conectarse desde el móvil o el navegador con un solo código, incluso si hay varias instancias en la misma red privada.

## What Changes

- Añadir **Conexiones** a la barra superior. Desde ahí se podrán consultar los clientes activos y generar un código para otro dispositivo.
- Permitir que una aplicación Android o web localice la instancia y establezca un canal autenticado a través de la misma red de Tailscale, sin introducir una dirección o un puerto aparte.
- Limitar cada código a un uso y cinco minutos. Cerrar los canales al salir de Trama o perder la conexión a Tailscale. Las sesiones locales de tmux conservarán su comportamiento actual.
- Explicar en el README cuándo se necesita Tailscale, cómo preparar ambos equipos y cómo conectarse. El uso local seguirá disponible sin Tailscale.

## Capabilities

### New Capabilities

- `conexiones-remotas` — Acceso privado mientras Trama esté abierta, emparejamiento por código y consulta de conexiones activas.

### Modified Capabilities

- `espacio-de-trabajo` — Ampliar «Adaptar las barras al espacio» para mantener accesible **Conexiones** en la barra superior, también en ventanas estrechas.

## Impact

Afecta al ciclo de vida de la aplicación Textual, la barra superior, la traducción, las pruebas y el README. Incorpora un contrato de conexión para clientes externos y una integración opcional con Tailscale en Linux.

El alcance termina en establecer, identificar, mantener y cerrar la conexión. Quedan fuera el desarrollo de ambos clientes, el control remoto de la terminal y la transmisión de datos de proyectos, agentes o sesiones.
