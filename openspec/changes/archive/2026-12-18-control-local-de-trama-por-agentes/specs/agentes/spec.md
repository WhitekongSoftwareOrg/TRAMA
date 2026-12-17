# Selección y ejecución de agentes

## ADDED Requirements

### Requirement: Facilitar el uso de Trama al agente interactivo

Trama debe (SHALL) proporcionar a Codex, Claude Code, Pi y OpenCode en sesiones interactivas compatibles acceso a la CLI de su instalación y a una skill de uso en el idioma seleccionado. La ayuda de la CLI debe permitir seguir el mismo flujo cuando el cliente no cargue skills de forma nativa.

#### Scenario: Primer uso desde una copia aislada
- **WHEN** se abre una sesión de creación, modificación, desarrollo o resolución de conflictos desde una copia que no contiene el ejecutable de Trama
- **THEN** el agente puede localizar el comando y la guía para consultar contexto, descubrir acciones y destinos, actuar, programar y comprobar resultados
- **AND** se conservan el encargo de la fase, la copia, los adjuntos, las skills existentes y la configuración del cliente y del proyecto.

#### Scenario: Sesión libre sin proyecto
- **WHEN** se inicia una sesión libre desde Inicio con un cliente sin soporte nativo de skills
- **THEN** el agente puede consultar la ayuda y las acciones globales sin que se le envíe una tarea inicial ni se le asigne un proyecto ficticio.

#### Scenario: Cliente con restricciones
- **WHEN** el cliente impide ejecutar la CLI o acceder al canal local
- **THEN** se mantiene la conversación con sus permisos y se explica la limitación sin solicitar automáticamente más privilegios ni usar un canal remoto.

### Requirement: Conservar el alcance al recuperar agentes

Trama debe (SHALL) vincular el control al origen y fase de cada sesión interactiva incluso al recuperarla. Debe invalidar autorizaciones al cerrar la instancia y permitir renovar el vínculo desde la interfaz local tras verificar la asociación.

#### Scenario: Regreso a una terminal viva
- **WHEN** se sale de Trama, se recupera una conversación que sigue viva en tmux y se renueva su vínculo
- **THEN** el enlace anterior deja de funcionar y el mismo proceso puede dirigirse a la nueva instancia con el alcance autorizado sin cambiar sus permisos de cliente.

#### Scenario: Reanudación con proceso nuevo
- **WHEN** se recupera una conversación de planificación con otro proceso después de cambiar el agente predeterminado
- **THEN** se usa el cliente original, se conserva la restricción de planificación y se ofrece el acceso correspondiente al contexto verificado
- **AND** si no se puede acreditar la asociación se bloquea el control hasta resolverla localmente.

#### Scenario: Revisión inicial y shell
- **WHEN** se inicia una revisión con R o una terminal con F5 desde un proyecto que tiene un agente vinculado
- **THEN** ninguno de esos procesos hereda la autorización del agente y la revisión conserva el modo de solo lectura.
