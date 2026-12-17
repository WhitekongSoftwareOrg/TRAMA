# Puertos y contenedores

## Purpose

Encontrar servidores de desarrollo y consultar contenedores sin abandonar el proyecto.

## Requirements

### Requirement: Filtrar por desarrollo

Trama debe (SHALL) mostrar inicialmente puertos habituales de desarrollo mediante F12. Trama debe (SHALL) presentar Desarrollo y Todos como pestañas e indicar qué filtro está aplicado a la lista de puertos.

#### Scenario: Servidor web junto a un servicio del sistema
- **WHEN** se detectan los puertos 22, 3000 y 5173
- **THEN** el filtro Desarrollo incluye 3000 y 5173 y oculta 22.

#### Scenario: Alternar filtros sin perder la vista de contenedores
- **WHEN** con los puertos 22, 3000 y 5173 y un contenedor visible se abre Servicios por primera vez, se pulsa Todos y se vuelve a Desarrollo
- **THEN** Desarrollo aparece activa al inicio y al final, y solo mientras Todos está activa se ven los tres puertos
- **AND** el contenedor sigue visible y el panel permanece abierto.

### Requirement: Consultar todos los puertos

Trama debe (SHALL) mostrar los puertos TCP y UDP disponibles para el usuario al elegir Todos.

#### Scenario: Desactivar el filtro inicial
- **WHEN** la persona cambia el filtro anterior a Todos
- **THEN** el puerto 22 se añade a la vista.

### Requirement: Mantener los contenedores

Trama debe (SHALL) mostrar nombre, imagen, estado y puertos publicados de los contenedores que devuelve Docker.

#### Scenario: Docker durante el filtrado
- **WHEN** se cambia de filtro de puertos con Docker activo
- **THEN** la lista de contenedores sigue visible.

### Requirement: Degradar por servicio

Trama debe (SHALL) consultar de forma independiente los puertos y Docker.

#### Scenario: Equipo sin Docker
- **WHEN** el cliente Docker no está instalado
- **THEN** los puertos continúan disponibles y se informa de la ausencia del cliente.
