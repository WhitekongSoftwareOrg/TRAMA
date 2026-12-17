# Documentación de proyectos existentes

## Purpose

Construir un punto de partida verificable en proyectos que todavía carecen de especificaciones vigentes.

## Requirements

### Requirement: Ofrecer la revisión

Trama debe (SHALL) permitir iniciar con R un análisis de solo lectura mediante Codex.

#### Scenario: Primera importación
- **WHEN** un proyecto sin capacidades vigentes se abre con Codex disponible
- **THEN** se puede elegir entre revisar lo existente y proponer algo nuevo.

### Requirement: Filtrar las evidencias

Trama debe (SHALL) exigir escenarios verificables y referencias a archivos locales para los requisitos de la revisión.

#### Scenario: Requisito sin evidencia
- **WHEN** el informe incluye una idea futura sin implementación
- **THEN** esa idea queda fuera de las capacidades generadas.

### Requirement: Validar antes de escribir

Trama debe (SHALL) comprobar el conjunto en un directorio temporal con OpenSpec estricto.

#### Scenario: Informe parcialmente inválido
- **WHEN** falla la validación de una de las capacidades propuestas
- **THEN** el proceso termina sin instalar un catálogo parcial.

### Requirement: Preservar el proyecto

Trama debe (SHALL) escribir solo especificaciones nuevas en openspec/specs.

#### Scenario: Catálogo inicial válido
- **WHEN** el informe es válido y las rutas están disponibles
- **THEN** se añaden las capacidades sin crear propuestas, commits ni cambios de código.

### Requirement: Normalizar escenarios procedentes de Codex

Trama debe (SHALL) separar la condición y el resultado cuando el informe contiene ambos en un único campo con las etiquetas WHEN y THEN.

#### Scenario: Escenario combinado
- **WHEN** la condición contiene WHEN, una condición, THEN y un resultado y el campo de resultado está vacío
- **THEN** el documento contiene una condición y un resultado separados sin duplicar las etiquetas.

#### Scenario: Escenario sin resultado recuperable
- **WHEN** falta el resultado y no hay una separación explícita que permita recuperarlo
- **THEN** la revisión identifica el escenario incompleto y no instala un catálogo parcial.
