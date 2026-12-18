# Diseño del margen de ramas

## Context

La migración activa a Rust reserva el árbol Git completo para la terminal. La lista de GPUI en `crates/trama/src/gpui_view.rs` recorre `c.page()` e identifica cada entrada mediante `c.visible[pos]`. La cabecera y los filtros se construyen en `gpui_view/catalog.rs`. El cambio de conexiones Tailscale no interviene en esta vista.

## Goals / Non-Goals

**Objetivos**

- Mantener una fila por entrada, incluso antes de crear una rama o en un proyecto sin Git.
- Mostrar la relación con la base y, cuando se conozca, con la especificación de origen en un margen de ancho acotado.

**Fuera de alcance**

- Vista alternativa, historial cronológico, cambios de orden, creación de ramas, acciones nuevas, terminal y clientes remotos.

## Decisions

1. **Partir de la lista.** Recorrer las posiciones de la página en el orden recibido y consultar la asociación opcional por proyecto y clave de entrada. Construir la lista desde las ramas excluiría las especificaciones sin rama. Mantener la fila aunque falte la asociación, sin deducirla del título. Usar las identidades de `branches.rs` y `workspace.rs`, que distinguen copias y propuestas archivadas. La ausencia de `GitInfo` por sí sola no prueba que falte la asociación.

2. **Separar origen e integración.** Tomar la referencia de origen registrada y verificar el vínculo antes de unir dos ramas. Dos ramas con un antepasado común no prueban una derivación directa. Para el cierre comparar con la revisión de la base elegida. En `status.rs`, el destino de una solicitud puede sustituir a la base en `GitInfo.target`. Reutilizar la comparación solo si corresponde a la misma base y revisión. En otro caso resolverla en el refresco de fondo con información local y evidencia de integración disponible, incluida una fusión confirmada de la revisión exacta. El trabajo local posterior deja el ramal abierto. Descartar respuestas de otro proyecto, rama, revisión o base. Evitar llamadas Git durante el pintado.

3. **Dibujar por tramos.** Reservar el borde izquierdo dentro del área pulsable de la fila. Alinear el nodo con el título y prolongar el tronco hasta los bordes reales de cada fila, incluidos los espacios entre filas. Una curva lateral termina en un extremo libre si queda trabajo y vuelve al tronco si está integrado. Usar una interrogación para la integración desconocida y un guion aislado para las entradas sin rama. Si todas carecen de rama, omitir el tronco. Incluir el significado en la descripción accesible de la fila en español e inglés.

4. **Resolver las derivaciones después de paginar.** Trazar en un carril secundario el intervalo entre origen e hija, con la bifurcación en el origen aunque aparezca debajo. Reutilizar carriles entre intervalos disjuntos. Si el origen queda oculto, marcar la continuación en el borde del ramal. Si faltan pruebas, dejar el inicio desconectado. En cruces densos priorizar la legibilidad del texto y del estado, indicando la referencia de origen en la descripción accesible.

## Risks / Trade-offs

- **Orden preexistente.** El contrato de Todas prioriza también las hechas sin integrar y pendientes de subir. En Rust, `Catalog::search` solo adelanta las pendientes dentro de cada grupo de búsqueda. Verificar la igualdad de secuencias antes y después del dibujo y registrar por separado esta discrepancia. Corregirla aquí cambiaría el orden observado.
- **Migración simultánea.** El delta añade requisitos propios de la lista sin modificar los requisitos del árbol que toca la migración. Evitar añadir un selector de vistas.
- **Espacio reducido.** Ajustar el ancho del dibujo y comprobar títulos multilínea, selección y desplazamiento. Los trazos comparten el evento de la fila.

## Migration Plan

El dibujo se deriva en memoria de cada actualización del catálogo. Se puede retirar el margen y su cálculo sin migrar datos ni tocar las referencias Git.
