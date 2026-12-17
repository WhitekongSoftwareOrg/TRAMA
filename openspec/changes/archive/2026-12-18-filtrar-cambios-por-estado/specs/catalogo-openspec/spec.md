## ADDED Requirements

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
