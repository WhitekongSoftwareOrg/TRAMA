# Spec Delta

## ADDED Requirements

### Requirement: Explorar el historial completo del proyecto

Kagi, como aplicación compañera de Trama, debe (SHALL) mostrar en un grafo navegable los commits disponibles localmente alcanzables desde HEAD, las ramas locales, las ramas de seguimiento remoto y las etiquetas del repositorio del proyecto. Debe permitir localizar referencias, consultar commits y recargar los datos locales.

#### Scenario: Explorar con el ratón
- **WHEN** se elige una rama o etiqueta en el panel de referencias, se desplaza el historial con la rueda y se pulsa una fila y luego un archivo
- **THEN** la referencia lleva al commit correspondiente, la fila seleccionada destaca junto a su nodo y el detalle muestra el parche del archivo con las adiciones y eliminaciones diferenciadas
- **AND** el grafo usa nodos y líneas vectoriales de colores alineados con las filas, con conexiones continuas al cargar más historial y al redimensionar.

#### Scenario: Explorar con el teclado en poco espacio
- **WHEN** se estrecha la ventana y se navega con el teclado entre referencias, historial, archivos y parche
- **THEN** cada zona es accesible con foco visible y se puede volver al historial sin perder el commit ni el desplazamiento
- **AND** las etiquetas de referencia, el indicador de HEAD y la selección se distinguen sin depender solo del color.

#### Scenario: Historial divergente
- **WHEN** se abre Git desde una especificación con worktree propio en un proyecto con un merge, una rama local sin fusionar, otra solo en origin ya descargada y un commit alcanzable solo por etiqueta
- **THEN** el grafo muestra los dos padres del merge y permite alcanzar los tres extremos por su referencia sin limitarse a las ramas de especificaciones
- **AND** HEAD corresponde a la raíz registrada del proyecto aunque la base seleccionada sea distinta.

#### Scenario: Comparar un merge con sus padres
- **WHEN** se selecciona un merge y se cambia la comparación del primer padre al segundo
- **THEN** se actualizan los archivos y el parche respecto al padre elegido, se identifica la comparación activa y el merge sigue seleccionado.

#### Scenario: Consultar un commit antiguo
- **WHEN** se navega más allá del primer lote hasta un commit que modificó un archivo de texto y se selecciona ese archivo
- **THEN** se pueden consultar el identificador, autor, fecha, mensaje, archivos afectados y líneas añadidas y eliminadas sin un límite fijo de historial.

#### Scenario: Recargar sin alterar la copia
- **WHEN** otra herramienta crea una rama local y se recarga el grafo con cambios preparados y otros sin preparar
- **THEN** aparece la nueva rama y la consulta conserva HEAD, referencias, índice, archivos, base y worktrees tal como estaban justo antes de recargar
- **AND** la consulta no solicita credenciales ni inicia operaciones de red, preparación, cambio de rama o publicación.

#### Scenario: Navegar después de varias recargas
- **WHEN** se recarga tres veces el historial, se espera a que termine cada recarga y se pulsa la flecha abajo una vez desde el primer commit de una lista con varios commits
- **THEN** la selección avanza exactamente un commit y al pulsar Intro se abre el detalle del commit seleccionado.

#### Scenario: Repositorio vacío o carpeta ajena
- **WHEN** se pulsa Git en un repositorio sin commits o en una carpeta sin repositorio propio
- **THEN** Trama distingue ambos estados en el idioma activo, permite volver o reintentar y evita mostrar el historial de un repositorio padre o de otro proyecto.

### Requirement: Gestionar ramas desde Kagi

Kagi debe (SHALL) permitir gestionar ramas locales y remotas y worktrees del proyecto elegido mediante acciones explícitas, identificar el repositorio y destino antes de escribir y comunicar los cambios a Trama. Abrir, enfocar y sincronizar proyectos debe (SHALL) conservar el estado Git sin iniciar operaciones remotas.

#### Scenario: Operar en un proyecto libre
- **WHEN** se selecciona B, se crea una rama, se cambia a ella y se fusiona otra rama libre tras revisar el plan
- **THEN** se aplican las operaciones a B y se actualizan sus referencias y estado en Trama sin tocar A, sus sesiones ni los worktrees de otras especificaciones
- **AND** se conserva la base explícita configurada y el modo de seguimiento de HEAD refleja la rama actual.

#### Scenario: Publicación solicitada
- **WHEN** se solicita publicar una rama desde Kagi
- **THEN** se muestran el repositorio, la rama, el remoto, los cambios y el destino antes de confirmar, se vuelve a verificar el estado y se cancela si ha cambiado
- **AND** no se fuerza la subida ni se crea una solicitud de integración por el mero hecho de publicar.

#### Scenario: Recuperar cambios sin aviso
- **WHEN** se pierde un aviso tras renombrar o eliminar una rama libre y se vuelve a Trama
- **THEN** Trama vuelve a consultar el repositorio, refleja el cambio y señala una base explícita ausente sin reemplazarla ni descartar ediciones.

### Requirement: Proteger ramas y worktrees ocupados

La integración debe (SHALL) impedir operaciones incompatibles sobre ramas y worktrees usados por agentes u operaciones en curso de Trama o Kagi, independientemente de la ventana y de la vía de acceso. Debe (SHALL) conservar la consulta local si no se puede verificar la disponibilidad.

#### Scenario: Un agente trabaja en otra copia
- **WHEN** un agente usa un worktree y desde otra ventana se intenta cambiar su rama, eliminarla, reescribirla, fusionar sobre ella o retirar la copia
- **THEN** se bloquea la operación antes de alterar archivos, índice o referencias, se identifica el recurso ocupado y se permite consultar el historial y operar sobre recursos independientes.

#### Scenario: Ocupación posterior a la vista previa
- **WHEN** una rama queda ocupada después de preparar una operación y antes de confirmarla, o dos clientes intentan reservar el mismo destino
- **THEN** se comprueba de nuevo la disponibilidad y solo el titular de la reserva puede escribir hasta que finalice
- **AND** tras liberarse el recurso se puede repetir la operación con un plan actualizado.

#### Scenario: Pérdida de conexión
- **WHEN** se interrumpe el enlace con Trama o se desconoce si sigue activa una operación
- **THEN** Kagi identifica el estado de solo lectura y bloquea nuevas escrituras hasta reconciliar el estado real
- **AND** al reconectar no repite operaciones previas automáticamente.
