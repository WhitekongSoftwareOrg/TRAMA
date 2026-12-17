# Proposal

## Why

Los cinco accesos del menú inferior se parecen entre sí y cuesta localizar una acción de un vistazo. Un icono estable por acción y una separación uniforme ayudarán a reconocerlas incluso cuando cambie el texto de F2.

## What Changes

- Añadir iconos distintos junto a los atajos y nombres de Leer especificación o Especificaciones, Sesiones, Progreso, Archivos y Servicios.
- Destacar las teclas de función y distinguir el foco, el paso del puntero y los paneles abiertos con los colores del tema.
- Mantener la barra en una fila, con etiquetas adaptadas al ancho y al idioma, sin perder accesos al reducir la ventana.
- Conservar el orden, la disponibilidad por vista y las acciones de teclado y ratón.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `espacio-de-trabajo` incorpora un requisito de presentación y uso de los accesos del menú inferior.

## Impact

El cambio se limita a la presentación de los botones de `#footer` en `panel/app.py` y `panel/style.tcss` y a sus pruebas de interfaz. Reutiliza las traducciones de `panel/language.py` y los estados de los paneles de `panel/workspace.py`. No requiere fuentes adicionales, dependencias nuevas ni cambios en los datos locales.
