# Tasks

## 1. Panel de Inicio de escritorio

- [x] 1.1 Reorganizar `home` en GPUI con recientes, selector y Clonar arriba y sesiones debajo. Probar con un perfil temporal vacío y después con dos proyectos que las listas vacías mantienen las acciones y cada fila abre la ruta correcta.
- [x] 1.2 Conservar la navegación de `Folders` y la clonación. Ejecutar `cargo test -p trama search_and_navigate` y verificar en una carpeta temporal con Lumbre/ y Lumbre.txt que solo se ofrece el directorio. Simular la clonación para comprobar cancelación, destino ocupado y apertura tras éxito.
- [x] 1.3 Adaptar el panel al espacio disponible. Comparar 1280 × 800 y 640 × 480 en español e inglés, recorrer todos los controles con teclado y ratón y comprobar centrado, selección, desplazamiento y acceso a la barra global. Actualizar el recorrido de Inicio del manual con los controles comprobados.

## 2. Sesiones dentro del panel

- [x] 2.1 Conectar un campo independiente al historial. Probar con siete registros ficticios ordenados que «revision LUMBRE» encuentra el séptimo, «inexistente» deja la lista vacía y limpiar recupera los seis recientes sin cambiar el selector.
- [x] 2.2 Enrutar las teclas según el foco y compartir la recuperación de sesiones. Simular un hilo vivo y su registro guardado, verificar una única fila y una sola reanudación por clic o Intro y comprobar que Intro sin resultados no abre nada.
- [x] 2.3 Aislar el diálogo F3 y documentar ambos accesos en el manual. Abrir F3, cambiar de cliente, cerrar y verificar que se restauran el foco y los resultados del panel.

## 3. Banda y legibilidad

- [x] 3.1 Generar la cinta azul hielo con media torsión, cuadrícula y bordes discontinuos. Probar con reloj controlado que los extremos encajan con el ancho invertido, que fases intermedias difieren y que un periodo completo devuelve la misma imagen sin salto en la unión.
- [x] 3.2 Sustituir la franja y la rotación de GPUI por el fondo de Inicio. Comprobar sin red durante al menos dos ciclos y más de veinte segundos que no reaparecen escenas y que al abrir un proyecto cesan los repintados de la banda y al volver con F1 se reanudan una sola vez.
- [x] 3.3 Ajustar el relleno translúcido por tema. Medir al menos 4,5 a 1 para texto normal sobre los extremos de luminancia compuestos y comprobar que el movimiento se percibe en los huecos sin interceptar clics ni alterar el foco al escribir o redimensionar.
- [x] 3.4 Actualizar la sección de fondos de `docs/manual.md` y verificar que distingue el bucle de escritorio de la rotación de terminal y que la diferencia queda recogida en la revisión de paridad de Rust.

## 4. Comprobación integrada

- [x] 4.1 Ejecutar `cargo test -p trama` con datos de prueba aislados y repetir en GPUI el recorrido Inicio → proyecto → F1 → búsqueda → sesión. Comprobar que no aparecen duplicados ni se pierden controles y ejecutar `openspec validate inicio-con-banda-de-moebius --strict`.
