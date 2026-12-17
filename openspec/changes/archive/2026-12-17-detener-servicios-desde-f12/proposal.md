# Liberar puertos y detener contenedores desde Servicios

## Why

F12 permite identificar qué ocupa un puerto y qué contenedores están activos. Para liberar el puerto o detener un contenedor hay que salir del panel y volver a identificar el recurso en una terminal, con el riesgo de actuar sobre otro servicio.

## What Changes

- Añadir «Liberar puerto» y «Detener contenedor» en las filas de Servicios, con acceso por teclado y ratón.
- Pedir confirmación con el proceso o contenedor afectado y sus demás puertos conocidos. Si el puerto está publicado por Docker, ofrecer detener el contenedor responsable.
- Comprobar la identidad antes de actuar, impedir cierres ambiguos y mantener visibles los recursos que solo se puedan consultar.
- Actualizar los listados tras cada intento, conservar el filtro y comunicar el resultado en español o inglés.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `servicios` — Añadir la detención individual y verificada de procesos en escucha y contenedores activos al panel F12. Se conservan los requisitos de consulta, filtrado e independencia de las dos fuentes.

## Impact

Afecta a la lectura y presentación de servicios en `panel/services.py`, su integración con Textual, los estilos, las traducciones, las pruebas y la ayuda del README. Se utilizarán las funciones de Linux y la CLI opcional de Docker con los permisos actuales. Quedan fuera el cierre en bloque, los cambios de cortafuegos y las órdenes de borrado de recursos Docker.
