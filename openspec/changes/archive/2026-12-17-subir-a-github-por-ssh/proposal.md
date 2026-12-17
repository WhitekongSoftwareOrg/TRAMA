# Subir a GitHub por SSH

## Why

Git puede leer un proyecto público por HTTPS y pedir credenciales al publicar. Trama ejecuta Git sin interacción y el mensaje de la terminal no indica cómo aprovechar una clave SSH ya autorizada.

## What Changes

- Explicar cómo corregir la falta de credenciales HTTPS en GitHub.
- Ofrecer una opción reversible en los ajustes de Git para publicar por SSH en el mismo repositorio tras simular una subida.

## Capabilities

### Modified Capabilities

- `ramas-git` — Configurar el acceso de escritura sin cambiar el protocolo de descarga.

## Impact

El ajuste modifica el destino de subida local. La sesión de la CLI para crear solicitudes sigue siendo independiente.
