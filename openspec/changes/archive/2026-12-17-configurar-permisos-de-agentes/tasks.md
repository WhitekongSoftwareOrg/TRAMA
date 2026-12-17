# Tasks

## 1. Preferencia local y configuración

- [x] 1.1 Añadir `full_permissions` a `Preferences` en `panel/preferences.py`. Probar en `tests/test_workspace.py` con un directorio temporal que la ausencia de archivo, una configuración anterior, el número 1 y la cadena «true» mantienen la opción desactivada y que ambos booleanos sobreviven al guardado y la recarga.
- [x] 1.2 Incorporar el control y la advertencia de alcance junto al selector de agente en F9 con traducciones en `panel/language.py`. Verificar con Textual en ambos idiomas que Guardar persiste la elección al cambiar de proyecto o agente y que Cancelar y Escape conservan el valor previo en memoria y en disco.
- [x] 1.3 Actualizar la sección de ajustes de `docs/manual.md` y comprobar que describe la activación, la desactivación, el alcance común y el riesgo de modificar archivos fuera del proyecto sin confirmación.

## 2. Inicio de clientes y compatibilidad

- [x] 2.1 Documentar en `README.md` la compatibilidad de Codex, Claude Code, OpenCode y Pi. Para cada uno, contrastar inicio y reanudación con la ayuda o documentación de la versión admitida y registrar el mecanismo nativo comprobado o la limitación concreta.
- [x] 2.2 Centralizar en `panel/agents.py` la elección de argumentos y variables por proceso. Verificar con las cuatro CLI simuladas en `tests/test_workspace.py` que cada combinación compatible usa su propio mecanismo, que Codex nunca recibe dos modos de aislamiento y que desactivar recupera exactamente el arranque habitual.
- [x] 2.3 Conectar la preferencia de `panel/app.py` a las sesiones libres, propuestas, modificaciones y desarrollos. Comprobar en `tests/test_inputs.py` y `tests/test_trama.py` que se conservan directorio, instrucciones de cada fase, adjuntos y orden de argumentos, incluido `--prompt` de OpenCode.
- [x] 2.4 Mostrar el aviso traducido ante una operación incompatible. Simular una versión sin soporte y otra que rechace el arranque para verificar, respectivamente, un único inicio habitual con aviso y un diagnóstico visible sin reintento ni respuestas automáticas.
- [x] 2.5 Comprobar en `tests/test_baseline.py` y `tests/test_sessions.py` con la opción activa que R mantiene `--sandbox read-only` y que F5 no recibe opciones ni variables de permisos. Corregir en el manual la descripción del aislamiento de Codex para distinguir el modo habitual del opcional.

## 3. Historial y procesos activos

- [x] 3.1 Integrar la decisión de permisos en `panel/history.py`, `panel/recent.py` y `Tmux.resume`. Probar en `tests/test_history.py` con conversaciones ficticias de los cuatro clientes que se usa el cliente original, la preferencia actual y el identificador o archivo correcto, incluso si cambia el agente predeterminado.
- [x] 3.2 Verificar con una sesión tmux simulada que cambiar la opción y volver por el historial o por D conserva el proceso vivo sin otro arranque. Documentar en `docs/manual.md` la diferencia entre reconectar y reanudar con un proceso nuevo.

## 4. Comprobación integrada

- [x] 4.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y repetir con `TRAMA_TEST_TMUX=1` usando proyectos temporales, un servidor tmux aislado y ejecutables simulados. Comprobar que dos aperturas consecutivas tras activar la opción y una tercera tras desactivarla registran los permisos esperados sin modificar la configuración de los clientes.
- [x] 4.2 Ejecutar `openspec validate configurar-permisos-de-agentes --strict` y verificar que el delta de `agentes` supera la validación y conserva el escenario «Cambio de agente predeterminado».
