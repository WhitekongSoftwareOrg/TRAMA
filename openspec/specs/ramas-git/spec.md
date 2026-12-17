# Identidad, base y aislamiento Git

## Purpose

Trabajar en distintas especificaciones sin mezclar los archivos ni cambiar el checkout principal.

## Requirements

### Requirement: Configurar la identidad

Trama debe (SHALL) solicitar nombre y correo cuando falta la identidad Git necesaria.

#### Scenario: Repositorio sin autor configurado
- **WHEN** se abre un proyecto editable sin identidad disponible
- **THEN** la configuración local permite definir ambos campos antes de crear ramas.

### Requirement: Mantener la referencia de origen

Trama debe (SHALL) guardar por proyecto una rama local, remota o el seguimiento de HEAD.

#### Scenario: Selección de otra rama de trabajo
- **WHEN** la base elegida es develop y se selecciona una propuesta con rama propia
- **THEN** el selector superior sigue mostrando develop.

### Requirement: Crear una rama desde la selección

Trama debe (SHALL) generar un nombre bajo spec/ y una copia de trabajo aislada.

#### Scenario: Propuesta importada
- **WHEN** se pulsa B en un cambio importado sin rama
- **THEN** la nueva copia contiene el cambio seleccionado y parte del commit base elegido.

### Requirement: Aislar cambios paralelos

Trama debe (SHALL) mantener directorios de trabajo distintos para cambios diferentes.

#### Scenario: Ediciones simultáneas
- **WHEN** dos propuestas editan un archivo del mismo nombre
- **THEN** los contenidos de cada rama permanecen separados del proyecto principal.

### Requirement: Advertir sobre el acceso

Trama debe (SHALL) mostrar al usuario los problemas de acceso al remoto.

#### Scenario: Remoto inaccesible
- **WHEN** falla la comprobación de permisos
- **THEN** se muestra una advertencia y el trabajo local sigue disponible.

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
