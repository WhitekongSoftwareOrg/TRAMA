## MODIFIED Requirements

### Requirement: Resolver conflictos de una solicitud abierta

Trama debe (SHALL) ofrecer Comprobar conflictos en el detalle de una rama con PR abierta y simular la fusión de las revisiones publicadas únicamente a petición de la persona.

#### Scenario: Conflictos en una propuesta archivada
- **WHEN** se pulsa Comprobar conflictos en una propuesta archivada con PR
- **THEN** se muestran el origen, el destino y los archivos en conflicto sin editar archivos, cambiar el índice ni iniciar un agente
- **AND** la lista refleja el resultado de la comprobación.

#### Scenario: Inicio explícito de la resolución
- **WHEN** se elige abrir el agente desde un resultado con conflictos
- **THEN** el agente seleccionado recibe el contexto de la comparación en la copia de trabajo de la propuesta y se le pide esperar instrucciones antes de modificar o publicar.

#### Scenario: Cambio en el proveedor
- **WHEN** cambia alguna de las revisiones comparadas o el destino conocido
- **THEN** se descarta la indicación anterior y se puede repetir la comprobación.

#### Scenario: Destino sin confirmar
- **WHEN** la API del proveedor no está disponible
- **THEN** se indica que la comparación de Git usa un destino sin confirmar, el último conocido o main en su ausencia.

#### Scenario: Comprobación sin conflictos
- **WHEN** Git puede fusionar las revisiones sin conflictos
- **THEN** se muestra el resultado sin ofrecer iniciar la resolución.

#### Scenario: Fallo de Git
- **WHEN** Git no puede comparar las ramas publicadas
- **THEN** se comunica el error sin indicar que la fusión esté libre de conflictos.
