## Context

Una entrada puede proceder de la carpeta principal o de una copia de trabajo administrada. Varias propuestas nuevas en una copia impiden atribuir una carpeta concreta a su borrador.

## Goals / Non-Goals

Identificar el objeto abierto, conservar el desarrollo y publicar únicamente el borrado confirmado. Quedan fuera el archivo de cambios, la integración del código y la limpieza de copias de trabajo.

## Decisions

1. Vincular el aviso a la ruta, contenido, rama, referencias, remoto y asociación local. Revalidar al confirmar. Para un borrador con varias candidatas, mostrar el alcance limitado a su registro y rama y preservar todas las carpetas.
2. Preparar el commit con un índice temporal basado en main. Exigir que la referencia remota coincida con el padre revisado. Agrupar la publicación y la eliminación de la rama remota en un envío atómico.
3. Tras el envío, avanzar main por avance rápido. Desvincular HEAD en la copia administrada sin sustituir sus archivos y eliminar la referencia local por su identificador esperado. Conservar historial y sesiones.

## Risks / Trade-offs

Git remoto y SQLite no comparten una transacción. Si el envío se rechaza se conserva el estado local. Si el envío termina pero falla la actualización local, revisar el remoto y sincronizar antes de reintentar. Las copias desvinculadas siguen ocupando espacio.
