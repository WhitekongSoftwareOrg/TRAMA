# Paisajes y renderizado de terminal

## Purpose

Mostrar el selector sobre escenas locales legibles tanto en terminales gráficas como de texto.

## Requirements

### Requirement: Rotar escenas locales

En el modo terminal, Trama debe (SHALL) alternar las escenas incluidas en el selector e identificar su procedencia. En Inicio de escritorio debe sustituir esa rotación por una única banda de Möbius animada.

#### Scenario: Cambio de paisaje en inicio
- **WHEN** transcurre un intervalo de diez segundos en la pantalla de inicio del modo terminal
- **THEN** se actualizan el fondo y el nombre de la escena junto al crédito.

#### Scenario: Inicio de escritorio sin carrusel
- **WHEN** se mantiene abierto Inicio de escritorio durante más de veinte segundos sin conexión
- **THEN** permanece la misma banda en movimiento y no aparecen paisajes, nombres ni créditos de escenas anteriores.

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

### Requirement: Animar la banda de Möbius en escritorio

Trama debe (SHALL) generar localmente una cinta cerrada con media torsión, tonos azul hielo y una trama visible en movimiento continuo formada exclusivamente por caracteres ASCII imprimibles (U+0020 a U+007E) que se desplazan por la cinta. Solo esos caracteres pueden dibujar la superficie, los bordes y el cruce. El fondo debe ocupar toda la superficie de Inicio de escritorio detrás del panel y repetir el movimiento indefinidamente sin cortes.

#### Scenario: Cruce entre ciclos
- **WHEN** se observan dos ciclos completos mientras se escribe en los buscadores y se desplazan las listas
- **THEN** la trama sigue avanzando sobre la cinta sin pausas, saltos de posición ni fotogramas vacíos al cerrar cada ciclo
- **AND** la selección, el foco y el desplazamiento solo cambian por las acciones de la persona.

#### Scenario: Salir y regresar
- **WHEN** se abre un proyecto y después se vuelve a Inicio con F1
- **THEN** la banda queda fuera del proyecto y reaparece animada detrás del panel al volver, también en una ventana estrecha.

#### Scenario: Cinta íntegramente ASCII
- **WHEN** se inspeccionan los fotogramas de la banda durante un ciclo a 1280 × 800 y a 640 × 480
- **THEN** cada signo visible pertenece al intervalo U+0021 a U+007E y los espacios dejan ver el fondo
- **AND** al omitir los caracteres desaparece toda la cinta, sin polígonos, rellenos, degradados, líneas, imágenes ni sombras residuales.

#### Scenario: Desplazamiento de los caracteres
- **WHEN** se sigue una secuencia reconocible de signos en un tramo visible de la cinta en varios fotogramas consecutivos
- **THEN** la secuencia avanza por la curva con sus signos en el mismo orden y se distingue la media torsión
- **AND** el movimiento continúa al atravesar la unión sin que se superpongan las dos ramas en una misma posición de texto.

### Requirement: Mantener legible el panel translúcido de escritorio

Trama debe (SHALL) dejar percibir el movimiento a través del fondo del panel, manteniendo opacos los textos y controles y un contraste mínimo de 4,5 a 1 entre texto normal y fondo compuesto en todos los temas.

#### Scenario: Paso de luces y sombras
- **WHEN** las zonas más claras y oscuras de la cinta pasan por detrás del panel durante un ciclo en cada tema
- **THEN** se aprecia el cambio de fondo en los espacios libres del panel y los nombres, rutas y consultas conservan el contraste mínimo
- **AND** se distinguen el foco y la fila seleccionada y un clic en ella activa solo esa fila.
