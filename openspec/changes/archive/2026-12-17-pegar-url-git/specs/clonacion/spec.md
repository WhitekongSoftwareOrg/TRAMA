## ADDED Requirements

### Requirement: Pegar una dirección desde otra aplicación

Trama debe (SHALL) permitir pegar texto del sistema con Ctrl+V en el campo activo y ofrecer un botón de pegado para la URL, sin iniciar automáticamente la clonación.

#### Scenario: Dirección copiada del navegador
- **WHEN** se pulsa Ctrl+V en el campo de URL con una dirección HTTPS en el portapapeles
- **THEN** el campo muestra la dirección y se actualiza la ruta de destino antes de confirmar.

#### Scenario: Sustitución mediante el ratón
- **WHEN** se pulsa Pegar junto a la URL con una dirección SSH copiada
- **THEN** se sustituye la URL anterior sin alterar la carpeta de destino.

#### Scenario: Portapapeles sin texto disponible
- **WHEN** se solicita el pegado y no hay texto disponible
- **THEN** se conserva el contenido del campo y se indica el atajo de la terminal.
