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

### Requirement: Paginar las especificaciones del filtro activo

Trama debe (SHALL) dividir el resultado ordenado de Todas, Cambios o Vigentes en páginas consecutivas de 100 especificaciones, salvo la última, que puede contener menos. La lista debe mostrar una sola página a la vez y conservar el orden del filtro sin omisiones ni duplicados.

#### Scenario: Recorrido de tres páginas
- **WHEN** se abre un filtro con 201 entradas y se avanza dos veces con «Siguiente»
- **THEN** la lista contiene sucesivamente las posiciones 1 a 100, 101 a 200 y solo la 201
- **AND** cada avance selecciona la primera especificación de la nueva página y la deja visible.

#### Scenario: Regreso a la página anterior
- **WHEN** se activa «Anterior» al comienzo de la segunda página
- **THEN** se recuperan las primeras 100 especificaciones con la número 100 seleccionada y visible.

#### Scenario: Cambio de filtro
- **WHEN** desde la segunda página de Todas se elige Vigentes con 101 coincidencias
- **THEN** se muestran las primeras 100 vigentes en su orden habitual y queda seleccionada la primera.

#### Scenario: Selección que cambia de posición
- **WHEN** al actualizar el catálogo la especificación seleccionada pasa de la posición 100 a la 101
- **THEN** la lista muestra la segunda página con esa misma especificación seleccionada y conserva el documento abierto si sigue disponible.

#### Scenario: Desaparición de la última página
- **WHEN** se elimina la única entrada de la segunda página de un filtro con 101 resultados y se actualiza la lista
- **THEN** se muestra la primera página con las 100 entradas restantes y una selección válida, sin controles de paginación.

### Requirement: Revelar la paginación al final del primer bloque

Trama debe (SHALL) ocultar toda indicación de paginación en la primera página hasta llegar a la especificación 100. Solo debe ofrecer «Siguiente» después de la última entrada si quedan resultados y «Anterior» al principio si hay una página previa. Ambos controles deben poder activarse por teclado y ratón.

#### Scenario: Hasta cien coincidencias
- **WHEN** el filtro contiene 0, 1, 99 o 100 entradas y se recorre la lista hasta el final
- **THEN** se conserva el estado vacío o se muestran todas las coincidencias sin controles, contadores ni ayudas de paginación.

#### Scenario: Antes de alcanzar la entrada cien
- **WHEN** hay 101 resultados y la entrada 100 aún queda por debajo del área visible de la primera página
- **THEN** no se ve ningún botón, número de página, aviso ni atajo de paginación y el foco no pasa por controles de página antes de esa entrada.

#### Scenario: Primera entrada adicional
- **WHEN** se llega al final de la primera página con 101 resultados
- **THEN** «Siguiente» aparece inmediatamente después de la especificación 100
- **AND** desplazarse hasta ese control mantiene la primera página y activarlo muestra la entrada 101 con «Anterior» y sin «Siguiente».

#### Scenario: Última página completa
- **WHEN** se llega al final de la segunda página con exactamente 200 resultados
- **THEN** la entrada 200 cierra la lista sin ofrecer una tercera página.
