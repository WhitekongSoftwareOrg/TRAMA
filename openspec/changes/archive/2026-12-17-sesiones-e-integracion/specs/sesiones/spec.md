## ADDED Requirements

### Requirement: Cerrar y restaurar pestañas libres

Trama debe (SHALL) terminar solo la sesión de tmux de la pestaña libre cerrada explícitamente y mantener el acceso a su historial nativo.

#### Scenario: Cierre de una pestaña libre
- **WHEN** la persona cierra una pestaña libre con el ratón o con Ctrl+W
- **THEN** termina su sesión, las demás permanecen activas y la pestaña cerrada no reaparece al reiniciar
- **AND** la conversación guardada por el agente se puede buscar y reanudar desde F3.

#### Scenario: Salida con pestañas abiertas
- **WHEN** se sale de Trama sin cerrar una pestaña libre y la sesión de tmux sigue activa
- **THEN** la pestaña vuelve a abrirse al arrancar.

#### Scenario: Actualización desde una versión sin registro de pestañas
- **WHEN** existe una sesión libre anterior sin registro de pestaña abierta
- **THEN** está disponible desde F3 sin restaurarse automáticamente.
