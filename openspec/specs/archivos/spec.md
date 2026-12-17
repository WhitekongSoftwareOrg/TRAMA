# Explorador del proyecto

## Purpose

Consultar la estructura de la rama y abrir archivos con las aplicaciones del sistema.

## Requirements

### Requirement: Mantener el editor despejado

Trama debe (SHALL) iniciar con el árbol de archivos cerrado en las nuevas pestañas.

#### Scenario: Primer acceso al árbol
- **WHEN** se abre un proyecto y se pulsa F7
- **THEN** el árbol se hace visible y se puede ocultar con la misma tecla.

### Requirement: Navegar por carpetas

Trama debe (SHALL) permitir expandir y recoger directorios.

#### Scenario: Apertura de un archivo local
- **WHEN** se abre una carpeta y se selecciona un archivo
- **THEN** se solicita su apertura con la aplicación predeterminada usando xdg-open.

### Requirement: Conmutar entre copias

Trama debe (SHALL) permitir elegir la raíz de la rama o la del proyecto original.

#### Scenario: Inspección de un worktree
- **WHEN** se selecciona una especificación con copia aislada
- **THEN** el árbol parte de la rama y el control Proyecto permite consultar la raíz original.
