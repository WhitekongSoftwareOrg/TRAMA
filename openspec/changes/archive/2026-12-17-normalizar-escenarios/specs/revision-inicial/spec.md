## ADDED Requirements

### Requirement: Normalizar escenarios procedentes de Codex

Trama debe (SHALL) separar la condición y el resultado cuando el informe contiene ambos en un único campo con las etiquetas WHEN y THEN.

#### Scenario: Escenario combinado
- **WHEN** la condición contiene WHEN, una condición, THEN y un resultado y el campo de resultado está vacío
- **THEN** el documento contiene una condición y un resultado separados sin duplicar las etiquetas.

#### Scenario: Escenario sin resultado recuperable
- **WHEN** falta el resultado y no hay una separación explícita que permita recuperarlo
- **THEN** la revisión identifica el escenario incompleto y no instala un catálogo parcial.
