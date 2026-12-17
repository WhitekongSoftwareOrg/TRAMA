# Revisión de diferencias

## Purpose

Inspeccionar el alcance de una especificación antes de publicarla.

## Requirements

### Requirement: Comparar la rama completa

Trama debe (SHALL) comparar el contenido actual con el punto de partida registrado.

#### Scenario: Rama con cambios confirmados y locales
- **WHEN** ya se ha confirmado un archivo de la rama y hay otro pendiente
- **THEN** F8 permite revisar ambos en Rama completa.

### Requirement: Limitar el alcance

Trama debe (SHALL) ofrecer una comparación de los cambios pendientes respecto al último commit.

#### Scenario: Revisión previa al commit
- **WHEN** se selecciona Sin commit
- **THEN** se incluyen archivos nuevos y modificaciones sin confirmar.

### Requirement: Identificar el contexto

Trama debe (SHALL) indicar que el alcance es el proyecto entero cuando falta una rama asociada.

#### Scenario: Propuesta sin rama
- **WHEN** se abre el visor sobre una propuesta importada sin rama
- **THEN** el usuario ve que las diferencias pueden corresponder a varios cambios.

### Requirement: Inspeccionar archivos

Trama debe (SHALL) mostrar el parche del archivo elegido sin modificar el índice Git.

#### Scenario: Recarga del visor
- **WHEN** se selecciona un archivo modificado y después se actualiza la lista
- **THEN** se distinguen eliminaciones y adiciones y se conservan los cambios locales.
