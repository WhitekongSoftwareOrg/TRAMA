# Design

## Context

`Trama.render_specs` en `panel/app.py` construye una opción de varias líneas por elemento de `self.listed`. El mapa usa esos mismos índices. El cursor de `OptionList` puede desplazarse antes de que Intro cambie el documento abierto. La animación actual localiza el indicador a partir de la longitud del título.

El panel izquierdo mide inicialmente 28 columnas y `resize_columns` permite reducirlo a 22 o ampliarlo. Márgenes y barra de desplazamiento consumen parte de ese ancho. La captura `docs/especificacion.png` muestra el caso de «plano-de-sala» vigente y archivada en filas contiguas.

## Goals / Non-Goals

**Goals**

- Hacer reconocible el comienzo de cada entrada incluso en el ancho habitual, con un ritmo regular entre títulos, estados y datos secundarios.
- Permitir comparar progreso y localizar avisos sin abrir documentos. Mantener una sola parada de teclado por entrada.

**Non-Goals**

- Cambiar los filtros, el orden, la distribución de paneles o las acciones al activar una especificación.
- Rediseñar la lista de proyectos, el historial, el mapa o el panel de progreso. Añadir preferencias o consultas de red.

## Decisions

### Mantener una fila lógica por especificación

Conservar `#specs` como lista de selección de Textual. Separar la composición de la fila de la obtención de sus datos. Dar a la cabecera su propio espacio fuera de las opciones y sustituir la línea vacía entre entradas por un trazo horizontal tenue. Un marco por entrada gastaría dos líneas y repetiría bordes. Una tabla con navegación por celdas añadiría paradas y exigiría reconciliar la selección con el mapa.

### Diseñar primero la vista lateral

Boceto compacto con la primera entrada abierta y el cursor en la segunda. El título irá en negrita. El recuento se alineará al margen derecho del estado. Los datos de Git usarán menos contraste que el título, salvo las alertas.

```text
▌ reservar-butacas
  ⠋ Trabajando      3/5
  ⑂ Sincronizada
  · Fuera de main
  PR #8 ⚠ Conflictos
───────────────────────
› plano-de-sala
  ▪ Vigente
  ⑂ Sin rama propia
───────────────────────
  plano-de-sala
  ✓ Hecha           5/5
  ⑂ Sin rama propia
```

Boceto amplio con las mismas entradas. La barra de cinco segmentos permite comparar el avance. La fracción da el valor exacto. Sin tareas, la celda queda vacía.

```text
  Especificación       Estado            Tareas       Git
──────────────────────────────────────────────────────────────────────
▌ reservar-butacas     ⠋ Trabajando      ▰▰▰▱▱ 3/5    ⑂ Sincronizada
                                                      · Fuera de main
                                                      PR #8 ⚠ Conflictos
──────────────────────────────────────────────────────────────────────
› plano-de-sala        ▪ Vigente                      ⑂ Sin rama propia
──────────────────────────────────────────────────────────────────────
  plano-de-sala        ✓ Hecha           ▰▰▰▰▰ 5/5    ⑂ Sin rama propia
```

Los glifos son ilustrativos. Usar caracteres de una celda compatibles con fuentes monoespaciadas habituales. Reservar la barra completa para un recuento completo. El texto de estado seguirá distinguiendo revisión y archivo.

### Ajustar al ancho útil de la lista

Usar la misma plantilla para todas las entradas. Con 76 celdas útiles o más, distribuir título, estado, tareas y Git en columnas, con el espacio sobrante para el título. Por debajo, apilar como en el boceto compacto. Medir en celdas de terminal con Rich, descontando márgenes y barra de desplazamiento. Un umbral basado en la ventana fallaría al arrastrar el separador.

Ajustar el título a tantas líneas como precise, conservando el sufijo que diferencia nombres similares. Si estado y fracción no caben juntos, pasar la fracción completa a la línea siguiente. Permitir que los datos de Git continúen dentro de la fila, manteniendo juntos el número de solicitud y su alerta siempre que quepan. Usar las etiquetas localizadas de Trama, `git_label` e `integration_label` como fuentes de texto y significado.

### Distinguir la lectura de la navegación

Marcar la entrada abierta por su clave con una franja de acento y dar al cursor con foco un indicador de forma distinta y un fondo a lo ancho de la fila. Reservar sitio para ambas marcas cuando coincidan. Aplicar al puntero un fondo más tenue que respete las marcas. Usar la paleta activa y limitar los estilos a `#specs`. Un único fondo de selección pierde la referencia al documento abierto al mover el cursor.

## Risks / Trade-offs

- **Filas altas o desplazadas al refrescar** → Recalcular la composición al cambiar el ancho útil o los datos. Mantener el cursor por clave si sigue en el filtro y conservarlo visible al navegar. Evitar reconstruir toda la lista en cada fotograma.
- **Animación sobre otro campo** → Registrar la posición del indicador al componer la fila y renovarla al redistribuirla. La longitud del título ya no predice esa posición.
- **Clics desplazados por las alturas variables** → Comprobar la posición real de las filas renderizadas en las pruebas, especialmente en `tests/test_activity.py`. Cabecera y separadores carecen de índice propio.
