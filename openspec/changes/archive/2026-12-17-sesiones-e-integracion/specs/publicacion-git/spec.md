## ADDED Requirements

### Requirement: Mostrar la integración en main

Trama debe (SHALL) distinguir en la lista de especificaciones la sincronización de la rama, la integración en main y el estado de la solicitud.

#### Scenario: Rama publicada y pendiente
- **WHEN** los commits de una rama están publicados pero aún no están en main
- **THEN** se indica que la rama está sincronizada y fuera de main.

#### Scenario: Fusión con cambio de hash
- **WHEN** main contiene el commit de integración de la revisión enviada
- **THEN** la revisión se muestra integrada y los cambios locales posteriores quedan pendientes.

#### Scenario: Datos incompletos
- **WHEN** no se puede comprobar el historial de main
- **THEN** Trama indica que no se ha verificado la integración.

### Requirement: Resolver conflictos de una solicitud abierta

Trama debe (SHALL) señalar los conflictos confirmados por el proveedor y permitir iniciar su resolución en la copia de trabajo de la propia solicitud.

#### Scenario: Conflictos en una propuesta archivada
- **WHEN** una solicitud abierta tiene conflictos confirmados
- **THEN** la lista muestra el número y la alerta y el detalle ofrece Resolver conflictos en lugar de Desarrollar, incluso si la propuesta ya se archivó.

#### Scenario: Inicio explícito de la resolución
- **WHEN** se pulsa Resolver conflictos y se confirma que la PR y su rama siguen sincronizadas y en conflicto
- **THEN** el agente recibe instrucciones para integrar el destino en el origen, resolver, probar, hacer commit y subir a la misma rama sin forzar ni crear otra PR.

#### Scenario: Cambio en el proveedor
- **WHEN** la solicitud ya no está en conflicto o ha cambiado el destino al pulsar el botón
- **THEN** no se inicia una resolución con datos obsoletos.
