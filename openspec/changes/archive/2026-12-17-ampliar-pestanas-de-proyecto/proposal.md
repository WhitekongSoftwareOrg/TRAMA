# Proposal

## Why

Las pestañas de Trama ocupan una sola fila de la terminal. Cuesta acertar con el ratón y distinguir dónde termina cada opción, tanto al cambiar de proyecto como al elegir qué muestra un panel.

## What Changes

- Dar a todas las pestañas tres filas clicables, esquinas superiores redondeadas y laterales propios. La opción activa de cada grupo tendrá la base abierta hacia su contenido y el acento del tema.
- Aplicar el mismo diseño a la barra superior de proyectos, selector y sesiones libres, al catálogo de especificaciones y a los visores de Archivos, Servicios y Diferencias.
- En Archivos, mostrar «Rama» y «Proyecto» como dos pestañas para elegir directamente la raíz. Indicar cuándo la rama no está disponible.
- Reservar el cierre de pestañas a la barra superior. El clic izquierdo solo cerrará en el control `×` de la fila central. Se conservarán el clic central, la rueda, los atajos, las flechas y los avisos.
- Mantener visibles y utilizables las opciones de cada panel en español e inglés, también con anchos reducidos. Separar visualmente las acciones de abrir, actualizar y cerrar de la selección de vista.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `espacio-de-trabajo` define la forma y la superficie de selección comunes y el comportamiento de la barra superior.
- `catalogo-openspec` presenta «Todas», «Cambios» y «Vigentes» como pestañas del catálogo.
- `archivos` ofrece selección directa entre «Rama» y «Proyecto».
- `servicios` identifica el filtro activo entre «Desarrollo» y «Todos».
- `diferencias-git` distingue los alcances «Rama completa» y «Sin commit».

## Impact

La distribución y los estilos afectan a `panel/app.py`, `panel/workspace.py` y `panel/style.tcss`. Los visores reutilizarán los estados de `panel/services.py` y `panel/diffs.py` y las traducciones de `panel/language.py`. La barra superior ocupará dos filas adicionales. Se comprobará el espacio útil en cada panel y se actualizará el manual. Se mantienen los datos, los criterios de filtrado y comparación, las dependencias y el ciclo de vida de las sesiones.
