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
