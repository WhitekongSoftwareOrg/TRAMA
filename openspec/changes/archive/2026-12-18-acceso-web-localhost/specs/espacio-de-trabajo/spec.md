# Pestañas y distribución

## ADDED Requirements

### Requirement: Abrir Trama en el navegador desde la barra superior

Trama debe (SHALL) mostrar en el extremo superior derecho de la terminal un icono pequeño y enfocable que indique la disponibilidad de la vista web local. Al activarlo con un clic o con el teclado debe abrir la instancia actual en el navegador predeterminado del equipo.

#### Scenario: Identificar el acceso y consultar el puerto
- **WHEN** la vista local está lista y se pasa el puntero por el icono o se le da foco desde Inicio, un proyecto o una sesión libre
- **THEN** la ayuda muestra «Abrir en el navegador» o «Open in browser» según el idioma y la dirección efectiva `http://localhost:<puerto>/`
- **AND** el icono ocupa una sola posición de la barra y se distingue de Conexiones sin mostrar la dirección de forma permanente.

#### Scenario: Abrir con un solo clic
- **WHEN** se pulsa una vez el icono activo
- **THEN** se solicita una sola apertura en el navegador predeterminado y se ve directamente la instancia del puerto anunciado sin diálogos de configuración ni confirmación adicional
- **AND** al activarlo de nuevo con el teclado se utiliza el mismo puerto sin cambiar la pestaña ni la selección de Trama.

#### Scenario: Barra estrecha con una rama larga
- **WHEN** se reduce la terminal de 110 a 48 columnas y se vuelve a 110 con una rama larga en un proyecto editable
- **THEN** el icono permanece visible y pulsable a la derecha, sin solapar ni dejar fuera de la barra los controles de base, actualización, Conexiones o Ajustes.

#### Scenario: Navegador predeterminado no disponible
- **WHEN** falla la apertura del navegador
- **THEN** Trama conserva la vista de trabajo, explica el fallo en el idioma activo y muestra la dirección local para abrirla manualmente.

#### Scenario: Acceso web no disponible
- **WHEN** la instancia aún no puede servir la vista local
- **THEN** el icono se distingue como inactivo y su activación no lanza el navegador.
