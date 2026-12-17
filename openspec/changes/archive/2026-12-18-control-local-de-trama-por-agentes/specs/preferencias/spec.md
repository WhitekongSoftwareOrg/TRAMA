# Apariencia, idioma y fuente

## ADDED Requirements

### Requirement: Consultar y guardar el tema desde un agente

Trama debe (SHALL) permitir a un agente autorizado consultar el tema actual y los mismos temas disponibles en F9, elegir uno por identificador estable y comprobar su aplicación y persistencia. El cambio debe preservar los demás ajustes del usuario.

#### Scenario: Selección válida y reinicio
- **WHEN** se parte de GitHub Dark con un acento personalizado, se solicita otro tema enumerado y se reinicia Trama
- **THEN** la interfaz refleja el cambio al aplicarlo, la respuesta identifica el tema guardado y F9 lo mantiene seleccionado tras el reinicio
- **AND** se conservan el acento, el idioma, la fuente, el agente, los permisos y el modo de terminal.

#### Scenario: Tema inexistente
- **WHEN** el agente solicita un identificador ajeno al listado
- **THEN** recibe un error de tema desconocido y se conservan la paleta visible y las preferencias guardadas.

#### Scenario: Vista previa en curso
- **WHEN** la persona está probando un tema en F9 y el agente intenta guardar otro
- **THEN** se informa del conflicto sin interrumpir la vista previa y la persona aún puede cancelar para recuperar la paleta anterior.

#### Scenario: Fallo al guardar
- **WHEN** no se puede persistir el nuevo tema
- **THEN** el agente recibe un fallo, la interfaz conserva la paleta anterior y los ajustes guardados siguen siendo utilizables.
