# Tareas para conectar clientes externos

## 1. Invitaciones por instancia

- [x] 1.1 Crear el gestor en memoria y el formato de código versionado descrito en el diseño. Probar en `tests/test_connections.py` que, con dos instancias simuladas y puertos distintos, el código de B basta para elegir B y A lo rechaza.
- [x] 1.2 Implementar generación aleatoria, sustitución y consumo atómico. Con reloj simulado, comprobar invitaciones distintas a los 299 y 300 segundos, secreto alterado, regeneración y dos canjes simultáneos con un solo éxito.
- [x] 1.3 Documentar el formato y el intercambio para clientes compatibles con datos ficticios. Verificar que se puede deducir el destino sin campos adicionales y que el secreto queda fuera de la URL.

## 2. Transporte privado y autenticación

- [x] 2.1 Incorporar el soporte WebSocket asíncrono a `pyproject.toml` y `uv.lock`. Comprobar la instalación con `uv sync --frozen` en un entorno aislado con Python 3.11.
- [x] 2.2 Preparar Tailscale Serve bajo demanda y comprobar el destino privado antes de emitir el código. Simular ausencia de la CLI, desconexión, HTTPS deshabilitado, permisos insuficientes, puerto ocupado y conflicto con Funnel. Verificar que no se genera código ante un fallo ni se modifica una ruta ajena.
- [x] 2.3 Validar la procedencia en la misma tailnet y el primer mensaje de autenticación. Probar el rechazo de un par externo compartido, cabeceras falsificadas, origen web inválido, secreto ausente y peticiones excesivas sin consumir una invitación válida.
- [x] 2.4 Implementar la confirmación y el seguimiento de canales. Con dos clientes de prueba, verificar los identificadores, la desconexión independiente y la retirada de un cliente que deja de responder.
- [x] 2.5 Limitar mensajes y operaciones al contrato de conexión. Enviar solicitudes de archivos, historial y órdenes ficticias, comprobar que no se ejecutan y buscar el secreto de prueba en errores, trazas y datos persistidos para confirmar su ausencia.
- [x] 2.6 Añadir a Requisitos del README la instalación opcional de Tailscale, la preparación de ambos dispositivos y los requisitos de Serve, HTTPS y permisos. Comprobar que se distingue el uso local del acceso remoto desde Android o la web.

## 3. Integración en la terminal

- [x] 3.1 Vincular el gestor a la aplicación en `panel/app.py`. Probar que iniciar Trama y abrir el panel no crean una escucha, y que caducar sin clientes, salir durante el arranque, perder Tailscale o cerrar con F10 liberan los recursos propios e invalidan el código.
- [x] 3.2 Añadir Conexiones a la barra superior y adaptar `panel/style.tcss`. Con Textual y los anchos de `tests/test_base.py`, comprobar acceso por teclado y ratón desde inicio, proyecto y sesión libre, incluida una rama larga a 48 columnas, y recuperación del foco con Esc.
- [x] 3.3 Mostrar el identificador de instancia, el estado vacío, los clientes, la generación de código, la vigencia y los errores con reintento. Traducir en `panel/language.py` y comprobar en español e inglés que los cambios de pestaña conservan la lista y los códigos usados o caducados desaparecen.
- [x] 3.4 Completar el README con el recorrido desde Conexiones, el uso de un código por cliente y las condiciones de cierre. Contrastar las instrucciones con las etiquetas del diálogo y verificar que no se presupone que Trama incluya las aplicaciones cliente.

## 4. Comprobaciones de integración

- [x] 4.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -p 'test_connections.py' -v` con directorios temporales, Tailscale simulado y sin credenciales reales. Repetir con `.venv/bin/python -m unittest discover -s tests -v` y comprobar que la suite completa pasa sin Tailscale instalado.
- [x] 4.2 En una tailnet de prueba, abrir dos instancias con datos ficticios. Usar un cliente de prueba desde Android y un navegador desde un origen HTTPS con dos códigos de B. Comprobar que solo B muestra dos filas, que desconectar uno conserva el otro y que un equipo fuera de la tailnet no puede entrar con un código válido.
- [x] 4.3 Interrumpir Tailscale, reconectar con un código nuevo y salir con F10 mientras queda una invitación pendiente. Verificar que se cierran los canales, no queda una ruta de Trama disponible y, al reabrir, solo se recupera la sesión local de tmux de prueba.

### Alcance de la verificación

El usuario aceptó el cierre de 4.2 y 4.3 con las comprobaciones disponibles. Se verificaron dos rutas privadas distintas, la pérdida de Serve, la renovación del código, la retirada de la ruta propia con F10 y la recuperación de tmux. El usuario confirmó la conexión móvil. Quedaron sin verificar en la red real la conexión simultánea de Android y web, la desconexión independiente, el rechazo desde un equipo externo y la interrupción de Tailscale con un cliente activo.

Pasaron las pruebas de conexiones y las opcionales de tmux. La suite general registró un error en `test_base_selector` al reabrir el proyecto.
