# Diseño del acceso web local

## Context

`panel/__main__.py` crea una instancia de `Trama`. En `panel/app.py`, esa instancia restaura pestañas, gestiona la selección y enlaza las sesiones de tmux. Arrancar otra aplicación Textual por visita perdería el estado que solo existe en memoria. El proyecto ya incluye `websockets` y el botón Conexiones usa un servicio bajo demanda en `panel/connections.py` para el protocolo remoto T1.

## Goals / Non-Goals

- **Objetivos.** Conservar una única fuente de estado y de eventos, mantener la terminal operativa con o sin navegador y permitir el uso sin conexión a Internet.
- **Fuera de alcance.** Publicar la interfaz en la red, ampliar T1, crear un servicio permanente, servir archivos del proyecto por HTTP o rediseñar la interfaz para móviles.

## Decisions

### Reservar el puerto al montar la aplicación

Iniciar una escucha asíncrona propia de la instancia desde `on_mount`. Pedir al sistema un puerto efímero con el puerto cero y conservar el socket abierto. Consultar primero una lista de puertos libres dejaría un intervalo en el que otra aplicación podría ocupar el elegido. No depender del inventario de F12.

Reservar el mismo puerto en las direcciones de bucle local disponibles para `localhost` (127.0.0.1 y ::1 donde proceda). Si hay colisión entre familias, liberar la reserva parcial y reintentar de forma acotada. Anunciar la dirección solo cuando sirva la página y admita el canal de la vista. Ante un fallo, retirar la disponibilidad y mantener el panel operativo.

En `on_unmount`, cancelar arranques pendientes, revocar permisos, cerrar conexiones y liberar la escucha aunque falle el cierre de otro servicio. Mantener el ciclo de vida de tmux y el de Conexiones independientes.

### Compartir la pantalla y los eventos de Textual

Servir una página con recursos incluidos en la instalación y un canal WebSocket del mismo origen. Un adaptador de la pantalla de Textual enviará primero las celdas visibles con sus estilos y cursor y después los cambios de cada repintado. Usar texto para las celdas y el fondo compatible de caracteres cuando corresponda. Evitar interpretar la salida de terminal como HTML o reenviar secuencias de control del escritorio.

La terminal fija las dimensiones de la cuadrícula. La página podrá desplazarse cuando falte espacio y traducirá el puntero a las coordenadas de la cuadrícula actual. Enviar pulsaciones y eventos del ratón al bucle de Textual una sola vez, respetando el foco y los diálogos existentes. Limitar los mensajes a eventos de interfaz válidos. Una API paralela para Git, agentes o tmux duplicaría la lógica y las comprobaciones de la aplicación.

### Autorizar el navegador sin añadir pasos al clic

La dirección visible será `http://localhost:<puerto>/`. Servir únicamente los recursos incluidos y exigir el destino exacto y el origen local esperado en la apertura del canal. Rechazar orígenes ausentes, nulos o ajenos en ese canal. Impedir la inclusión de la página en marcos externos. Un puerto aleatorio por sí solo no identifica al usuario del equipo.

- **Clic desde la terminal.** Entregar al navegador un permiso aleatorio de un uso y corta duración en el fragmento de la URL. Retirarlo del historial visible al cargar, canjearlo por el canal local y excluirlo de registros y mensajes. La ayuda y el aviso de fallo solo mostrarán la dirección pública de bucle local.
- **Dirección escrita a mano.** Mostrar una página inicial sin datos. Al solicitar acceso, identificar la petición con la misma referencia en navegador y terminal. Aceptar únicamente una confirmación introducida en la terminal para esa petición pendiente. Limitar las solicitudes y cancelar las rechazadas, caducadas o desconectadas.
- **Recarga.** Vincular el permiso de reanudación a esta ejecución y conservarlo únicamente durante la sesión de la pestaña en el navegador. Invalidarlo al salir de Trama. Evitar cookies compartidas entre puertos de localhost.

Mantener las autorizaciones locales separadas del gestor remoto. Nunca enviar la vista al destino de Tailscale Serve ni aceptar invitaciones T1 como permisos locales.

### Integrar el control en la barra

Añadir un botón de icono al extremo derecho de `#bar` con ayuda localizada mediante `panel/language.py`. Ajustar el espacio de las etiquetas y el nombre de rama en el cálculo de ancho y en `panel/style.tcss`. Conservar el acceso a Conexiones y su atajo Alt+C. Abrir la dirección con el lanzador de escritorio sin bloquear la interfaz, siguiendo el uso de `xdg-open` en `panel/workspace.py`. Si falla, invalidar el permiso de apertura y ofrecer la URL manual.

## Risks / Trade-offs

- **Navegador lento o desconectado** → Acotar la cola de cada vista y resincronizar con un cuadro completo sin retrasar la terminal ni repetir entradas.
- **Dos superficies sobre el mismo foco** → Ordenar los eventos en el bucle de la aplicación y descartar clics sobre una geometría obsoleta tras redimensionar.
- **Control de una sesión con acceso a datos locales** → Comprobar autorización antes del primer cuadro y de cada canal de entrada. Probar que una página ajena o una autorización antigua no permiten leer ni actuar.
- **Ambigüedad en la documentación remota** → Precisar en el README que la obligación de usar Tailscale para clientes web de `conexiones-remotas-tailscale` se refiere a otros dispositivos. Conservar su alcance y sus escenarios.

## Migration Plan

Incluir los recursos locales en la instalación desde el clon y en la copia de `scripts/install.sh`, que actualmente selecciona extensiones concretas de `panel/`. Comprobar ambos arranques sin descargas en el navegador. Para revertir, cerrar Trama y restaurar la versión anterior del programa. No se requieren migraciones de SQLite, cambios de red persistentes ni modificaciones de los proyectos.
