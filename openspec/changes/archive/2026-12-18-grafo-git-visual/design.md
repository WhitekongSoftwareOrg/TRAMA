## Context

El lateral puede reducirse a 22 columnas. Las flechas numeradas actuales separan los datos de las relaciones que explican.

## Goals / Non-Goals

Seguir un historial local por su forma en terminal y consultar sus datos en una vista ampliada. Quedan fuera las operaciones de escritura y las peticiones de red.

## Decisions

Leer metadatos en el recorrido topológico, conservando el orden de los padres. Mantener el primer padre en su carril y abrir carriles laterales para los demás. Compartir un nodo por revisión y continuar las líneas al plegar etiquetas. Aprovechar la vista izquierda a ancho completo y restaurar el lector.

## Risks / Trade-offs

Limitar los tramos lineales antiguos para evitar materializar todo un repositorio grande. Ajustar la separación de carriles al ancho sin perder nombres.
