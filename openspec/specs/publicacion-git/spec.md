# Subida y solicitudes de integración

## Purpose

Publicar únicamente el contenido revisado y evitar solicitudes duplicadas.

## Requirements

### Requirement: Revisar el envío

Trama debe (SHALL) mostrar los archivos pendientes y el remoto antes de confirmar una subida.

#### Scenario: Cancelación antes de publicar
- **WHEN** la persona cancela la revisión de U
- **THEN** la rama no se publica.

### Requirement: Proteger la revisión

Trama debe (SHALL) comprobar la rama y los archivos otra vez al confirmar.

#### Scenario: Cambio posterior a la vista previa
- **WHEN** un archivo cambia después de la vista previa
- **THEN** se interrumpe el envío para revisar de nuevo.

### Requirement: Publicar sin forzar

Trama debe (SHALL) confirmar los cambios enumerados y enviar la rama seleccionada sin forzar.

#### Scenario: Rechazo del servidor
- **WHEN** el remoto rechaza el envío posterior al commit
- **THEN** el commit local sigue disponible para reintentar.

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

### Requirement: Ofrecer el formulario web

Trama debe (SHALL) preparar un enlace de creación en proveedores compatibles cuando falta la CLI.

#### Scenario: Proveedor con formulario web
- **WHEN** el proyecto usa un destino compatible con formulario y no está disponible la integración por API
- **THEN** la persona puede completar la solicitud desde el navegador.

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
