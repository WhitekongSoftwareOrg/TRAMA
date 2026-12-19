# Trama de escritorio

## Purpose

Permitir trabajar en una ventana propia de Linux con las mismas funciones, datos y garantías que en la referencia anterior, salvo las excepciones especificadas.

## ADDED Requirements

### Requirement: Trabajar en una ventana propia

Trama debe (SHALL) ofrecer una interfaz gráfica de escritorio desarrollada en Rust que permita completar los flujos locales sin abrir un emulador externo, una segunda interfaz de Trama o un navegador para alojar el panel.

#### Scenario: Flujo completo desde el escritorio
- **WHEN** se abre Trama desde el menú de Linux, se añade un repositorio de prueba, se edita una propuesta, se inicia un agente disponible y se revisa su diferencia Git
- **THEN** la ventana permite completar el recorrido, muestra el progreso y mantiene la asociación del cambio con su rama y su sesión.

#### Scenario: Entrada y redimensionado
- **WHEN** se abre la shell inferior, se redimensiona la ventana, se pega texto y se vuelve con el ratón al editor
- **THEN** la shell recibe el pegado una sola vez, adapta sus dimensiones y conserva su proceso
- **AND** la siguiente edición afecta solo al documento enfocado y los controles siguen accesibles.

### Requirement: Conservar la paridad de funciones

Trama debe (SHALL) permitir desde el escritorio cada acción de usuario disponible antes de la migración salvo el árbol Git y las excepciones explícitas en los deltas de escritorio con sus atajos, condiciones de disponibilidad, efectos, errores y confirmaciones. Los escenarios vigentes se verifican en GPUI. Se excluyen únicamente las condiciones propias de la interfaz interactiva independiente de terminal. La shell integrada, la web y la CLI siguen dentro del alcance.

#### Scenario: Publicación inicial con verificación pendiente
- **WHEN** se distribuye la versión 1.0.0 antes de completar la comparación
- **THEN** se puede activar GPUI por defecto si se documentan las limitaciones y se mantiene abierto el seguimiento de paridad
- **AND** la entrega no acredita los escenarios pendientes.

#### Scenario: Comparación de recorridos
- **WHEN** se reproduce cada escenario funcional con los mismos datos aislados en GPUI y en la referencia anterior, en español e inglés
- **THEN** coinciden los destinos, resultados, cambios persistidos, operaciones externas y restricciones de acceso, salvo las diferencias de arranque y navegación especificadas
- **AND** ninguna otra acción del catálogo previo queda sin acceso equivalente ni requiere ejecutar la versión anterior.

#### Scenario: Decisión pendiente de la persona
- **WHEN** un agente autorizado de una sesión libre solicita detener un servicio de prueba mediante `services.request_stop` y la persona rechaza la revisión en la ventana
- **THEN** se identifica la petición rechazada, el servicio sigue activo y ninguna otra vista puede reutilizar esa decisión.

#### Scenario: Cambio del responsable durante la revisión
- **WHEN** la persona acepta una solicitud de parada y el responsable de la escucha ha cambiado desde la revisión
- **THEN** la solicitud falla sin detener el servicio nuevo ni su anterior responsable
- **AND** se requiere una solicitud nueva y otra decisión local para actuar.

#### Scenario: Operación en segundo plano
- **WHEN** se mantiene pendiente una consulta de red y se cambia a otra pestaña para consultar un documento local
- **THEN** la ventana permite navegar y la respuesta tardía se aplica únicamente a su destino original sin cambiar el foco.

### Requirement: Compartir y cerrar la instancia gráfica

Trama debe (SHALL) tratar la ventana como la interfaz local de la instancia para las autorizaciones y la sincronización web. Cerrar la ventana debe aplicar las mismas protecciones y efectos de salida que F10.

#### Scenario: Navegador local y ventana
- **WHEN** se autoriza desde la ventana una visita manual local y se cambia la selección en el navegador
- **THEN** la ventana refleja la nueva selección y ambas vistas comparten una sola ejecución de cada sesión
- **AND** si el puerto local no está disponible, la ventana sigue operativa e informa del fallo.

#### Scenario: Salida con dos instancias
- **WHEN** se confirma la salida de una ventana con una sesión de la terminal integrada y un navegador autorizado mientras otra instancia sigue abierta
- **THEN** se liberan los canales de la primera, se invalidan sus autorizaciones y su sesión se puede recuperar al volver a abrirla
- **AND** la segunda instancia conserva sus conexiones y su estado.

### Requirement: Organizar los controles según su alcance

El escritorio debe (SHALL) separar las acciones de la aplicación, el proyecto, la lista de actividad y la especificación abierta.

#### Scenario: Navegar entre proyectos y acciones
- **WHEN** hay varias pestañas de proyecto
- **THEN** la barra superior ocupa todo el ancho, muestra el logo de Trama y reúne proyectos, conversaciones libres globales e incidencias con Conexiones y Tareas a la derecha
- **AND** Sesión libre y Resolver incidencia se ofrecen dentro del proyecto y las sesiones libres del proyecto se mantienen dentro del proyecto al cambiar de especificación.

#### Scenario: Filtrar la actividad y recorrer la lista
- **WHEN** se abre Actividad y se recorre una lista larga
- **THEN** el lateral comienza bajo la cabecera con selector de base y actualización mediante un icono con descripción, pestañas Todas, Cambios, Vigentes y Pendientes, un botón ancho Nueva especificación justo encima de la búsqueda inmediata siempre visible sin botón
- **AND** el mapa se mantiene al pie fuera del desplazamiento de la lista.

#### Scenario: Consultar una especificación
- **WHEN** se selecciona una entrada del catálogo o del mapa
- **THEN** se muestran las acciones aplicables de Desarrollar o Retomar, Modificar y Borrar, los documentos en el editor y Sigue la trama a la derecha
- **AND** Diferencias, Actualizar Git, Archivos y Terminal corresponden a su copia de trabajo.

#### Scenario: Volver a una especificación
- **WHEN** se alterna entre especificaciones con archivos y agentes abiertos
- **THEN** cada una recupera sus pestañas y borradores sin mezclar procesos ni rutas.

#### Scenario: Organizar las pestañas internas
- **WHEN** se abre una modificación, un agente o un archivo
- **THEN** se identifica su pestaña activa, se puede arrastrar a otra posición y cerrar de forma independiente sin perder borradores ajenos
- **AND** al enviar Modificar la pestaña da acceso al agente de planificación.

#### Scenario: Ajustar las columnas y seleccionar la base
- **WHEN** se arrastran los bordes de Actividad, Archivos o Sigue la trama
- **THEN** los paneles cambian de anchura conservando espacio para el editor
- **AND** al desplegar el selector de base las opciones se superponen a la lista sin desplazarla.

#### Scenario: Crear una especificación desde Actividad
- **WHEN** se activa Nueva especificación
- **THEN** el formulario queda centrado sobre el proyecto atenuado y bloquea la interacción con el fondo hasta cerrarlo.

#### Scenario: Gestionar las pestañas de trabajo
- **WHEN** se arrastra una pestaña de trabajo en la barra principal o en la de la especificación
- **THEN** cambia de orden en su barra conservando la selección y el recurso asociado
- **AND** el botón central cierra la pestaña pulsada y el derecho ofrece Cerrar pestaña y Cerrar otras en esa barra respetando los borradores y los controles fijos.

#### Scenario: Localizar la carpeta de una pestaña
- **WHEN** se selecciona Abrir ruta del proyecto o Abrir ruta del archivo desde el menú de una pestaña
- **THEN** se abre en el gestor de archivos del sistema la raíz del proyecto o la carpeta que contiene el archivo de esa pestaña.

#### Scenario: Selecciones y botones con el acento de la persona
- **WHEN** se guarda un acento en Ajustes y se cambia de proyecto o especificación
- **THEN** las pestañas y entradas seleccionadas usan ese acento y los indicadores de estado mantienen su significado
- **AND** al pasar por botones habilitados el cursor toma forma de mano.

#### Scenario: Consulta compacta de conexiones
- **WHEN** se abre Conexiones desde la barra superior
- **THEN** se muestra un cuadro compacto centrado sobre el fondo atenuado con acceso a los dispositivos y a las acciones de código y cierre.

#### Scenario: Redactar en Markdown
- **WHEN** se abre Nueva especificación o Resolver incidencia
- **THEN** el editor de código muestra la descripción con sintaxis Markdown y mantiene los adjuntos, el envío y la cancelación.

#### Scenario: Configurar desde un diálogo
- **WHEN** se abre Ajustes con F9 o desde la interfaz
- **THEN** la aplicación MUST mostrar un diálogo centrado con el fondo atenuado y preferencias agrupadas de apariencia, terminal y agentes
- **AND** Guardar conserva las preferencias y cancelar descarta el borrador sin perder la pestaña activa.

#### Scenario: Identificar el alcance de las pestañas y las acciones
- **WHEN** se trabaja en una especificación con varios recursos
- **THEN** la aplicación MUST distinguir las pestañas de proyecto de las pestañas de carpeta para documentos y recursos internos
- **AND** Actividad ofrece filtros y subfiltros segmentados y Subir, PR y la acción Desarrollar o Retomar se muestran como botones cuando corresponda.

#### Scenario: Usar controles sin indicaciones de teclado
- **WHEN** la persona recorre los controles de escritorio
- **THEN** la interfaz GPUI MUST usar Heroicons locales para los iconos de acción y omitir los atajos en botones, barras y formularios
- **AND** los controles de solo icono conservan un nombre descriptivo y las combinaciones siguen funcionando.

#### Scenario: Consultar atajos en el idioma activo
- **WHEN** se pulsa Atajos o Shortcuts en la esquina inferior derecha
- **THEN** la aplicación MUST mostrar un diálogo desplazable con los atajos agrupados por contexto en español o inglés
- **AND** cerrar o pulsar Escape devuelve al trabajo anterior sin perder el foco ni el borrador.
