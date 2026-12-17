# Creación y modificación de propuestas

## Purpose

Dar al agente un objetivo concreto y un alcance de planificación antes de empezar a desarrollar.

## Requirements

### Requirement: Redactar el objetivo

Trama debe (SHALL) recoger una descripción multilínea antes de abrir la conversación.

#### Scenario: Descripción de varias líneas
- **WHEN** se pulsa Intro al escribir una descripción
- **THEN** el formulario añade una línea y espera el envío explícito.

### Requirement: Preparar las herramientas

Trama debe (SHALL) completar la configuración y las instrucciones oficiales que falten en la copia de trabajo.

#### Scenario: Configuración previa del equipo
- **WHEN** el proyecto ya contiene una configuración personalizada
- **THEN** la preparación conserva el archivo existente.

### Requirement: Separar planificación y ejecución

Trama debe (SHALL) enviar el objetivo junto con instrucciones de planificación en el primer mensaje.

#### Scenario: Primer mensaje de planificación
- **WHEN** se confirma una propuesta mediante Ctrl+S
- **THEN** el agente recibe el encargo de preparar la especificación y las tareas sin implementar el código.

### Requirement: Modificar una capacidad

Trama debe (SHALL) orientar al agente para conservar los requisitos ajenos al cambio.

#### Scenario: Evolución de un requisito vigente
- **WHEN** se pide modificar una especificación vigente
- **THEN** la instrucción pide una propuesta nueva con las diferencias correspondientes.
