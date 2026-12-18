# Tareas

## 1. Detección, selección y documentación

- [x] 1.1 Incorporar `agy` al catálogo y a los controles que muestran el cliente. En `tests/test_workspace.py` y `tests/test_sessions.py`, usar un PATH aislado para comprobar `agy` como único cliente, junto a los cuatro existentes y ausente aunque haya un ejecutable `gemini`; comprobar los selectores en español e inglés, el orden de alternativas, la persistencia independiente de F9 y de sesiones libres, y el error sin sustitución si se retira `agy` antes de confirmar.
- [x] 1.2 Documentar en `README.md` el ejecutable opcional, cómo comprobar que está en PATH, la autenticación nativa, el alcance interactivo y las limitaciones de reanudación. Verificar que se distingue la conversación para programar de ejecutar un Job, y que las instrucciones enlazan a la documentación oficial sin hacer `agy` obligatorio.

## 2. Sesiones interactivas y autorización

- [x] 2.1 Adaptar el arranque en tmux. Con un `agy` simulado que registre directorio y argumentos, cubrir en las pruebas de sesiones y de fases el arranque sin mensaje y los flujos N, M, D, conflictos, incidencias y «Programar tarea». Comprobar un único arranque por acción, la carpeta correcta y la entrega literal del mensaje inicial multilínea con rutas de adjuntos que contengan espacios.
- [x] 2.2 Integrar la preferencia de permisos en arranque y reanudación. Con ayuda y rechazos simulados, comprobar que el modo nativo solo se solicita con F9 activado y compatibilidad verificada, que una versión incompatible conserva los permisos habituales con aviso localizado y que el rechazo queda visible sin segundo arranque. Verificar que R sigue en Codex de solo lectura y que F5 y Jobs no heredan opciones ni autorización.
- [x] 2.3 Reutilizar el canal y las guías locales en los flujos que ya los ofrecen. Añadir a `tests/test_agent_control.py` casos con un directorio aislado y `agy` simulado que comprueben las rutas de guía y CLI, el alcance de planificación y la ausencia de ampliación automática de permisos ante bloqueo o falta de asociación.

## 3. Historial y reanudación

- [x] 3.1 Implementar lectura de metadatos compatibles de `agy` y asociación exacta entre terminal e hilo. Verificar en `tests/test_history.py` con datos sintéticos que Inicio y F3 conservan búsqueda, filtro y deduplicación, que dos hilos simultáneos en la misma carpeta no se confunden y que los datos inválidos no afectan a otros clientes. Confirmar con datos aislados que la lectura no modifica el historial ni la configuración de Antigravity.
- [x] 3.2 Implementar reanudación exacta con las preferencias vigentes. Comprobar en `tests/test_history.py` que F3 reutiliza una terminal viva y que, si termina, usa el ID exacto con `agy` aunque se cambie F9. Cubrir un worktree conservado y otro eliminado, la CLI ausente y el hilo inaccesible; verificar que nunca se abre el último hilo ni se concede control local sin una asociación verificada.

## 4. Comprobación integrada en Linux

- [x] 4.1 Con una versión compatible de `agy` y un proyecto temporal sin datos privados, abrir una sesión libre y otra con mensaje inicial; comprobar escritura, pegado y redimensionado en tmux. Registrar la versión probada, salir y volver a Trama para comprobar recuperación de una terminal viva; cerrar una sesión y reanudar su hilo exacto desde F3. Verificar también que la ausencia de `agy` no impide usar Trama con un cliente anterior.

### Resultado parcial de 4.1 en Linux

Con `agy` 1.5.30, un HOME aislado y un proyecto temporal vacío, Trama abrió en tmux una sesión libre y otra con mensaje inicial. Ambas mostraron la solicitud nativa de acceso de Google o SSO. Se comprobó el redimensionado y, tras salir con F10 y volver a abrir Trama, la recuperación de las dos terminales y la coincidencia del PID al enfocar la segunda. En un PATH sin `agy`, Pi abrió su interfaz en el mismo proyecto.

La persona responsable acepta el cierre de 4.1 con la comprobación parcial. El ensayo se detuvo antes de elegir un método de acceso. Quedaron sin verificar en una conversación autenticada la recepción del mensaje inicial, la escritura, el pegado, el redimensionado y la reanudación del mismo ID desde F3.
