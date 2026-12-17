# Tasks

## 1. Preferencias locales y configuración

- [x] 1.1 Ampliar la carga y el guardado en `panel/preferences.py`. Probar en `tests/test_workspace.py` con un directorio temporal sin ajustes, con `{"tool":"pi"}` y con cuatro elecciones distintas. Verificar que cambiar una conserva las demás tras recargar.
- [x] 1.2 Resolver el arnés de cada modo según la tabla del diseño. Simular instalaciones completas, parciales y vacías y comprobar que las elecciones inválidas se recuperan en el orden previsto sin afectar a las válidas.
- [x] 1.3 Incorporar los cuatro selectores y sus traducciones en F9. Probar en español e inglés con Textual que permiten repetir agentes, funcionan con teclado en una terminal pequeña, se desactivan sin CLI y respetan Guardar, Cancelar, Escape y los permisos comunes.
- [x] 1.4 Actualizar la sección de ajustes del README y comprobar que los nombres de los cuatro usos coinciden con la interfaz y explican cómo se conserva la elección anterior.

## 2. Sesiones libres, planificación y desarrollo

- [x] 2.1 Aplicar la elección de sesiones libres en `open_independent`. Verificar en `tests/test_sessions.py` los dos accesos, los destinos y el agente registrado. Comprobar que R mantiene Codex de solo lectura y F5 abre la shell.
- [x] 2.2 Usar el arnés de planificación en N y M y el de desarrollo en D. Verificar en `tests/test_trama.py` con clientes simulados distintos que la etiqueta de envío, la preparación de OpenSpec, el ejecutable y el registro corresponden a su fase y que se conservan instrucciones, adjuntos, permisos y copia de trabajo.
- [x] 2.3 Comprobar el ejecutable al lanzar cada modo. Retirarlo del PATH de prueba después de cargar los ajustes y verificar que se informa del fallo sin proceso alternativo ni sesión registrada.
- [x] 2.4 Mantener la asociación al retomar conversaciones. Probar en `tests/test_trama.py` y `tests/test_history.py` que cambiar F9 y pulsar D reutiliza el desarrollo vivo y que F3 reanuda con el cliente original y los permisos actuales.
- [x] 2.5 Actualizar el recorrido del README con un ejemplo de planificación y desarrollo con clientes distintos y verificar que puede seguirse sin volver a F9 entre N y D.

## 3. Asistencia con conflictos de Git

- [x] 3.1 Usar la preferencia de conflictos en el botón de `ConflictDialog` y al abrir la conversación. Probar en `tests/test_reviews.py` con una PR simulada que etiqueta, proceso y registro coinciden y que el mensaje incluye la comparación y pide esperar instrucciones.
- [x] 3.2 Verificar con revisiones locales de ejemplo que comprobar, cancelar, obtener un resultado limpio o fallar la comparación no inicia agentes. Comprobar que la simulación funciona sin CLI de agente y deja intactos el índice y los archivos.
- [x] 3.3 Documentar en el README la elección de F9 para conflictos y comprobar que el ejemplo distingue «Comprobar conflictos» de «Abrir con…».

## 4. Comprobación integrada

- [x] 4.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` desde la raíz con las dependencias instaladas. Verificar que pasa la suite, incluido un recorrido aislado con dos proyectos temporales, tmux y proveedor simulados y cuatro CLI ficticias. Guardar Pi, Claude Code, Codex y OpenCode en ese orden, reiniciar y comprobar en el segundo proyecto que Ctrl+N, N/M, D y la apertura explícita tras una comparación usan respectivamente esos clientes.
- [x] 4.2 Ejecutar `openspec validate configurar-arneses-por-uso --strict` y verificar que el cambio supera la validación sin avisos.
