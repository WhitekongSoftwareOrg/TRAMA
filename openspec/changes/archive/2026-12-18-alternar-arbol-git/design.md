# Diseño del árbol Git

## Context

El lateral izquierdo de panel/app.py contiene los filtros, el buscador y la lista paginada. El estado del catálogo distingue la integración en la base elegida del indicador de main. En panel/repository.py, integrated_into ya contempla cambios locales y fusiones que cambian el hash.

## Goals / Non-Goals

El árbol permitirá comparar ramas y reconocer su relación con el catálogo sin abandonar el documento. Quedan fuera las operaciones de escritura, la enumeración de ramas exclusivamente remotas ajenas a la base, la descarga de historial y la reconstrucción de ramas eliminadas.

## Decisions

1. **Un botón estable en el lateral.** Mantener montada la lista oculta y excluir sus controles y mapa del foco mientras se consulta el árbol. Una pestaña de filtro mezclaría la búsqueda con el alcance del árbol. Guardar el modo por pestaña en memoria y recuperar cursor y selección por identidad, aplicando las reglas actuales si cambian los resultados.
2. **Grafo resumido del historial local.** Resolver la base configurada (local, seguimiento remoto disponible o HEAD), enumerar las referencias locales y recorrer sus padres en orden topológico. Conservar puntas, bifurcaciones y uniones, comprimiendo tramos lineales. Agrupar etiquetas que comparten commit sin perder ramas. Separar componentes desconectados. Agrupar solo por estado ocultaría el origen común. Usar los vínculos del catálogo completo y su identidad de origen para evitar coincidencias por título.
3. **Separar el dibujo de la verificación.** Reutilizar la comparación de la base del catálogo para las ramas gestionadas y comparar las demás por ascendencia de su punta local. Una integración confirmada mediante squash lleva etiqueta sin dibujar un padre ficticio. Una rama con trabajo local posterior conserva la conexión histórica y muestra el trabajo pendiente. Usar «Sin verificar» ante evidencia insuficiente. Fijar main como destino ignoraría la elección del proyecto.
4. **Lectura en segundo plano.** Asociar cada consulta al proyecto, base resuelta y generación de refresco. Descartar respuestas obsoletas y permitir volver durante la carga. Consultar objetos locales sin descarga implícita y aprovechar las revisiones confirmadas disponibles. Consultar al proveedor en cada apertura introduciría dependencia de red.

## Risks / Trade-offs

- Historial extenso → procesar por bloques fuera del hilo de interfaz y cancelar recorridos sustituidos.
- Muchas líneas paralelas → sustituir conexiones anchas por referencias numeradas a nodos visibles y ajustar las etiquetas en varias líneas.
- Clones parciales → conservar ramas identificables y marcar las comparaciones afectadas como inciertas.

## Migration Plan

El cambio no requiere migrar datos. Se podrá retirar el botón y la vista junto con su estado temporal sin tocar repositorios ni preferencias guardadas.
