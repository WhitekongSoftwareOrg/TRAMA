# Lectura de OpenSpec

## Purpose

Entender las capacidades actuales de un proyecto y distinguirlas de propuestas y cambios ya archivados.

## Requirements

### Requirement: Localizar la raíz

Trama debe (SHALL) resolver la raíz al elegir una carpeta dentro de OpenSpec.

#### Scenario: Selección desde una propuesta
- **WHEN** se selecciona openspec/changes/reservar-butacas
- **THEN** se abre el proyecto propietario con sus demás especificaciones.

### Requirement: Separar capacidades y cambios

Trama debe (SHALL) clasificar cambios activos, cambios archivados y documentos vigentes anidados. Trama debe (SHALL) ofrecer las pestañas Todas, Cambios y Vigentes e identificar como activa la que corresponde a la lista mostrada.

#### Scenario: Filtro de especificaciones vigentes
- **WHEN** se elige el filtro Vigentes
- **THEN** se muestran los documentos spec.md de openspec/specs sin mezclar las propuestas.

#### Scenario: Recorrer las tres vistas del catálogo
- **WHEN** en un proyecto con un cambio activo, uno archivado y una especificación vigente se seleccionan Cambios, Vigentes y Todas sucesivamente
- **THEN** Cambios muestra ambos cambios, Vigentes muestra solo la especificación y Todas reúne las tres entradas
- **AND** el mapa de actividad corresponde a la lista de la pestaña seleccionada.

#### Scenario: Usar el catálogo compacto
- **WHEN** se reduce la columna a 22 celdas y se elige una de las etiquetas compactas Todo, Plan o Base
- **THEN** se aplica respectivamente el filtro Todas, Cambios o Vigentes y se mantiene esa selección al ensanchar la columna.

### Requirement: Recorrer documentos

Trama debe (SHALL) mostrar la propuesta, el diseño, las tareas y los requisitos disponibles.

#### Scenario: Cambio con varios documentos
- **WHEN** una propuesta incluye documentos de varias capacidades
- **THEN** las flechas de la cabecera recorren sus documentos en el panel central.

### Requirement: Leer sin checkout

Trama debe (SHALL) consultar los documentos disponibles en HEAD si falta el árbol local de OpenSpec.

#### Scenario: Repositorio sin árbol de trabajo
- **WHEN** un clon sin copia de trabajo contiene propuestas en el último commit
- **THEN** el usuario puede leerlas sin restaurar archivos ni iniciar ediciones.
