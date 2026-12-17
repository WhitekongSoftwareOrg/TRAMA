## ADDED Requirements

### Requirement: Compartir texto entre Trama y el escritorio

Trama debe (SHALL) copiar y pegar texto mediante el portapapeles del sistema cuando estén disponibles las herramientas de Wayland o X11.

#### Scenario: Selección en el documento
- **WHEN** la persona selecciona un fragmento de una especificación con el ratón y pulsa Ctrl+C
- **THEN** se copia solo el texto seleccionado.

#### Scenario: Texto enviado a la terminal
- **WHEN** se pulsa Ctrl+V con la terminal del agente enfocada
- **THEN** el texto se pega en la sesión de tmux correspondiente sin añadir una pulsación de Intro.

#### Scenario: Interrumpir una orden
- **WHEN** se pulsa Ctrl+C sin texto seleccionado en una terminal
- **THEN** el proceso de la sesión recibe la combinación de interrupción.

#### Scenario: Copia de un documento completo
- **WHEN** se pulsa Copiar en la barra del documento
- **THEN** el portapapeles recibe el Markdown de ese documento.
