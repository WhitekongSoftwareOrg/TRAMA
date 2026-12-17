# Persistencia, sesiones libres y terminal

## Purpose

Mantener procesos independientes incluso al cambiar de vista o cerrar Trama.

## Requirements

### Requirement: Mantener procesos en segundo plano

Trama debe (SHALL) ejecutar las sesiones en tmux y guardar sus asociaciones en SQLite.

#### Scenario: Reapertura tras salir del panel
- **WHEN** se sale con F10 y se vuelve a iniciar Trama con el servidor tmux vivo
- **THEN** las sesiones activas se pueden recuperar.

### Requirement: Aislar las conversaciones libres

Trama debe (SHALL) abrir una pestaña nueva en la raíz de la instalación por cada Ctrl+N.

#### Scenario: Dos conversaciones independientes
- **WHEN** se crean dos sesiones libres y se alterna entre ellas
- **THEN** las terminales son independientes y conservan sus procesos.

### Requirement: Abrir la shell del proyecto

Trama debe (SHALL) iniciar o recuperar una terminal de comandos por proyecto con F5.

#### Scenario: Shell con una rama seleccionada
- **WHEN** hay una especificación en un worktree y se abre la shell
- **THEN** el directorio inicial corresponde a la raíz del proyecto.

### Requirement: Transmitir entradas válidas

Trama debe (SHALL) reenviar a la terminal el texto y las combinaciones de teclas compatibles.

#### Scenario: Modificador sin otra tecla
- **WHEN** la terminal exterior informa de una tecla Shift aislada
- **THEN** el nombre de la tecla no se escribe en la conversación.
