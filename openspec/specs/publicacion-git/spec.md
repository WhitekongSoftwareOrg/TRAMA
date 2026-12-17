# Subida y solicitudes de integración

## Purpose

Publicar únicamente el contenido revisado y evitar solicitudes duplicadas.

## Requirements

### Requirement: Revisar el envío

Trama debe (SHALL) mostrar los archivos pendientes y el remoto antes de confirmar una subida.

#### Scenario: Cancelación antes de publicar
- **WHEN** la persona cancela la revisión de U
- **THEN** la rama no se publica.

### Requirement: Proteger la revisión

Trama debe (SHALL) comprobar la rama y los archivos otra vez al confirmar.

#### Scenario: Cambio posterior a la vista previa
- **WHEN** un archivo cambia después de la vista previa
- **THEN** se interrumpe el envío para revisar de nuevo.

### Requirement: Publicar sin forzar

Trama debe (SHALL) confirmar los cambios enumerados y enviar la rama seleccionada sin forzar.

#### Scenario: Rechazo del servidor
- **WHEN** el remoto rechaza el envío posterior al commit
- **THEN** el commit local sigue disponible para reintentar.

### Requirement: Reutilizar solicitudes

Trama debe (SHALL) comprobar las solicitudes abiertas del mismo origen y destino en la API compatible.

#### Scenario: Solicitud ya abierta
- **WHEN** GitHub o GitLab ya tiene una solicitud abierta equivalente
- **THEN** se ofrece el enlace existente sin crear otra solicitud.

### Requirement: Ofrecer el formulario web

Trama debe (SHALL) preparar un enlace de creación en proveedores compatibles cuando falta la CLI.

#### Scenario: Proveedor con formulario web
- **WHEN** el proyecto usa un destino compatible con formulario y no está disponible la integración por API
- **THEN** la persona puede completar la solicitud desde el navegador.
