# Diseño del borrado local

## Context

En `panel/specs.py`, `scan` enumera carpetas de cambios y busca recursivamente archivos vigentes. En ambos casos `Spec.path` apunta a una carpeta. El lector puede mostrar un documento distinto del que señala el cursor de la tabla.

## Goals / Non-Goals

Vincular la confirmación a una entrada concreta y proteger las demás. Quedan fuera la recuperación de archivos, la limpieza de ramas o sesiones y la modificación automática de propuestas dependientes.

## Decisions

- Construir el destino desde la entrada abierta, su tipo y la raíz de su copia. Usar la carpeta hija directa de `openspec/changes` salvo `archive` para un cambio y añadir `spec.md` a la ruta de una vigente. El documento visible por sí solo identificaría únicamente una parte del cambio. Borrar siempre la carpeta destruiría capacidades hijas.
- Reutilizar las comprobaciones de origen y permisos de `Spec.editable` y ampliarlas al árbol completo para cambios. Registrar identidad de la raíz y el destino, rutas relativas, tipos y huellas de contenido al preparar el diálogo. Comprobar de nuevo al confirmar, incluidos archivos ocultos. Rechazar enlaces y rutas fuera de la raíz. Usar operaciones relativas a directorios abiertos sin seguir enlaces para reducir el riesgo de sustitución.
- Consultar las ediciones, actividad y cierres de la misma copia y entrada en todas las pestañas. Serializar la confirmación con el cierre y bloquear activaciones repetidas. Mantener el botón separado del flujo de archivado para que el recuento de tareas sea irrelevante.
- Volver a consultar el catálogo en las vistas de la copia afectada. Conservar las selecciones que sigan existiendo y aplicar la paginación vigente. Si desaparece la entrada abierta, mostrar una fila válida o limpiar el lector. Quitar solo la fila en memoria dejaría desactualizados el buscador y el mapa.

## Risks / Trade-offs

- Pérdida de archivos sin seguimiento → Avisar del alcance irreversible y dar el foco a cancelar.
- Borrado parcial por error de E/S → Comprobar permisos antes de empezar, detenerse al primer fallo, identificar la ruta y refrescar desde disco. El borrado recursivo no es atómico.
- Deltas que aún mencionan una vigente retirada → Conservarlos intactos y mantener la validación y detección de conflictos del cierre posterior.
