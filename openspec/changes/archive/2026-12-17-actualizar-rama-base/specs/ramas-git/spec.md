## ADDED Requirements

### Requirement: Detectar novedades de la base

Trama debe (SHALL) comprobar en segundo plano la base elegida de cada proyecto abierto y mostrar los commits pendientes junto al selector.

#### Scenario: Proyecto abierto
- **WHEN** se abre una pestaña de proyecto editable con remoto o transcurre un minuto desde la última comprobación
- **THEN** se consulta la rama de origen sin mover la base ni modificar los archivos del proyecto.

#### Scenario: Cambiar de selección
- **WHEN** se cambia la base mientras hay una consulta en curso
- **THEN** el resultado anterior se descarta y se comprueba la nueva selección.

#### Scenario: Remoto inaccesible
- **WHEN** Git no puede consultar el origen
- **THEN** el control indica el problema y se puede seguir trabajando con la base local.

### Requirement: Actualizar únicamente la base elegida

Trama debe (SHALL) permitir actualizar la base del proyecto desde la barra superior mediante avance directo y conservar las ramas y los directorios de las especificaciones existentes.

#### Scenario: Base activa
- **WHEN** se pulsa actualizar con la base activa limpia y commits nuevos en su origen
- **THEN** se avanza la rama, se actualizan los archivos y el catálogo, y las nuevas ramas parten del nuevo commit.

#### Scenario: Otra rama local o referencia remota
- **WHEN** se actualiza una base local libre distinta de la activa o una base de seguimiento remoto
- **THEN** se avanza la referencia seleccionada sin cambiar el checkout ni sus archivos.

#### Scenario: Actualización insegura
- **WHEN** los historiales divergen, hay cambios pendientes en la copia que habría que modificar, la base está ocupada en otra copia o es una rama de especificación
- **THEN** se explica el impedimento y se conservan los commits y los archivos locales.
