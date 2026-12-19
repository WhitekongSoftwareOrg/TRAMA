## ADDED Requirements

### Requirement: Iluminar las especificaciones accesibles sin revisar

Trama debe (SHALL) resaltar en la lista de Actividad cada fila visible, seleccionable y accesible con novedades sin revisar. El resaltado debe incluir una señal distinguible sin color y coexistir con la entrada abierta, el cursor, el puntero y el estado del agente. Debe conservar la navegación habitual de cada fila.

#### Scenario: Explorar sin abrir
- **WHEN** mientras se lee A llega una pregunta de B y se pasa el puntero y luego el cursor de teclado por B sin activarla
- **THEN** B permanece iluminada con una señal propia al retirar el puntero y mover el cursor a C
- **AND** se siguen distinguiendo A abierta, el cursor en C y la pregunta de B.

#### Scenario: Cambio de visibilidad
- **WHEN** se oculta B sin revisar mediante una búsqueda, se cambia de página y se vuelve a mostrar B tras actualizar la lista
- **THEN** su marca vuelve con B sin pasar a la fila que ocupó su posición
- **AND** la marca por sí sola no cambia el filtro, el orden, la página ni la correspondencia con el mapa.

#### Scenario: Destino inaccesible
- **WHEN** una entrada con aviso deja de ser accesible y no se puede activar
- **THEN** ninguna fila deshabilitada, cabecera o separador se ilumina ni se añade un destino artificial
- **AND** si la misma entrada vuelve a estar accesible sin haberse revisado, recupera su marca.

#### Scenario: Activación en un panel estrecho
- **WHEN** hay dos filas iluminadas de varias líneas y se pulsa la última línea de la primera y después se activa la segunda con Intro
- **THEN** cada acción abre su propia especificación y apaga únicamente su marca al abrirla
- **AND** cada fila conserva una sola parada de teclado y permite leer su título, estado y datos de Git en español e inglés.
