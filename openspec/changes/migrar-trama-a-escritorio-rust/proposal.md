# Trama de escritorio en Rust

## Why

El lanzador gráfico actual abre Trama dentro de una terminal compatible. La migración permitirá trabajar directamente en una ventana de Linux y continuar los proyectos, sesiones y automatizaciones existentes.

## What Changes

- Migrar a Rust la interfaz gráfica, la lógica de aplicación, la persistencia, los servicios, la terminal integrada y las entradas de automatización. El programa instalado podrá ejecutarse sin Python, Textual, uv ni foot.
- **BREAKING** Cambiar el arranque por defecto en una sesión gráfica y los prerrequisitos de compilación desde el clon. La interfaz interactiva independiente de terminal queda como opción heredada, sin obligación de mantenimiento ni de paridad. Los comandos de automatización siguen disponibles sin entorno gráfico.
- Mantener los flujos actuales salvo las excepciones de escritorio especificadas, incluidos teclado, ratón, idiomas, terminal integrada, web local y herramientas de agentes. Verificar la equivalencia por escenario y por acción antes de sustituir la distribución actual.
- Separar las pestañas principales de las de cada especificación. Usar pestañas internas reordenables para formularios, archivos y agentes. Situar las sesiones libres según el destino elegido. Colocar Actividad bajo una cabecera de ancho completo con el logo de Trama, ajustar los paneles con el ratón y editar directamente con resaltado de sintaxis.
- Reutilizar los datos locales y las sesiones de tmux sin importación manual ni duplicación de trabajos.

- Facilitar el cierre, la reordenación y la apertura de carpetas desde las pestañas de trabajo. Simplificar la elección de sesión libre y destacar Nueva especificación encima de Buscar. Comprobar el primer inicio de agentes desde el binario sin lanzador.

- Usar el acento configurado en las selecciones, mostrar el cursor de mano en los botones activos y simplificar la actualización de base y Conexiones. Editar las descripciones de propuestas e incidencias como Markdown.

- Integrar Ajustes en un diálogo de GPUI Kit y distinguir proyectos, recursos, filtros y acciones mediante pestañas, segmentos y botones.

- Homogeneizar la iconografía de GPUI con Heroicons y reunir las indicaciones del teclado en Atajos / Shortcuts.

- Distribuir Trama 1.0.0 para Linux con escritorio GPUI por defecto y un solo ejecutable de Trama. Publicar las limitaciones conocidas y seguir verificando la paridad en el cambio abierto.

## Capabilities

### New Capabilities

- `escritorio` — Ventana nativa, equivalencia funcional con la referencia y ciclo de vida de la instancia gráfica.

### Modified Capabilities

- `catalogo-openspec` — Edición directa y retirada del árbol Git en GPUI.
- `ramas-git` — Separar la actualización de la base y la de cada rama.
- `sesiones` y `agentes` — Pestañas independientes en cada especificación y acciones dentro del proyecto.
- `diferencias-git` — Revisar parches con decoraciones en el editor.

- `archivos` — Abrir texto, imágenes y vídeo en la ventana Rust y conservar el acceso a la aplicación del sistema.

- `instalacion` — Actualizar la preparación desde el clon, el arranque instalado y la continuidad de datos al cambiar de motor.

## Impact

Afecta a los módulos de `panel/`, las entradas `trama` y `desktop/trama.desktop`, el instalador, los recursos, la documentación y las pruebas. Git, tmux, SQLite, OpenSpec y los clientes externos mantienen sus funciones. Se conservan los contratos de las demás capacidades y se comprueba por separado la compatibilidad con los cambios activos de catálogo y Tailscale, sin dar por cerrado ninguno.
