## ADDED Requirements

### Requirement: Configurar las subidas a GitHub por SSH

Trama debe (SHALL) permitir activar y desactivar SSH para publicar en el mismo repositorio de GitHub cuando el remoto usa HTTPS y carece de un destino de subida personalizado.

#### Scenario: GitHub solicita credenciales HTTPS
- **WHEN** Git no puede pedir las credenciales de GitHub en la terminal
- **THEN** Trama indica cómo configurar el acceso desde F9 → Git.

#### Scenario: Acceso SSH verificado
- **WHEN** se activa SSH y la simulación de subida tiene éxito
- **THEN** Trama guarda el destino SSH solo para las subidas del repositorio y mantiene las descargas por HTTPS.

#### Scenario: Fallo al comprobar la clave
- **WHEN** falla la simulación por SSH
- **THEN** se informa del problema y el destino anterior sigue vigente.

#### Scenario: Volver a HTTPS
- **WHEN** se desactiva la opción de SSH y se guardan los ajustes
- **THEN** las subidas vuelven a utilizar la URL HTTPS del remoto.
