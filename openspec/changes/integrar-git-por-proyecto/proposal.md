# Proposal

## Why

Quien trabaja con varias especificaciones necesita ver las ramas de todos sus proyectos y gestionarlas sin volver a localizar cada repositorio. Actividad y F8 siguen cubriendo el catálogo y las diferencias de una copia de trabajo. Kagi aporta un cliente Git gráfico completo con pestañas, grafo, worktrees y operaciones de escritura.

## What Changes

- Añadir Git junto al selector de rama base del escritorio Linux. Al pulsarlo se abre o enfoca Kagi con los repositorios abiertos en esa ventana de Trama y se selecciona el proyecto actual.
- Incluir una versión adaptada de Kagi como aplicación compañera nativa en un proceso independiente. Permitir volver al proyecto correspondiente en Trama sin perder el contexto de ninguna ventana.
- Sincronizar altas y bajas de proyectos, avisar de cambios Git y compartir idioma y apariencia en los controles de integración.
- Conservar la consulta local del historial y permitir operaciones explícitas desde Kagi sobre ramas y worktrees libres. Proteger los recursos ocupados por agentes y operaciones de Trama.
- Distribuir y restaurar ambos ejecutables juntos, sin depender de una instalación personal de Kagi.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `espacio-de-trabajo` define el paso entre ventanas, el conjunto de proyectos y la recuperación del contexto.
- `ramas-git` incorpora la exploración, la gestión de ramas, la protección de trabajo activo y la actualización de estado.
- `instalacion` incluye la copia privada de Kagi y su compatibilidad con Trama.

## Impact

Afecta al escritorio GPUI, a la coordinación local de operaciones Git, a la distribución Rust para Linux y al manual. Se mantiene una adaptación acotada de Kagi bajo licencia MIT. Se conservan el terminal independiente, F5, F8, Actividad, los flujos propios de base y publicación, la API de agentes y la persistencia de conversaciones. La integración no expone controles nuevos por red.
