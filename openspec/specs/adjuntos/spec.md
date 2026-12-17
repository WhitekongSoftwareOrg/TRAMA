# Texto, imágenes y documentos

## Purpose

Incluir referencias en la propuesta sin introducir archivos privados en el árbol Git.

## Requirements

### Requirement: Pegar contenido

Trama debe (SHALL) distinguir texto, imágenes y archivos en el portapapeles compatible.

#### Scenario: Imagen en el portapapeles
- **WHEN** se pega una imagen admitida con Ctrl+V
- **THEN** el formulario muestra una referencia a la imagen.

### Requirement: Gestionar referencias

Trama debe (SHALL) permitir añadir varios documentos y retirar uno antes de enviar.

#### Scenario: Retirada de un documento
- **WHEN** se adjuntan dos archivos con Ctrl+O y se retira el primero
- **THEN** el envío conserva únicamente el segundo.

### Requirement: Preparar el envío

Trama debe (SHALL) guardar las copias fuera del repositorio e incluir las rutas en el mensaje.

#### Scenario: Imagen nativa de Codex
- **WHEN** se envía una imagen PNG a Codex
- **THEN** el agente recibe también la imagen mediante el argumento de imagen de su CLI.

### Requirement: Evitar desbordar la línea de comandos

Trama debe (SHALL) convertir descripciones de más de 12000 bytes en un archivo de referencia.

#### Scenario: Descripción por encima del límite
- **WHEN** se envía un texto de 12001 bytes
- **THEN** el mensaje remite a una copia completa de la descripción.
