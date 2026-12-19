# Design

## Context

En `gpui_view/ribbon.rs`, `Mesh` calcula secciones del lazo y cierra la última con los extremos invertidos. El relleno de la mitad cercana oculta la cuadrícula lejana. Quitar el relleno sin resolver esa ocultación mezclaría los caracteres en el cruce. `Ribbon` ya conserva la geometría según el tamaño y solicita fotogramas mientras se dibuja Inicio.

## Goals / Non-Goals

**Goals**

Separar el cálculo de las posiciones del dibujo de texto para comprobar cada fotograma con un reloj controlado. Mantener el coste ligado al espacio visible.

**Non-Goals**

Quedan fuera la navegación, los estilos del panel, el motor de escenas de terminal y cualquier conversión de textos de la interfaz a ASCII.

## Decisions

1. **Usar la curva como guía invisible.** Muestrear las secciones a lo ancho y a lo largo según las métricas de una fuente monoespaciada local. Sustituir todas las llamadas de dibujo de trazados por texto de GPUI sin fondo ni ligaduras. Superponer texto al degradado dejaría una silueta visible entre signos.
2. **Desplazar motivos repetidos.** Asignar a las muestras secuencias breves distinguibles, por ejemplo `.:+*#`, y avanzar sus posiciones con la fase del reloj. Repetir un número entero de motivos por vuelta, con filas simétricas e inversión transversal al cruzar la unión. Así el patrón coincide al terminar el periodo. Cambiar signos al azar en posiciones fijas produciría parpadeo.
3. **Resolver la profundidad antes de pintar.** Reservar las celdas que cubre el tramo cercano, incluidos sus huecos, y descartar allí las muestras lejanas. Conservar como máximo un signo por celda. La reserva solo participa en el cálculo. Expresar volumen mediante la densidad de los signos y tonos azul hielo del texto.

## Risks / Trade-offs

- Saturación en los pliegues → ajustar el espaciado a las métricas de la fuente y comprobar el cruce en ambos tamaños.
- Coste de componer texto en cada fotograma → reutilizar glifos y secciones mientras se mantengan tamaño, escala y fuente. Mantener una sola entidad animada.
- Pérdida de contraste → comprobar los tonos extremos bajo el panel en cada tema con el umbral vigente de 4,5 a 1.
