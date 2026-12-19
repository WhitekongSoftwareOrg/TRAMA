# Spec Delta

## ADDED Requirements

### Requirement: Distribuir Kagi con Trama

La distribución Rust de Trama para Linux debe (SHALL) incluir el ejecutable privado adaptado de Kagi, sus recursos y licencias y actualizar o restaurar el conjunto compatible sin interferir con instalaciones independientes.

#### Scenario: Primera apertura sin red
- **WHEN** se pulsa Git desde una instalación con Git disponible, sin clon, compilador ni acceso a Internet y con otro kagi en PATH
- **THEN** se abre la copia incluida con sus recursos sin descargar componentes, usar el ejecutable ajeno ni leer o cambiar su perfil.

#### Scenario: Paquete incompleto o incompatible
- **WHEN** falta Git, el cliente privado no es ejecutable o las versiones no pueden comunicarse
- **THEN** Trama distingue el fallo, explica en el idioma activo cómo repararlo y permite reintentar sin impedir el uso de los proyectos ni iniciar otro cliente.

#### Scenario: Actualización y restauración
- **WHEN** falla la preparación de una actualización o se restaura una versión previa
- **THEN** permanece disponible el conjunto completo de la versión correspondiente, incluso si aún carecía de Kagi
- **AND** se conservan los datos de usuario, los worktrees y las instalaciones personales, sin actualizaciones independientes de la copia privada.
