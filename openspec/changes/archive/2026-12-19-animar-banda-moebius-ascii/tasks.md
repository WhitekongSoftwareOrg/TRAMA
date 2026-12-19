# Tasks

## 1. Composición de la banda

- [x] 1.1 Generar en `ribbon.rs` las posiciones y los signos de cada fase. Ampliar `continuous_loop` con reloj controlado para comprobar inversión transversal, avance ordenado de un motivo a un cuarto y medio periodo, continuidad a ambos lados de la unión e igualdad al completar el periodo. Ejecutar `cargo test -p trama continuous_loop`.
- [x] 1.2 Resolver la profundidad por celda. Probar 60 fases equidistantes del ciclo a 1280 × 800 y 640 × 480 y verificar que cada fotograma contiene signos visibles, solo usa U+0020 a U+007E y no duplica celdas ni deja pasar signos lejanos en el cruce.

## 2. Dibujo en Inicio de escritorio

- [x] 2.1 Sustituir relleno, cuadrícula y bordes por texto monoespaciado azul hielo en GPUI. Reutilizar glifos y adaptar la distribución al redimensionar. En una prueba de dibujo, omitir las operaciones de texto y comparar con el fondo sin banda. Ambas imágenes deben coincidir en los dos tamaños.
- [x] 2.2 Comprobar los tonos de los caracteres y el fondo entre ellos bajo el panel en todos los temas con `cargo test -p trama contrast_in_all_themes`. Verificar contraste mínimo de 4,5 a 1 y movimiento perceptible en los huecos del panel.
- [x] 2.3 Actualizar la sección de fondos de `docs/manual.md`. Comprobar que describe el movimiento de los caracteres en escritorio y conserva la rotación de paisajes cada diez segundos en terminal.

## 3. Verificación integrada

- [x] 3.1 Con perfil temporal, carpeta Lumbre y sesiones ficticias, observar Inicio sin red durante dos ciclos completos y más de veinte segundos. Escribir en ambos buscadores, desplazar las listas y estrechar la ventana. Verificar que la cinta sigue animada sin cortes ni paisajes y que el fondo no altera foco, selección, clics ni desplazamiento.
- [x] 3.2 Abrir Lumbre y volver con F1 a 640 × 480. Verificar que cesan los repintados de la banda dentro del proyecto y se reanuda una sola animación al volver. Ejecutar `cargo test -p trama` con datos aislados y `openspec validate animar-banda-moebius-ascii --strict`.
