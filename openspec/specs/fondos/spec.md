# Paisajes y renderizado de terminal

## Purpose

Mostrar el selector sobre escenas locales legibles tanto en terminales gráficas como de texto.

## Requirements

### Requirement: Rotar escenas locales

Trama debe (SHALL) alternar las escenas incluidas en el selector e identificar su procedencia.

#### Scenario: Cambio de paisaje en inicio
- **WHEN** transcurre un intervalo de diez segundos en la pantalla de inicio
- **THEN** se actualizan el fondo y el nombre de la escena junto al crédito.

### Requirement: Adaptar el renderizado

Trama debe (SHALL) usar gráficos compatibles o una representación en braille Unicode.

#### Scenario: Terminal de texto
- **WHEN** la terminal carece de SIXEL y del protocolo gráfico de Kitty
- **THEN** la escena se dibuja mediante caracteres de texto.

### Requirement: Conservar los controles

Trama debe (SHALL) mantener legibles y utilizables los controles sobre el fondo.

#### Scenario: Redimensionado durante la selección
- **WHEN** se redimensiona la ventana mientras están visibles los proyectos
- **THEN** el fondo se adapta sin tapar las zonas de interacción.
