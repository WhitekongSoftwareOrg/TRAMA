# Spec Delta

## MODIFIED Requirements

### Requirement: Filtrar por desarrollo

Trama debe (SHALL) mostrar inicialmente puertos habituales de desarrollo mediante F12. Trama debe (SHALL) presentar Desarrollo y Todos como pestañas e indicar qué filtro está aplicado a la lista de puertos.

#### Scenario: Servidor web junto a un servicio del sistema
- **WHEN** se detectan los puertos 22, 3000 y 5173
- **THEN** el filtro Desarrollo incluye 3000 y 5173 y oculta 22.

#### Scenario: Alternar filtros sin perder la vista de contenedores
- **WHEN** con los puertos 22, 3000 y 5173 y un contenedor visible se abre Servicios por primera vez, se pulsa Todos y se vuelve a Desarrollo
- **THEN** Desarrollo aparece activa al inicio y al final, y solo mientras Todos está activa se ven los tres puertos
- **AND** el contenedor sigue visible y el panel permanece abierto.
