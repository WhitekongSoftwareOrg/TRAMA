# Proposal

## Why

En Inicio de escritorio, la banda de Möbius se reconoce por una superficie rellena, una cuadrícula y bordes discontinuos. Para convertirla en arte ASCII, los propios caracteres en movimiento deben formar toda la figura, incluidos el contorno y el cruce.

## What Changes

- Sustituir todas las capas visibles de la cinta por caracteres ASCII imprimibles que avanzan por su superficie. Los huecos dejan ver el fondo.
- Conservar la media torsión, los tonos azul hielo, la animación local continua y la legibilidad del panel.
- Mantener intactos los controles de proyectos y sesiones, los textos traducidos y los paisajes del modo terminal.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `fondos` exige que la banda animada de Inicio de escritorio esté formada exclusivamente por texto ASCII.

## Impact

El cambio afecta al dibujo y a las pruebas de `crates/trama/src/gpui_view/ribbon.rs`, a la comprobación de contraste en `home.rs` y a la descripción del fondo en el manual. Se reutiliza GPUI sin añadir dependencias, recursos externos ni ajustes.
