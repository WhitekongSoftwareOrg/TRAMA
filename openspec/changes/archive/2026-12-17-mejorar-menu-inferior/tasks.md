# Tasks

## 1. Iconos y etiquetas

- [x] 1.1 Componer en `panel/app.py` las etiquetas de los cinco botones a partir de sus traducciones y destacar las teclas. Verificar que cada icono es distinto, ocupa una celda y resulta legible con JetBrains Mono estándar.
- [x] 1.2 Ampliar `InterfaceTests` en `tests/test_trama.py` con un proyecto, un cambio y una base de datos temporales, simulando las sesiones. Comprobar a 120 columnas el orden de las acciones, las dos vistas de F2 y el paso de español a inglés sin duplicar iconos. Verificar que en Inicio solo queda F3 junto a la ayuda y el crédito.

## 2. Distribución y estados visuales

- [x] 2.1 Ajustar el espacio de `#footer` en `panel/app.py` y `panel/style.tcss`. Añadir una prueba de Textual que redimensione la conversación de 120 a 80, 60 y 120 columnas en ambos idiomas y compruebe una sola fila, separación entre botones, iconos y atajos completos y recuperación de los nombres y la ayuda.
- [x] 2.2 Aplicar los colores del tema y diferenciar selección, foco y puntero. Verificar con servicios simulados que al abrir y cerrar Archivos y Servicios el realce de selección sigue al panel visible y persiste al mover el foco o el puntero.
- [x] 2.3 Probar con el piloto de Textual las pulsaciones sobre icono, tecla y nombre desde la misma vista inicial para cada botón. Comprobar una única invocación de la acción correspondiente a F2, F3, F4, F7 o F12 y repetir sobre los iconos en modo compacto.

## 3. Comprobación integrada

- [x] 3.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` desde la raíz y comprobar que las pruebas del menú y las existentes de navegación, sesiones y paneles pasan sin errores.
