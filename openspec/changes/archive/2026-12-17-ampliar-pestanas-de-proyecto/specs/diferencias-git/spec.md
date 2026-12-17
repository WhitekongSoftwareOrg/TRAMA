# Spec Delta

## MODIFIED Requirements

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
