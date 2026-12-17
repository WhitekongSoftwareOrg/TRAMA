# Actualización automática de Trama

## Why

Hoy, actualizar Trama exige volver al clon, ejecutar el instalador y abrir de nuevo la aplicación. La copia instalada debe detectar las novedades sin retrasar el arranque y dejar que la persona elija cuándo interrumpir su trabajo.

## What Changes

- Crear y publicar una primera versión estable de Trama en GitHub Releases como referencia para las siguientes entregas.
- Consultar las versiones en segundo plano cinco segundos después de que la interfaz esté lista. Ofrecer la versión estable más alta que aumente el componente mayor o menor respecto de la instalada. Omitir los cambios exclusivos de parche.
- Mostrar «Actualizar y reiniciar» en la esquina superior derecha mientras haya una actualización disponible. Al pulsarlo, descargar, verificar e instalar la versión ofrecida y reiniciar Trama una sola vez.
- Mantener la versión anterior utilizable ante errores, proteger los datos locales y conservar las sesiones de tmux. Mantener el procedimiento manual para instalaciones anteriores al actualizador y para quienes ejecutan desde un clon.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `instalacion` — Publicar la versión inicial, detectar entregas compatibles con la política de versiones y actualizar la instalación de usuario con recuperación ante fallos.
- `espacio-de-trabajo` — Ofrecer la acción global de actualización en la barra superior sin interferir con los controles de cada proyecto.

## Impact

Afecta a la distribución de `WhitekongSoftwareOrg/TRAMA`, al instalador de usuario, al lanzador, al ciclo de vida de Textual, a las traducciones, a las pruebas y al README. La consulta de versiones es independiente de los remotos Git de los proyectos. El cambio añade requisitos a las dos capacidades existentes y conserva el comportamiento de Conexiones previsto en `conexiones-remotas-tailscale`.
