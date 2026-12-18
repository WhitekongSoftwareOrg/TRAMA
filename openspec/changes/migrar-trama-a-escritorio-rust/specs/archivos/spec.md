## MODIFIED Requirements

### Requirement: Navegar por carpetas

Trama debe (SHALL) permitir expandir y recoger directorios en un árbol y abrir archivos dentro de la raíz activa.

#### Scenario: Apertura de un archivo local
- **WHEN** se abre una carpeta y se selecciona un archivo
- **THEN** en escritorio se usa el editor integrado para texto y los visores integrados para imágenes y vídeos compatibles
- **AND** en terminal, por petición explícita o para formatos no compatibles se solicita su apertura con la aplicación predeterminada usando xdg-open.

#### Scenario: Edición segura desde el árbol
- **WHEN** se edita un archivo de texto en escritorio
- **THEN** se puede guardar o descartar la edición sin sobrescribir una modificación externa ni perder el borrador al salir accidentalmente.

#### Scenario: Conservar archivos por especificación
- **WHEN** se abren dos archivos de código y se cambia de especificación
- **THEN** se conservan en pestañas internas de su especificación y al volver se puede continuar la edición.

#### Scenario: Explorar sin sustituir el editor
- **WHEN** se abre Archivos y se elige un archivo Python
- **THEN** el árbol ocupa una columna ajustable dentro de la especificación y el archivo aparece en una pestaña con resaltado de sintaxis
- **AND** se mantiene el editor de texto para los lenguajes sin resaltado disponible.
