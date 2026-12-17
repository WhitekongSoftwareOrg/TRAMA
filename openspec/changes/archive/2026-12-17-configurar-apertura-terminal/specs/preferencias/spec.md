# Spec Delta

## ADDED Requirements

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
