# Diseño del selector de carpeta

## Context

En `panel/app.py`, el botón `#free` y Ctrl+N llaman a `action_free`. Hoy `open_independent` elige `free_root` para el modo `free` y pasa la carpeta tanto a `Tmux.start` como a `Store.remember`. En `panel/workspace.py`, cada pestaña libre se identifica por su sesión y deja `self.project` vacío. Esto permite distinguir una pestaña de proyecto de una conversación que se inició en esa misma ruta.

## Goals / Non-Goals

**Objetivo**. Mantener una única ruta de apertura para teclado y ratón y garantizar que el directorio mostrado, el de arranque y el registrado coincidan.

**Fuera de alcance**. Elegir carpetas arbitrarias, guardar un destino preferido, cambiar la asociación de conversaciones anteriores o modificar el flujo de la shell y el de revisión inicial.

## Decisions

1. **Resolver los destinos en la pestaña de origen.** Tomar `self.project` como «Proyecto actual», igual que F5. La carpeta de la rama seleccionada puede cambiar al navegar entre especificaciones y pertenece al flujo de desarrollo. Usar `free_root` para «Carpeta de Trama», que ya apunta a la raíz de la instalación en ejecución. Desde Inicio o una pestaña libre, abrir directamente en esa raíz evita deducir un proyecto a partir de otra pestaña o del historial.
2. **Pedir la elección en la acción compartida.** Presentar un diálogo de Textual en `panel/widgets.py` con dos opciones y sus rutas. Usar `panel/language.py` para traducir las etiquetas a «Current project» y «Trama folder». Reservar el selector de carpetas existente para la navegación libre por el disco. El diálogo devolverá la ruta elegida o una cancelación. Esperar al cierre antes de iniciar la sesión respeta la comprobación de pantallas activas de `open_independent`.
3. **Pasar la ruta como argumento de esa apertura.** Mantener intactos `self.project` y `free_root` evita que la elección afecte a sesiones posteriores. Reutilizar el modo `free`, la herramienta configurada y la clave de especificación vacía. Usar la misma ruta para tmux y SQLite, y activar `open_free_tab` por identificador de sesión. Así, dos conversaciones en una misma carpeta siguen siendo independientes. El esquema actual ya almacena esa ruta.

## Risks / Trade-offs

- **Un paso adicional para Ctrl+N en un proyecto** → Ofrecer acceso por teclado a las dos opciones y conservar el acceso directo cuando solo hay un destino.
- **Carpeta eliminada o inaccesible al confirmar** → Comprobar la disponibilidad antes del arranque y mostrar el error de apertura si falla. Evitar cualquier reintento automático en otro directorio.
- **Confusión entre proyecto y conversación al recuperar pestañas** → Comprobar con dos sesiones vivas que la recuperación distingue los identificadores y conserva el modo libre aunque la ruta coincida con un proyecto registrado.
