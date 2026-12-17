# Tareas de acceso web local

## 1. Disponibilidad por instancia

- [ ] 1.1 Añadir el servicio local al montaje de Trama y probar en `tests/test_web_local.py` que dos instancias con directorios temporales distintos reciben puertos diferentes, respetan un tercero ocupado y solo escuchan en bucle local.
- [ ] 1.2 Gestionar la reserva parcial, los errores de escucha y la salida durante el arranque. Simular una colisión y un fallo permanente y comprobar que el panel responde, no anuncia puertos inválidos y libera las reservas parciales.
- [ ] 1.3 Vincular el cierre a la salida de la aplicación. Probar que cerrar el último cliente conserva el puerto y que F10 desconecta a los clientes y permite volver a reservarlo, sin afectar a la otra instancia.

## 2. Autorización en el equipo local

- [ ] 2.1 Validar el destino, el origen y las rutas del servicio. Comprobar que un origen ajeno, nulo o ausente no abre el canal y que las peticiones sin permiso no reciben datos ni generan entradas.
- [ ] 2.2 Añadir permisos de apertura de un uso y reanudación por pestaña. Probar con un reloj simulado el rechazo de permisos caducados, reutilizados, de otra instancia o de una ejecución anterior y comprobar que no aparecen en los registros.
- [ ] 2.3 Implementar la solicitud manual y la confirmación en la terminal en español e inglés. Abrir dos solicitudes de prueba, aceptar solo una y verificar que la otra sigue sin acceso y que la web no puede confirmar solicitudes.
- [ ] 2.4 Probar con el servicio remoto simulado de `tests/test_connections.py` que la vista local funciona sin Tailscale, no consume una invitación T1 ni crea una fila en Conexiones y sobrevive a la pérdida de la red privada.

## 3. Interfaz compartida

- [ ] 3.1 Servir la página y representar la pantalla actual y sus actualizaciones. Con dos documentos ficticios, verificar que se conserva la selección inicial y que la vista refleja los cambios de documento, idioma y tamaño sin recargar.
- [ ] 3.2 Enrutar teclado y ratón al foco de Textual. Con un agente simulado, comprobar que el texto de prueba llega una sola vez, que la respuesta aparece en ambas vistas y que recargar no duplica procesos ni entradas.
- [ ] 3.3 Limitar la cola de actualizaciones y resincronizar la vista. Simular un lector lento y verificar que la terminal sigue respondiendo y que el lector recupera la pantalla vigente.
- [ ] 3.4 Incluir los recursos web en `scripts/install.sh`. Verificar desde un clon preparado y una instalación en una cuenta de prueba que la página carga sin recursos externos y sin errores de archivos ausentes.

## 4. Apertura desde la barra superior

- [ ] 4.1 Añadir el icono, sus estados y la ayuda localizada en la barra superior. Ampliar las pruebas de Textual para Inicio, proyecto con rama larga y sesión libre en ambos idiomas, de 110 a 48 columnas y de vuelta, comprobando que siguen accesibles Base, actualización, Conexiones y Ajustes cuando corresponda.
- [ ] 4.2 Conectar el botón al navegador predeterminado. Con el lanzador simulado, comprobar cero aperturas al iniciar o con el servicio inactivo, una por clic o activación con teclado y el mismo puerto en aperturas sucesivas.
- [ ] 4.3 Simular un lanzador ausente o fallido y comprobar que el aviso traducido ofrece la dirección manual sin secretos y mantiene la selección de trabajo.
- [ ] 4.4 Documentar en el README el icono, la apertura manual y el cierre. Revisar que una persona pueda seguir el flujo local sin instalar Tailscale y que se mantengan las instrucciones para clientes remotos.

## 5. Comprobación integrada

- [ ] 5.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y repetir con `TRAMA_TEST_TMUX=1`. Verificar que pasan las pruebas nuevas y las de barra superior, conexiones y sesiones con datos temporales y agentes simulados.
- [ ] 5.2 En una cuenta de prueba sin Tailscale, iniciar dos instancias A y B con directorios `XDG_DATA_HOME` temporales distintos y proyectos ficticios. Entrar manualmente en A antes del primer clic y abrir B con un clic. Confirmar que cada navegador muestra el proyecto correcto y que navegar en B solo actualiza la terminal de B.
- [ ] 5.3 Con una sesión de tmux de prueba en B, cerrar y reabrir la pestaña web, salir con F10 y reiniciar B. Verificar que se recupera la sesión, la conexión anterior queda invalidada y A sigue disponible en su dirección original.
