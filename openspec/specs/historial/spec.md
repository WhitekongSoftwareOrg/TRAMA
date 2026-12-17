# Historial unificado

## Purpose

Encontrar conversaciones anteriores y recuperar su contexto aunque la estructura del proyecto haya cambiado.

## Requirements

### Requirement: Mostrar sesiones recientes

Trama debe (SHALL) combinar los agentes abiertos y los registros locales disponibles.

#### Scenario: Coincidencia exacta de identificador
- **WHEN** una conversación abierta tiene el mismo identificador que una guardada
- **THEN** la pantalla de inicio muestra una sola entrada y da prioridad a la terminal activa.

### Requirement: Buscar fuera de los recientes

Trama debe (SHALL) permitir consultar con F3 el historial local sin el límite del inicio.

#### Scenario: Búsqueda de una conversación antigua
- **WHEN** se combinan palabras del título y el proyecto sin tildes o con otras mayúsculas
- **THEN** aparecen las coincidencias aunque sean anteriores a las sesiones recientes.

### Requirement: Recuperar el contexto

Trama debe (SHALL) abrir la sesión en su proyecto y especificación cuando se conserva la asociación.

#### Scenario: Reanudación tras el archivado
- **WHEN** la conversación guardada corresponde a una rama con su propuesta archivada
- **THEN** se recuperan el proyecto, el cambio y la terminal correspondientes.

### Requirement: Resolver asociaciones perdidas

Trama debe (SHALL) usar una pestaña libre cuando la especificación ya no está disponible.

#### Scenario: Directorio original eliminado
- **WHEN** el directorio de origen también ha desaparecido
- **THEN** se intenta reanudar la conversación desde la raíz de Trama.
