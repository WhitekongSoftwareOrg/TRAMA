# Spec Delta

## MODIFIED Requirements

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
