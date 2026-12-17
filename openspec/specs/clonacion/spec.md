# Importación de repositorios Git

## Purpose

Incorporar proyectos alojados fuera del equipo usando las credenciales de Git del usuario.

## Requirements

### Requirement: Interpretar una URL de clonación

Trama debe (SHALL) admitir direcciones HTTPS y SSH con un nombre de repositorio válido.

#### Scenario: Origen SSH en formato SCP
- **WHEN** se introduce git@example.org:equipo/lumbre.git
- **THEN** el selector propone lumbre dentro del directorio de destino.

### Requirement: Proteger el destino

Trama debe (SHALL) rechazar una ruta de clonación que ya existe.

#### Scenario: Colisión con una carpeta local
- **WHEN** hay un directorio con el nombre propuesto
- **THEN** se conserva su contenido y se ofrece cambiar de carpeta.

### Requirement: Abrir la copia válida

Trama debe (SHALL) registrar un proyecto únicamente tras completar la clonación.

#### Scenario: Repositorio con especificaciones
- **WHEN** Git termina de descargar un repositorio que contiene OpenSpec
- **THEN** la pestaña abre sus documentos sin pedir una segunda importación.
