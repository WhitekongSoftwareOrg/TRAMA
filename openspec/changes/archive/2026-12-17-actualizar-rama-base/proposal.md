# Actualizar la rama base de cada proyecto

## Why

Tras integrar una propuesta en el servidor, las especificaciones siguientes pueden partir de una base local desactualizada. Cada trabajo tiene su propia rama y actualizar la que está seleccionada en el catálogo puede alterar un desarrollo en curso.

## What Changes

- Añadir junto a **⑂ Base** un botón que indique las novedades disponibles y permita incorporarlas al proyecto.
- Consultar el remoto al abrir el proyecto, al cambiar de base y cada minuto mientras su pestaña siga abierta.
- Avanzar solo la base elegida cuando sea seguro. Conservar las ramas de especificación y sus copias de trabajo.

## Capabilities

### Modified Capabilities

- `ramas-git` — Detección de novedades y actualización explícita de la referencia de partida.

## Impact

Afecta a la barra superior, las operaciones de Git, el catálogo leído desde la carpeta del proyecto y las pruebas de aislamiento. Se reutiliza la selección persistente de base.
