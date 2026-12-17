# Proyectos y panel de inicio

## Purpose

Volver a un repositorio conocido sin tener que buscar la carpeta en cada inicio.

## Requirements

### Requirement: Dar de alta una carpeta

Trama debe (SHALL) registrar la ruta del proyecto sin copiar su contenido.

#### Scenario: Primera visita a una carpeta
- **WHEN** la persona confirma una carpeta desde el selector
- **THEN** el proyecto se abre y queda disponible en F1.

### Requirement: Identificar proyectos conocidos

Trama debe (SHALL) mostrar el estado local de cada proyecto guardado.

#### Scenario: Varios repositorios locales
- **WHEN** la pantalla de inicio contiene varios proyectos accesibles
- **THEN** cada fila incluye el nombre, la ruta, los cambios y las especificaciones vigentes.

### Requirement: Conservar el acceso al redimensionar

Trama debe (SHALL) adaptar el selector al espacio disponible.

#### Scenario: Ventana estrecha
- **WHEN** se reduce el ancho de la terminal
- **THEN** el selector permanece centrado y permite elegir un proyecto.
