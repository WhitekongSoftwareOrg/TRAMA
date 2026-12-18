# Design

## Context

En `crates/trama/src/gpui_view.rs`, `home` separa hasta doce proyectos y seis sesiones de la lista de carpetas. El modo compacto oculta la columna y la franja de paisaje. `gpui_view/preferences.rs` cambia la imagen cada diez segundos. `folders.rs` ya excluye archivos y `sessions/recent.rs` proporciona búsqueda y recuperación. El README identifica GPUI como interfaz predeterminada.

## Goals / Non-Goals

**Goals**

Separar el repintado de la banda del estado de los dos buscadores y mantener las acciones globales disponibles incluso con poco espacio.

**Non-Goals**

Quedan fuera la retirada de la terminal, GTK de referencia, el árbol de archivos y la eliminación de recursos compartidos de `scenes.rs` y `build.rs`. El adjunto solo orienta la forma, la cuadrícula, los bordes discontinuos y el color.

## Decisions

1. **Composición.** Colocar el fondo decorativo sin foco ni eventos detrás de toda la vista de Inicio. Centrar el panel en el espacio útil entre barras. Un diálogo modal bloquearía la navegación global. Disponer recientes y selector arriba, con Clonar junto al selector, y sesiones debajo. En modo compacto apilar los bloques con desplazamiento y llevar el control enfocado a la vista. Mantener la ayuda y el crédito de Inicio independientes de los rótulos de paisaje.
2. **Entrada.** Conservar `Folders`, sus rutas pegadas y las acciones de abrir, entrar y subir. Separar el campo inferior y su selección del estado de `Dialog::Sessions`, que se reinicia al abrir F3. Reutilizar `History::rows` y `History::open` con los datos locales ya cargados. Aplicar el límite de seis solo con consulta vacía. Enviar flechas e Intro al bloque enfocado, comprobar la identidad de la fila tras una actualización asíncrona y devolver el foco al cerrar Clonar o F3. Compartir el flujo de reanudación evita duplicar procesos.
3. **Movimiento.** Proyectar una malla paramétrica con media vuelta de la sección transversal por vuelta del anillo. Unir los extremos invirtiendo el ancho y resolver la profundidad en el cruce. Desplazar una cuadrícula simétrica y los trazos del borde con una fase periódica de reloj monotónico. Ajustar la escala al área visible y dejar arcos visibles alrededor del panel. Una imagen plana giratoria perdería el recorrido por la torsión.
4. **Coste y contraste.** Sustituir en GPUI el temporizador de paisajes por solicitudes de fotograma solo mientras Inicio esté visible. Reutilizar geometría hasta el siguiente cambio de tamaño, sin recargar listas ni acumular imágenes. Aplicar transparencia solo al relleno del panel. Elegir su opacidad por tema midiendo la luminancia relativa del texto frente a los extremos claros y oscuros ya compuestos. Reducir la opacidad del contenedor completo atenuaría también las letras.

## Risks / Trade-offs

- [Diferencia con la migración Rust] → La tarea 3.4 de `migrar-trama-a-escritorio-rust` comprobaba rotación. Para GPUI la sustituye el escenario de dos ciclos. Se conserva el escenario de diez segundos para terminal. La búsqueda integrada amplía el acceso de escritorio a la operación existente de F3. Registrar esta diferencia al revisar la paridad.
- [Interferencia con barras] → Reservar la zona global para avisos y para los accesos de `conexiones-remotas-tailscale` y `actualizacion-automatica-trama`. Los dos cambios activos de catálogo afectan al proyecto abierto.
- [Pérdida de fluidez] → Medir durante escritura y redimensionado. Reducir la densidad de la malla si hace falta y calcular la fase por tiempo transcurrido para evitar saltos al reiniciar el ciclo.

## Migration Plan

Entregar la vista con sus pruebas y actualizar la sección de fondos del manual distinguiendo interfaces. Para revertir, recuperar la composición y el temporizador GPUI anteriores. Los datos locales y los recursos de terminal permanecen intactos.
