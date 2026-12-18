# Actualización automática de Trama

## Why

Las instalaciones de la serie 0.2.x requieren una actualización manual y reciben funcionalidades incluso en versiones de parche. Trama debe avisar de cualquier versión estable superior y permitir elegir cuándo reiniciar sin perder trabajo.

## What Changes

- Preparar la distribución de `0.3.0` como primera versión prevista con actualizador. Documentar la instalación manual inicial desde un paquete o un clon para las copias anteriores.
- Comprobar GitHub Releases una vez, cinco segundos después de que la interfaz esté lista. Ofrecer la versión estable válida más alta, incluidos los parches.
- Mostrar «Actualizar y reiniciar» junto al acceso al navegador. Descargar e instalar solo al activar la acción y reiniciar una vez.
- Mantener las sesiones, los borradores y las tareas programadas durante el cambio de versión y recuperar la versión previa si falla el arranque.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `instalacion` — Distribuir el paquete completo, migrar instalaciones anteriores, seleccionar versiones y controlar el reinicio y la recuperación.
- `espacio-de-trabajo` — Ofrecer la actualización junto al navegador, Conexiones y los controles Git en los anchos admitidos.

## Impact

Afecta al empaquetado para GitHub Releases de `WhitekongSoftwareOrg/TRAMA`, al instalador, al lanzador, a la interfaz, a las traducciones, al README y a las pruebas. El reinicio debe respetar los contratos de las sesiones, el planificador, los agentes, la vista web y el cambio activo `conexiones-remotas-tailscale`. Los dos deltas añaden únicamente el comportamiento del actualizador.
