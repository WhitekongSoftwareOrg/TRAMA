# Pestañas y distribución

## ADDED Requirements

### Requirement: Consultar, abrir y cerrar secciones por destino

Trama debe (SHALL) permitir a los agentes autorizados enumerar las secciones de la instancia y de cada pestaña accesible, consultar su visibilidad y pedir explícitamente abrirlas o cerrarlas. Debe devolver el estado efectivo, mantenerlo al repetir una petición satisfecha y respetar los controles de cierre de cada sección.

#### Scenario: Peticiones repetidas en una ventana amplia
- **WHEN** se solicita abrir Archivos dos veces en una pestaña de proyecto a 140 columnas y después cerrarlo dos veces
- **THEN** ambas aperturas devuelven visible y ambos cierres devuelven oculto, sin duplicar el panel ni cambiar el estado de otra pestaña.

#### Scenario: Sección en vista estrecha
- **WHEN** a 60 columnas se abre Servicios desde un documento y se pide cerrar Servicios
- **THEN** se puede consultar la sección mientras ocupa la vista y al cerrarla se recuperan el documento y su posición de lectura.

#### Scenario: Ocultar la terminal inferior
- **WHEN** el agente solicita cerrar la sección de terminal inferior y después volver a abrirla en el mismo proyecto
- **THEN** se oculta la vista y se recupera el mismo proceso con su directorio y contenido, sin cerrar la sesión.

#### Scenario: Diálogo con datos pendientes
- **WHEN** se intenta cerrar Ajustes con una edición pendiente sin indicar una decisión válida o abrir una sección incompatible con ese diálogo
- **THEN** Trama informa del impedimento y mantiene el diálogo, los valores y el foco sin guardar ni descartar cambios.

#### Scenario: Acceso desde Inicio
- **WHEN** se abre y se cierra Sesiones desde Inicio y después se solicita Progreso sin proyecto
- **THEN** el diálogo se abre y devuelve el foco a Inicio al cerrarse, y Progreso informa de que requiere un proyecto sin activar otra pestaña.
