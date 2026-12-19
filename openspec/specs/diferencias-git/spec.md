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

Trama debe (SHALL) ofrecer una comparación de los cambios pendientes respecto al último commit. Trama debe (SHALL) identificar mediante las pestañas Rama completa y Sin commit el alcance de la comparación mostrada.

#### Scenario: Revisión previa al commit
- **WHEN** se selecciona Sin commit
- **THEN** se incluyen archivos nuevos y modificaciones sin confirmar.

#### Scenario: Cambiar de alcance y recargar
- **WHEN** en F8 con una rama asociada, un archivo confirmado y otro pendiente se pulsa Sin commit, se recarga sin modificar archivos y se vuelve a Rama completa
- **THEN** Sin commit permanece activa durante la recarga y muestra solo el archivo pendiente
- **AND** al volver a Rama completa se selecciona esa pestaña y se muestran ambos archivos.

#### Scenario: Comparar sin una rama asociada
- **WHEN** se abre F8 en una propuesta sin rama
- **THEN** Sin commit aparece activa y Rama completa está deshabilitada
- **AND** el visor mantiene la indicación de que la comparación corresponde al proyecto entero.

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

#### Scenario: Decorar el parche en GPUI
- **WHEN** se selecciona un archivo con líneas añadidas y eliminadas
- **THEN** el editor de solo lectura distingue las líneas añadidas y eliminadas con decoraciones y signos y conserva la selección del alcance.
