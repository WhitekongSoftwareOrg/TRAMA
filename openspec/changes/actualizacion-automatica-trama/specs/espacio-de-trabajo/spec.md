# Pestañas y distribución

## ADDED Requirements

### Requirement: Ofrecer la actualización de Trama en la barra superior

Trama debe (SHALL) mostrar un único botón «Actualizar y reiniciar» en la zona derecha de la barra superior, inmediatamente a la izquierda del acceso al navegador, cuando haya una versión apta. La acción debe estar disponible con teclado y ratón en Inicio, proyectos y sesiones libres, sin robar el foco ni confundirse con la actualización de la base Git.

#### Scenario: Llegada de una actualización durante una conversación
- **WHEN** la persona escribe en una terminal de 160 columnas y termina la consulta con una actualización disponible
- **THEN** aparece arriba a la derecha «Actualizar y reiniciar» sin abrir un diálogo ni interrumpir la entrada
- **AND** al pasar por Inicio, un proyecto y una sesión libre se conserva un solo botón para la misma versión.

#### Scenario: Estado sin oferta
- **WHEN** la comprobación aún no ha terminado o acaba sin una versión apta
- **THEN** el botón de actualización de Trama permanece oculto y no ocupa espacio ni recibe el foco.

#### Scenario: Cambio de idioma y ancho
- **WHEN** se cambia a inglés con una actualización disponible y una rama larga y se reduce la terminal de 160 a 48 columnas
- **THEN** el botón sigue accesible a la derecha, con una forma compacta que permite consultar «Update and restart», sin solaparse con Base, su actualización, el navegador, Conexiones ni Ajustes
- **AND** al volver a 160 columnas se muestra el texto completo y al volver al español se recupera «Actualizar y reiniciar».

#### Scenario: Dos actualizaciones disponibles
- **WHEN** hay commits pendientes en la base y una versión nueva de Trama y se pulsa el control de actualización de la base
- **THEN** solo se ejecuta la acción Git y la oferta de Trama sigue disponible
- **AND** activar «Actualizar y reiniciar» no mueve la base ni modifica el proyecto.

#### Scenario: Activación repetida
- **WHEN** se pulsa «Actualizar y reiniciar» con el ratón o el teclado y se vuelve a intentar mientras se prepara la versión
- **THEN** la barra indica que la actualización está en curso y solo se inicia una instalación
- **AND** si la preparación falla, el botón vuelve a estar disponible para reintentar.

#### Scenario: Navegador y actualización en una barra estrecha
- **WHEN** hay una oferta, seis proyectos abiertos, una rama larga y una vista web local disponible y se pasa de 110 a 48 columnas
- **THEN** el navegador permanece en el extremo derecho y el actualizador a su izquierda, con controles distintos, enfocables y pulsables, sin ocultar Conexiones, Ajustes ni los controles de base
- **AND** abrir el navegador conserva la oferta y la selección sin descargar nada, y activar el actualizador no solicita abrir el navegador
- **AND** al desaparecer la oferta se libera su espacio sin dejar una zona pulsable invisible.
