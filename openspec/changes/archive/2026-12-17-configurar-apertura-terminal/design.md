# Design

## Context

En `panel/app.py`, F5 y el botón Terminal llaman a `action_shell`. La ruta `open_independent` busca una shell viva del proyecto o la inicia en su raíz. Después, `connect` asigna la sesión a `self.agent` y muestra la consola central. F3 llega por `resume_live` y `open_project`, que guardan la sesión en la pestaña. Estas dos rutas deben coincidir en la presentación elegida.

## Goals / Non-Goals

**Goals**

- Separar la elección de vista de la identidad de la shell y del estado del documento o agente visible.
- Conservar los atajos y el portapapeles de cada consola cuando compartan la pantalla.

**Non-Goals**

Quedan fuera el lanzamiento de ventanas del sistema operativo, las shells adicionales por proyecto, el ajuste manual de altura y los cambios en la apertura de agentes o sesiones libres. «Vista central» designa el comportamiento actual de F5.

## Decisions

1. **Preferencia local de Trama.** Añadir `shell_layout` a `Preferences` con valores estables `center` y `bottom`. El selector de `Settings` usará las traducciones de `panel/language.py`. Guardar mediante `save_settings` permitirá aplicar la elección a todos los proyectos sin guardar datos en sus repositorios. Separar el modo visible del guardado evitará mover una shell al guardar F9.
2. **Una ruta de presentación para F5, el botón y F3.** Mantener la búsqueda y el alta de la shell en tmux y SQLite. Para F3, activar primero la pestaña del proyecto y entregar la sesión elegida a la misma ruta de presentación. Evitar que el historial sobrescriba la sesión central de la pestaña con la shell inferior. En modo central se usará la conexión actual. Al pasar al modo inferior desde una shell central se recuperará arriba el documento del proyecto o su vista inicial, sin conectar dos consolas a la misma shell.
3. **Panel integrado en la columna central.** Reservar bajo el contenido una segunda instancia de `Console` con un identificador propio. Identificar también la consola central de forma explícita. Una pantalla modal impediría trabajar arriba y reutilizar el único visor ocultaría la conversación. El borde inferior quedará fijo mientras el superior asciende al desplegar el panel. Limitar su altura según las filas disponibles y recalcularla al redimensionar. Conservar la selección y el desplazamiento del lector. Actualizar solo las consolas visibles, cada una con sus dimensiones.
4. **Foco y duración.** F5 con la shell inferior enfocada u Ocultar retirarán el panel y devolverán el foco al contenido superior. F5 desde arriba enfocará el panel si ya está desplegado. Al cambiar de pestaña se desvinculará la vista inferior y se conservará la shell en tmux. Una shell terminada dejará de ser reutilizable. Se mantendrá el tratamiento actual de errores de apertura sin sustituir el contenido superior.

## Risks / Trade-offs

- **Entrada en la sesión equivocada.** `panel/clipboard.py` comprueba el pegado contra `self.agent`. Verificar la consola de destino, su visibilidad, el proyecto, la sesión y el foco al completar la lectura asíncrona. Descartar el pegado si el destino cambió. Conservar Ctrl+C para copiar una selección.
- **Pérdida de contexto al cambiar de pestaña.** Reservar `ProjectTab.session` para el contenido central. Comprobar la vuelta a la lectura y a una conversación en curso tras abrir la shell desde F3.
- **Pocas filas disponibles.** Priorizar la línea de entrada, el control Ocultar y contenido superior visible. Comprobar la distribución a 80 × 24 y restaurarla al ampliar.

## Migration Plan

La lectura de `settings.json` usará `center` ante un campo ausente o inválido. El siguiente guardado persistirá la opción mediante el mecanismo existente. Para volver al comportamiento anterior bastará elegir «Vista central». Las versiones anteriores ignoran campos desconocidos. Las sesiones y el esquema de SQLite se conservarán.
