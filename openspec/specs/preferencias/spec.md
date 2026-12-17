# Apariencia, idioma y fuente

## Purpose

Adaptar la interfaz de terminal y las sesiones futuras sin alterar la configuración global.

## Requirements

### Requirement: Aplicar el tema inicial

Trama debe (SHALL) usar GitHub Dark y acento azul cuando no hay preferencias guardadas.

#### Scenario: Primer arranque
- **WHEN** se inicia una cuenta sin configuración
- **THEN** la primera vista utiliza la paleta inicial.

### Requirement: Personalizar la apariencia

Trama debe (SHALL) permitir elegir tema y acento predefinido o hexadecimal con vista previa.

#### Scenario: Cancelar una vista previa
- **WHEN** la persona prueba otro color y cancela el formulario
- **THEN** se recupera la paleta previa.

### Requirement: Cambiar el idioma

Trama debe (SHALL) ofrecer español e inglés para la interfaz y las instrucciones nuevas.

#### Scenario: Cambio de idioma con documentos abiertos
- **WHEN** se guarda otro idioma en F9
- **THEN** se traducen los controles y se conserva el contenido de los documentos.

### Requirement: Ajustar la tipografía

Trama debe (SHALL) permitir elegir familia monoespaciada y tamaño de 6 a 48 puntos en terminales compatibles.

#### Scenario: Fuente recomendada ausente
- **WHEN** la selección automática no encuentra JetBrains Mono ni su variante Nerd Font
- **THEN** se usa la fuente del terminal.

### Requirement: Elegir cómo se abre la terminal del proyecto

Trama debe (SHALL) ofrecer en Ajustes (F9) una elección única entre «Vista central» y «Panel inferior» para la terminal de todos los proyectos. La elección guardada se aplicará desde la siguiente apertura y se conservará al reiniciar.

#### Scenario: Configuración nueva o anterior
- **WHEN** se inicia Trama sin preferencias, sin el modo de apertura guardado o con un modo desconocido
- **THEN** Ajustes muestra «Vista central» y la terminal se abre en esa vista, conservando los demás ajustes válidos.

#### Scenario: Guardar y volver a abrir
- **WHEN** se guarda «Panel inferior» y se abre la terminal en el proyecto actual y luego en otro tras reiniciar Trama
- **THEN** las dos aperturas usan el panel inferior y al volver a F9 aparece esa opción seleccionada.

#### Scenario: Cancelar una selección
- **WHEN** está guardado «Panel inferior», se elige «Vista central» y se cancela con Esc o con el botón Cancelar
- **THEN** el selector y la siguiente apertura mantienen «Panel inferior», incluso tras reiniciar.

#### Scenario: Volver al modo inicial con la terminal abierta
- **WHEN** se guarda «Vista central» mientras la shell está visible en el panel inferior
- **THEN** la shell permanece en su sitio y, al ocultarla y volver a abrirla, aparece en la vista central.

#### Scenario: Cambiar de idioma
- **WHEN** se cambia el idioma de la interfaz entre español e inglés
- **THEN** el selector, sus dos opciones y los controles del panel se muestran en el idioma elegido y el modo guardado se conserva.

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
