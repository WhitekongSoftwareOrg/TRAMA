## MODIFIED Requirements

### Requirement: Reutilizar solicitudes

Trama debe (SHALL) buscar solicitudes de la rama de origen en el mismo repositorio de GitHub.com o GitLab.com, sin limitar la búsqueda al destino ni al estado de la solicitud. Debe recordar los enlaces confirmados al reiniciar.

#### Scenario: Solicitud ya abierta
- **WHEN** GitHub o GitLab ya tiene una solicitud abierta equivalente
- **THEN** se ofrece el enlace existente sin crear otra solicitud.

#### Scenario: Solicitud abierta, cerrada o fusionada
- **WHEN** se selecciona una rama con una solicitud confirmada
- **THEN** el detalle ofrece el enlace existente, el menú de Git oculta la creación y P no inicia una solicitud
- **AND** la subida independiente sigue disponible.

#### Scenario: Solicitud creada durante la revisión
- **WHEN** se detecta una solicitud al confirmar el diálogo
- **THEN** se muestra su enlace sin volver a subir ni crear otra solicitud.

#### Scenario: Formulario sin confirmar
- **WHEN** se genera un enlace al formulario web y el proveedor aún no confirma la solicitud
- **THEN** Trama conserva la posibilidad de crearla y vuelve a comprobar el estado.

#### Scenario: Rama homónima en otro repositorio
- **WHEN** solo existe una solicitud desde otro repositorio con el mismo nombre de rama
- **THEN** la solicitud ajena no bloquea la creación.
