# Design

## Context

`Trama.poll` prepara `self.listed` y en «Todas» desplaza al final los archivos de cambios cerrados mediante una ordenación estable. `render_specs` usa esa lista para las filas y el mapa. El estado de progreso que calcula `Trama.state` puede llevar indicadores temporales de actividad del agente.

`Branch.summary` comprueba la integración en `main` y la sincronización con el remoto de la rama. El proyecto admite otra referencia base mediante `base_ref`. El campo `Branch.base` guarda el commit de partida, que puede haber quedado atrás.

## Goals / Non-Goals

**Objetivos**

- Calcular la prioridad con los estados de progreso y los datos de Git ya comprobados en segundo plano.
- Aplicar un orden estable común a la lista y al mapa sin perder la selección.

**Fuera de alcance**

- Cambiar las etiquetas de Git, el ciclo de vida de OpenSpec, las acciones sobre solicitudes de integración o los filtros disponibles.
- Iniciar una consulta de red, una integración o una publicación al ordenar.

## Decisions

### Aplicar la prioridad al construir «Todas»

Usar el estado de progreso previo a la traducción y a los indicadores de actividad. «Pendiente» identifica el estado concreto de Trama. Tratar toda propuesta activa como pendiente mezclaría ese estado con «En curso» y «En revisión». Un cambio desarrollado corresponde a «Hecha» según el contrato de progreso.

Partir del orden actual de «Todas» y repartir las entradas en tres grupos estables según el delta. Concatenarlos en una sola lista evita alterar el catálogo compartido con otros filtros. Recuperar la selección por clave con el mecanismo de `specs.locate` y actualizar también el índice resaltado cuando la lista tenga el foco. Si no había selección válida, conservar la regla de seleccionar la primera entrada disponible.

### Comparar con la referencia que muestra el selector

Resolver una vez por actualización la referencia local o remota seleccionada, o el `HEAD` del proyecto cuando se siga la rama activa. Usar su revisión actual para evaluar la integración. Ni el commit inicial de la rama de trabajo ni una referencia fija a `main` permiten seguir un cambio de base.

Reutilizar la comprobación de ascendencia y, para una fusión con cambio de hash, exigir la revisión exacta y el commit de integración contenido en la base. Los cambios locales publicables posteriores siguen pendientes. Conservar por separado el indicador de integración en `main` que exige `publicacion-git`.

### Distinguir trabajo por subir de otras diferencias con el remoto

Exponer desde el cálculo de estado de la rama dos datos independientes, integración en la base y subida pendiente al destino GitHub identificado por Trama. Distinguir en ambos casos un resultado desconocido. Comparar etiquetas traducidas o inferir ambos datos del estado de una PR daría resultados incorrectos.

Cuentan los archivos publicables modificados, los commits locales por delante del remoto y una rama de trabajo aún sin publicar cuya ausencia se haya comprobado. Una rama solo atrasada carece de trabajo por subir. Si se desconoce alguna condición, la entrada queda en el grupo general hasta que se pueda verificar.

## Risks / Trade-offs

- Una consulta iniciada con otra base podría alterar el orden actual → asociar el resultado al proyecto, la base resuelta y el remoto, e invalidarlo al cambiar el contexto.
- Las comprobaciones de historial por fila podrían bloquear la interfaz → calcularlas en el trabajo de fondo de `branch_states` y usar los resultados disponibles durante el refresco.
- Una actualización puede mover la fila que se está leyendo → comprobar que el resaltado, el documento y la celda del mapa siguen identificando la misma entrada.
