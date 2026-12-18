## MODIFIED Requirements

### Requirement: Actualizar únicamente la base elegida

Trama debe (SHALL) permitir actualizar la base del proyecto desde Actividad en GPUI y desde la barra superior en terminal mediante avance directo y conservar las ramas y los directorios de las especificaciones existentes.

#### Scenario: Base activa
- **WHEN** se pulsa actualizar con la base activa limpia y commits nuevos en su origen
- **THEN** se avanza la rama, se actualizan los archivos y el catálogo, y las nuevas ramas parten del nuevo commit.

#### Scenario: Otra rama local o referencia remota
- **WHEN** se actualiza una base local libre distinta de la activa o una base de seguimiento remoto
- **THEN** se avanza la referencia seleccionada sin cambiar el checkout ni sus archivos.

#### Scenario: Actualización insegura
- **WHEN** los historiales divergen, hay cambios pendientes en la copia que habría que modificar, la base está ocupada en otra copia o es una rama de especificación
- **THEN** se explica el impedimento y se conservan los commits y los archivos locales.

#### Scenario: Actualización de la especificación
- **WHEN** se pulsa Actualizar Git en una especificación con rama registrada
- **THEN** solo se admite el avance directo seguro desde el remoto de esa rama y se conserva la base
- **AND** se informa si no hay remoto, la copia cambió, hay trabajo pendiente o las ramas divergen.
