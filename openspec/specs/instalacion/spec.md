# Arranque e integración de escritorio

## Purpose

Ejecutar Trama desde un clon o desde el lanzador de aplicaciones del usuario.

## Requirements

### Requirement: Preparar dependencias

Trama debe (SHALL) instalar localmente las dependencias bloqueadas que falten al arrancar desde el clon.

#### Scenario: Clon sin dependencias
- **WHEN** la primera ejecución encuentra npm y uv pero aún no hay entorno Python
- **THEN** el lanzador prepara el entorno antes de abrir el panel.

### Requirement: Registrar la aplicación

Trama debe (SHALL) instalar el comando, el icono y la entrada de escritorio en las rutas de usuario.

#### Scenario: Instalación en la cuenta local
- **WHEN** se ejecuta scripts/install.sh con sus dependencias disponibles
- **THEN** la aplicación se puede abrir con el lanzador o desde el comando instalado.

### Requirement: Preservar los datos

Trama debe (SHALL) separar los archivos de instalación de las preferencias, la base de datos y los worktrees.

#### Scenario: Actualización con datos existentes
- **WHEN** se actualiza una instalación existente mediante el instalador
- **THEN** se reemplaza el programa y se mantienen los datos del usuario.
