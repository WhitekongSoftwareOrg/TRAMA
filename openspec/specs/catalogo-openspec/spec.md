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

### Requirement: Delimitar las filas del catálogo

Trama debe (SHALL) presentar cada entrada de Todas, Cambios y Vigentes en una fila con título destacado, estado en texto, recuento cuando haya tareas y datos de Git agrupados. Debe separar las filas contiguas con un trazo horizontal visible a lo ancho de la tabla, incluso sin foco ni selección.

#### Scenario: Dos entradas con el mismo título
- **WHEN** Todas muestra «plano-de-sala» vigente y un cambio archivado homónimo con cinco tareas completadas
- **THEN** cada fila muestra su propio título en negrita y un separador visible entre ambas permite distinguirlas sin depender del color
- **AND** la primera muestra «Vigente» sin recuento y la segunda «Hecha» con 5/5.

#### Scenario: Fila con más datos que la siguiente
- **WHEN** un cambio con rama sincronizada, fuera de main y con la PR #8 en conflicto precede a otro sin rama propia
- **THEN** la sincronización, la integración, el número y la alerta de conflicto quedan antes del separador
- **AND** «Sin rama propia» aparece bajo el título siguiente o en su columna de Git, dentro de la segunda fila.

#### Scenario: Filtro sin resultados
- **WHEN** el filtro seleccionado carece de entradas
- **THEN** se muestra el mensaje de lista vacía correspondiente sin cabeceras, separadores ni filas seleccionables.

### Requirement: Adaptar la tabla al ancho disponible

Trama debe (SHALL) alinear los campos bajo cabeceras localizadas en la vista amplia y apilarlos en la vista compacta según el espacio disponible en la lista. Ambas disposiciones deben permitir leer todos los campos mediante desplazamiento vertical, sin desplazamiento horizontal ni solapamientos.

#### Scenario: Comparación en vista amplia
- **WHEN** la lista dispone de 76 celdas útiles y muestra entradas con 3/5 tareas, 5/5 tareas y sin tareas
- **THEN** los títulos, estados, tareas y datos de Git se alinean bajo «Especificación», «Estado», «Tareas» y «Git» respectivamente
- **AND** las dos primeras filas muestran junto al recuento una barra parcial y otra completa, y la tercera deja libre el espacio de tareas sin desplazar Git.

#### Scenario: Nombres largos en el lateral
- **WHEN** el panel izquierdo mide 28 o 22 columnas y contiene «gestionar-reservas-entrada» y «gestionar-reservas-salida»
- **THEN** ambos títulos se leen completos en sus propias filas, con el estado debajo y los datos de Git a continuación
- **AND** el recuento se alinea a la derecha junto al estado o pasa entero a la línea siguiente si falta espacio
- **AND** en español y en inglés se siguen leyendo el número y la alerta de una PR en conflicto.

#### Scenario: Redimensionado durante el trabajo
- **WHEN** se estrecha y vuelve a ampliar la lista mientras un agente trabaja en una entrada de título largo
- **THEN** se conservan el filtro, el orden, la entrada abierta y la posición del cursor sobre la misma entrada
- **AND** el indicador animado permanece junto al estado de su fila sin alterar letras del título, cifras ni otras filas.

### Requirement: Reconocer y activar una fila completa

Trama debe (SHALL) distinguir la entrada abierta y el cursor de teclado con marcas visibles que no dependan solo del color. Cada fila debe ofrecer una única parada de navegación y poder activarse desde cualquiera de sus líneas de contenido.

#### Scenario: Explorar sin perder la referencia
- **WHEN** con una especificación abierta se baja una fila con la flecha y se pasa el puntero sobre una tercera
- **THEN** la fila abierta mantiene su marca, la segunda muestra el cursor y el resaltado en toda su altura y la tercera solo recibe el efecto del puntero
- **AND** el documento sigue abierto hasta activar otra fila y al pulsar Intro se activa la segunda.

#### Scenario: Activación desde los detalles
- **WHEN** se pulsa la última línea de Git de una fila de varias líneas
- **THEN** se activa la misma entrada que al pulsar su título o la celda correspondiente del mapa
- **AND** las cabeceras y los separadores no añaden pasos al navegar con las flechas ni entradas al mapa.

### Requirement: Elegir una subpestaña en Cambios

Trama debe (SHALL) ofrecer solo dentro de Cambios las subpestañas Todos, Trabajando, Pendientes de subir y Por crear PR, con una única selección visible mediante texto o símbolo. Cada entrada en Cambios debe comenzar en Todos.

#### Scenario: Alcance de Todos
- **WHEN** se entra en Cambios desde Todas en un proyecto con un borrador, una propuesta activa, una archivada y una especificación vigente
- **THEN** Todos muestra las tres primeras entradas en el orden habitual de Cambios
- **AND** al seleccionar Trabajando y pasar a Vigentes o Todas, las subpestañas desaparecen y esas vistas muestran su contenido habitual.

#### Scenario: Acceso en una lista estrecha
- **WHEN** se reduce la lista a 22 columnas y se cambia entre español e inglés
- **THEN** se conserva la selección y se puede activar cada opción traducida con teclado y con clic sin solapamientos ni desplazamiento horizontal.

### Requirement: Identificar los cambios por actividad y publicación

Trama debe (SHALL) incluir en Trabajando las filas con el indicador de actividad del agente, en Pendientes de subir las ramas propias con trabajo local por publicar y en Por crear PR las ramas sincronizadas con trabajo propio pendiente de integración y ausencia verificada de solicitud asociada. Debe evaluar la actividad independientemente de Git y del archivo de la propuesta.

#### Scenario: Agente con ediciones locales
- **WHEN** un agente trabaja en una rama con archivos modificados y otro está inactivo con tareas sin completar y sin rama
- **THEN** el primero aparece tanto al elegir Trabajando como al elegir Pendientes de subir y el segundo solo en Todos.

#### Scenario: Diferencias con el remoto
- **WHEN** se elige Pendientes de subir
- **THEN** aparecen las ramas con ediciones locales, commits exclusivos locales o trabajo propio aún sin publicar, incluso si hay una PR abierta o la propuesta está archivada
- **AND** se excluyen las ramas limpias solo atrasadas, las recién creadas sin trabajo propio y las versiones ya integradas sin novedades locales.

#### Scenario: Publicación y solicitud sucesivas
- **WHEN** se confirma la sincronización de una rama con commits propios fuera de su base y el proveedor confirma que no existe solicitud asociada en ese repositorio
- **THEN** el cambio sale de Pendientes de subir y aparece en Por crear PR
- **AND** deja de aparecer en Por crear PR al confirmar una solicitud, aunque después se cierre sin fusionar o se integre.

#### Scenario: Información incompleta
- **WHEN** falla la consulta remota de una rama limpia o no se puede verificar la ausencia de PR para una rama sincronizada
- **THEN** la incertidumbre por sí sola no incluye el cambio en ninguno de los dos filtros de publicación y sigue disponible en Todos.

### Requirement: Mantener la lectura al actualizar los resultados

Trama debe (SHALL) actualizar la lista y el mapa en el mismo orden al cambiar la subpestaña o recibir nuevos estados, sin abrir otro documento ni iniciar operaciones de publicación. Debe conservar el cursor en la misma entrada si permanece visible y situarlo en la primera coincidencia si desaparece y quedan resultados.

#### Scenario: Fin del último turno activo
- **WHEN** termina la actividad del único cambio de Trabajando mientras se lee su diseño
- **THEN** la subpestaña sigue activa, se indica que no hay coincidencias y quedan vacíos la tabla y el mapa, sin selección navegable
- **AND** el diseño sigue abierto y al volver a Todos su fila recupera la marca de documento abierto.

#### Scenario: Cambio del conjunto visible
- **WHEN** el filtro contiene A, B y C en ese orden, el cursor está en B y B deja de cumplir el criterio
- **THEN** la lista y el mapa muestran A y C en ese orden, el cursor queda en A y activar la segunda celda abre C.
