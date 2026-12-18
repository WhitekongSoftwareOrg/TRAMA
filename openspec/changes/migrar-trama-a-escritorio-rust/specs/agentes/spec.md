## MODIFIED Requirements

### Requirement: Retomar una ejecución

Trama debe (SHALL) reutilizar la sesión de desarrollo asociada que sigue activa.

#### Scenario: Regreso a un desarrollo activo
- **WHEN** se vuelve a un cambio que se está desarrollando
- **THEN** se recupera la misma terminal en lugar de iniciar otra ejecución.

#### Scenario: Otro agente en la misma rama
- **WHEN** se solicita expresamente un agente adicional en el escritorio
- **THEN** se abre una sesión independiente en otra pestaña interna de esa especificación y la primera sigue accesible.
- **AND** se usa el agente de desarrollo de F9 sin pedir una segunda selección.

#### Scenario: Evitar el inicio de desarrollos duplicados
- **WHEN** una ejecución de desarrollo sigue activa
- **THEN** Desarrollar permanece deshabilitado y se puede regresar a la sesión sin duplicarla
- **AND** al terminar la ejecución se permite iniciar otra.

#### Scenario: Primer inicio desde el ejecutable de escritorio
- **WHEN** se pulsa Desarrollar o + Agente en un cambio sin asociación previa y la CLI incluida está disponible fuera del PATH
- **THEN** el agente se abre en su pestaña en la copia asignada y las siguientes sesiones del cambio usan la misma copia
- **AND** si falla la preparación de herramientas se explica el error sin crear una copia de trabajo para ese intento.
