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

### Requirement: Pegar una dirección desde otra aplicación

Trama debe (SHALL) permitir pegar texto del sistema con Ctrl+V en el campo activo y ofrecer un botón de pegado para la URL, sin iniciar automáticamente la clonación.

#### Scenario: Dirección copiada del navegador
- **WHEN** se pulsa Ctrl+V en el campo de URL con una dirección HTTPS en el portapapeles
- **THEN** el campo muestra la dirección y se actualiza la ruta de destino antes de confirmar.

#### Scenario: Sustitución mediante el ratón
- **WHEN** se pulsa Pegar junto a la URL con una dirección SSH copiada
- **THEN** se sustituye la URL anterior sin alterar la carpeta de destino.

#### Scenario: Portapapeles sin texto disponible
- **WHEN** se solicita el pegado y no hay texto disponible
- **THEN** se conserva el contenido del campo y se indica el atajo de la terminal.
