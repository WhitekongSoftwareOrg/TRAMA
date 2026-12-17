# Proposal

## Why

Hoy F5 sustituye el documento o la conversación del panel central por la terminal del proyecto. Poder desplegarla debajo permitirá consultar instrucciones mientras se ejecutan comandos y conservar la vista actual para quienes prefieran dedicar todo el panel central a la shell.

## What Changes

- Añadir en Ajustes (F9) una elección persistente entre «Vista central» (comportamiento actual y predeterminado) y «Panel inferior».
- Aplicar la elección al abrir la terminal del proyecto con F5 o su botón y al recuperarla desde Sesiones (F3).
- Desplegar el panel desde el borde inferior hacia arriba, mantener visible el contexto superior y permitir ocultarlo sin detener la shell.
- Mantener una sola shell por proyecto, iniciada en su raíz y reutilizable al cambiar de modo. Las conversaciones de agentes y las sesiones libres conservan su forma de apertura.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `preferencias` incorporará la elección del modo de apertura, su valor inicial y el comportamiento al guardar o cancelar.
- `sesiones` ampliará «Abrir la shell del proyecto» con los dos modos, el manejo del foco y la recuperación de la sesión.

## Impact

Afecta al formulario de ajustes, las traducciones, la distribución de la vista, el acceso a sesiones y el envío de entradas a la consola enfocada. Se actualizarán las pruebas y el manual. Se reutilizarán Textual, tmux y las asociaciones locales de SQLite. No se necesitarán dependencias nuevas ni un emulador externo.
