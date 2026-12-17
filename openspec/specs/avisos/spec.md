# Actividad y avisos entre sesiones

## Purpose

Saber qué agente espera una decisión aunque el usuario esté en otra pestaña.

## Requirements

### Requirement: Señalar trabajo en curso

Trama debe (SHALL) animar el indicador de la lista y de Retomar durante la actividad detectada.

#### Scenario: Actividad en una terminal oculta
- **WHEN** un agente muestra una señal reconocida de procesamiento
- **THEN** la especificación correspondiente aparece trabajando.

### Requirement: Avisar de preguntas

Trama debe (SHALL) detectar peticiones de respuesta y aprobación en las terminales ocultas.

#### Scenario: Petición de aprobación
- **WHEN** aparece una pregunta reconocida en otra sesión
- **THEN** se muestra el aviso azul y se solicita una notificación y un sonido si están disponibles.

### Requirement: Priorizar la atención

Trama debe (SHALL) abrir con F11 la sesión que requiere una decisión antes que un resultado pendiente.

#### Scenario: Dos avisos simultáneos
- **WHEN** hay un resultado y una pregunta en sesiones diferentes
- **THEN** la conversación con la pregunta recibe el foco y el otro aviso se conserva.

### Requirement: Diferenciar el fin del turno

Trama debe (SHALL) confirmar la inactividad tras dos lecturas consecutivas sin trabajo.

#### Scenario: Redibujado transitorio
- **WHEN** desaparece la señal de trabajo durante un solo refresco
- **THEN** se mantiene el indicador hasta confirmar la transición.

### Requirement: Notificar el archivado

Trama debe (SHALL) vigilar el archivo del cambio asociado sin confundirlo con archivos anteriores.

#### Scenario: Detección repetida del mismo archivo
- **WHEN** el cambio se mueve al archivo y desaparece de los activos
- **THEN** se registra su finalización una vez aunque se repita la comprobación.
