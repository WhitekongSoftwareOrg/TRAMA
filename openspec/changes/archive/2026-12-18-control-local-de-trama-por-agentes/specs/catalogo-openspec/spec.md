# Lectura de OpenSpec

## ADDED Requirements

### Requirement: Abrir un documento concreto por su identidad

Trama debe (SHALL) permitir a un agente autorizado enumerar y abrir en el lector un documento por proyecto, copia u origen, entrada y ruta relativa de catálogo. Debe devolver la identidad del documento visible sin depender del título traducido, el filtro ni el orden de las flechas.

#### Scenario: Entradas homónimas y requisitos anidados
- **WHEN** hay una capacidad vigente, un cambio activo y un archivo con el mismo título y se pide `specs/sala/butacas/spec.md` del cambio activo desde Vigentes
- **THEN** se identifica la entrada activa de la copia solicitada, se ajusta el filtro para mostrarla y el lector muestra los requisitos de sala/butacas
- **AND** se confirma la ruta y la entrada exactas sin alterar la selección de las demás pestañas.

#### Scenario: Diseño durante el desarrollo
- **WHEN** se pide `design.md` desde una conversación asociada a un cambio con propuesta, diseño y tareas
- **THEN** el panel central muestra directamente el diseño y la conversación sigue disponible en el mismo proceso.

#### Scenario: Lectura desde HEAD
- **WHEN** se abre un documento enumerado en un catálogo disponible únicamente en HEAD
- **THEN** el lector muestra la versión del origen solicitado sin crear una copia de trabajo ni habilitar la edición.

#### Scenario: Referencia inválida o fuera de la raíz
- **WHEN** el documento desaparece tras enumerarlo, no pertenece a la entrada o su ruta o enlace sale de la raíz autorizada
- **THEN** la solicitud falla sin mostrar contenido ajeno, abrir el primer documento como sustituto ni cambiar la selección previa.
