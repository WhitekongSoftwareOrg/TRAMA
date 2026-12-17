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

Trama debe (SHALL) clasificar cambios activos, cambios archivados y documentos vigentes anidados.

#### Scenario: Filtro de especificaciones vigentes
- **WHEN** se elige el filtro Vigentes
- **THEN** se muestran los documentos spec.md de openspec/specs sin mezclar las propuestas.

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

### Requirement: Ordenar el filtro Todas por trabajo pendiente

En «Todas», Trama debe (SHALL) mostrar primero las entradas en estado «Pendiente», después las entradas en estado «Hecha» cuyo trabajo esté sin integrar en la base seleccionada y pendiente de subir a GitHub, y finalmente las demás. Debe conservar cada entrada una sola vez y mantener el orden relativo previo dentro de cada grupo.

#### Scenario: Catálogo mixto
- **WHEN** el orden previo es A en curso, B pendiente, C en revisión, D pendiente, E vigente, F hecha e integrada y G hecha con trabajo sin integrar y sin subir a GitHub
- **THEN** «Todas» muestra B, D, G, A, C, E, F en ese orden.

#### Scenario: Trabajo local por publicar
- **WHEN** tres cambios hechos están fuera de la base y tienen respectivamente una rama aún sin publicar en GitHub, commits locales por subir y archivos publicables modificados tras la última subida
- **THEN** los tres aparecen en el segundo grupo, en su orden relativo anterior.

#### Scenario: Solo falta una de las dos operaciones
- **WHEN** una rama hecha está sincronizada con GitHub pero fuera de la base y otra ya se integró en la base aunque su rama nunca se publicó en GitHub
- **THEN** ambas quedan en el grupo general.
- **AND** una rama que solo está atrasada respecto a GitHub tampoco recibe prioridad por subida.

#### Scenario: La base elegida difiere de main
- **WHEN** la base es `develop` y una especificación hecha tiene una revisión sin subir a GitHub que ya está en `main` pero falta en `develop`
- **THEN** la especificación aparece en el segundo grupo y conserva la indicación de integración en `main`.
- **WHEN** se elige `main` como base y se actualiza la lista
- **THEN** la misma especificación pasa al grupo general aunque después llegue una comprobación anterior de `develop`.

#### Scenario: Información de Git insuficiente
- **WHEN** un cambio hecho carece de rama propia, no tiene destino GitHub o no se puede comprobar la integración o la subida pendiente
- **THEN** permanece visible en el grupo general y las entradas pendientes siguen primero.

#### Scenario: Actualización con la lista enfocada
- **WHEN** se confirma que el trabajo de la especificación seleccionada del segundo grupo se ha subido a GitHub y sigue fuera de la base
- **THEN** pasa al grupo general y el resaltado, el documento abierto y la celda seleccionada del mapa siguen correspondiendo a la misma especificación.

#### Scenario: Filtros específicos
- **WHEN** se cambia de «Todas» a «Cambios» o «Vigentes»
- **THEN** cada filtro conserva su contenido y orden anteriores sin aplicar las prioridades de «Todas».
