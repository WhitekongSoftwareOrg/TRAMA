# Selección y ejecución de agentes

## Purpose

Usar las CLI disponibles para cada fase sin perder el contexto de la especificación.

## Requirements

### Requirement: Detectar herramientas

Trama debe (SHALL) identificar los ejecutables de Codex, Claude Code, Pi y OpenCode en el PATH.

#### Scenario: Instalación parcial de las CLI
- **WHEN** solo se encuentran dos de las cuatro herramientas
- **THEN** los ajustes permiten seleccionar las instaladas.

### Requirement: Aplicar preferencias

Trama debe (SHALL) usar la herramienta elegida en las sesiones nuevas.

#### Scenario: Cambio de agente predeterminado
- **WHEN** se selecciona otro agente durante una conversación
- **THEN** la conversación existente mantiene su ejecutable original.

### Requirement: Iniciar el desarrollo

Trama debe (SHALL) lanzar directamente el desarrollo de la especificación seleccionada.

#### Scenario: Ejecución con un solo paso
- **WHEN** se pulsa D en un cambio editable con sus requisitos previos satisfechos
- **THEN** la CLI recibe las instrucciones de implementación, pruebas, validación y archivado para ese cambio.

### Requirement: Retomar una ejecución

Trama debe (SHALL) reutilizar la sesión de desarrollo asociada que sigue activa.

#### Scenario: Regreso a un desarrollo activo
- **WHEN** se vuelve a un cambio que se está desarrollando
- **THEN** se recupera la misma terminal en lugar de iniciar otra ejecución.
