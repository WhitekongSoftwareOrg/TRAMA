## MODIFIED Requirements

### Requirement: Iniciar el desarrollo

Trama debe (SHALL) lanzar directamente el primer desarrollo de la especificación seleccionada.

#### Scenario: Ejecución con un solo paso
- **WHEN** se pulsa D en un cambio editable con sus requisitos previos satisfechos y sin desarrollo anterior
- **THEN** la CLI recibe las instrucciones de implementación, pruebas, validación y archivado para ese cambio.

### Requirement: Retomar una ejecución

Trama debe (SHALL) mostrar una única acción de desarrollo por cambio. Tras el primer inicio correcto, «Desarrollar» pasa a «Retomar» aunque aún no haya tareas marcadas. El botón y D deben recuperar la sesión principal activa o intentar reanudar la última conversación de desarrollo del cambio.

#### Scenario: Regreso a un desarrollo activo
- **WHEN** se vuelve a un cambio que se está desarrollando
- **THEN** se recupera la misma terminal en lugar de iniciar otra ejecución.

#### Scenario: Otro agente en la misma rama
- **WHEN** se solicita expresamente un agente adicional en el escritorio
- **THEN** se abre una sesión independiente en otra pestaña interna de esa especificación y la primera sigue accesible.
- **AND** se usa el agente de desarrollo de F9 sin pedir una segunda selección.

#### Scenario: Evitar el inicio de desarrollos duplicados
- **WHEN** una ejecución de desarrollo sigue activa
- **THEN** Retomar y D regresan a la misma terminal sin duplicarla.

#### Scenario: Conversación guardada tras salir de Trama
- **WHEN** la sesión ha terminado y se vuelve al cambio tras reiniciar Trama y cambiar el agente de F9
- **THEN** Retomar abre la última conversación principal con su agente original y en la misma copia de trabajo, sin repetir las instrucciones iniciales
- **AND** se excluyen la planificación, los agentes adicionales y las sesiones de otros cambios o proyectos.

#### Scenario: Conversación no recuperable
- **WHEN** falta el identificador, la conversación o el agente original
- **THEN** Trama explica el problema y ofrece «Iniciar nuevo desarrollo»
- **AND** solo al elegir esa opción envía de nuevo las instrucciones con el agente configurado en F9.

#### Scenario: Primer inicio desde el ejecutable de escritorio
- **WHEN** se pulsa Desarrollar o + Agente en un cambio sin asociación previa y la CLI incluida está disponible fuera del PATH
- **THEN** el agente se abre en su pestaña en la copia asignada y las siguientes sesiones del cambio usan la misma copia
- **AND** si falla la preparación de herramientas se explica el error sin crear una copia de trabajo para ese intento.
