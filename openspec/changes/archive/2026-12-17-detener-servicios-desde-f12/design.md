# Design

## Context

`panel/services.py` consulta `ss -H -lntup` y `docker ps` de forma independiente. Descarta los PID, omite el ID de Docker y dibuja dos bloques de texto. El filtro se aplica a una copia de la última lectura. `panel/workspace.py` activa la lectura periódica con el panel visible y `panel/app.py` permite recargarlo manualmente. El inventario puede incluir servicios ajenos al proyecto abierto.

## Goals / Non-Goals

- Vincular cada confirmación a un único destino comprobable, incluso si cambia el orden de las filas.
- Conservar la consulta sin permisos de control y la respuesta de la interfaz durante una parada.
- Mantener la operación en la interfaz local. No añadir control remoto, gestión de Compose, reinicios, cambios de red ni terminación de árboles de procesos.

## Decisions

### Selección y confirmación

Sustituir el texto de cada listado por filas enfocables con una acción accesible mediante teclado y clic. Conservar los dos bloques, sus estados vacíos, la recarga y los filtros. Ajustar los textos al ancho del panel y traducirlos en `panel/language.py`. Diferenciar «Liberar puerto» y «Detener contenedor» del botón × que oculta el panel.

Usar una pantalla modal de Textual con Cancelar como opción inicial. Capturar la identidad al abrirla y mostrar el alcance a partir del inventario completo. La posición de una fila puede variar con cada lectura. Si cambian el propietario o los puertos afectados, descartar la confirmación y permitir una nueva selección. Al cancelar, restaurar el foco por identidad.

### Procesos locales

Conservar protocolo, dirección, puerto y todos los PID detectados por `ss`, aunque coincidan sus nombres. Para una escucha local con un único responsable, comprobar el propietario y el instante de inicio en `/proc`, excluir la instancia actual y asociar la confirmación a un descriptor de proceso de Linux (`pidfd`). Volver a consultar la escucha y su propietario antes de enviar una sola señal `SIGTERM` mediante el descriptor. Cerrarlo al cancelar, terminar o fallar. Si no puede comprobarse la identidad, mantener la consulta y explicar la limitación.

Esta elección evita señalar un PID reutilizado. Una orden basada solo en el número de puerto podría alcanzar otros procesos, direcciones o protocolos. Si el proceso ignora la señal, informar del resultado sin escalar a `SIGKILL` ni solicitar privilegios.

### Contenedores y puertos publicados

Obtener el ID completo en `docker ps --no-trunc` y conservar los datos visibles. Comprobar el motor de Docker y el ID antes de ejecutar `docker stop` con argumentos separados y sin intérprete de órdenes. Usar la misma identidad para las acciones iniciadas desde cualquiera de los dos listados. El nombre puede reutilizarse. Si Docker aplica eliminación automática al salir, advertirlo al confirmar. Trama no enviará órdenes de borrado.

Para asociar una escucha a Docker, verificar que el motor es local y contrastar las publicaciones del host por dirección, protocolo y puerto externo mediante los datos de Docker. Un número coincidente por sí solo resulta insuficiente. Ante una atribución dudosa o un intermediario sin identificar, dejar esa escucha en consulta. Nunca enviar señales al motor ni a sus intermediarios. La ausencia de Docker permite seguir cerrando procesos locales independientes. La fila del contenedor funciona incluso sin una fila de escucha en `ss`.

### Ejecución y comprobación

Ejecutar las operaciones en segundo plano siguiendo el patrón de `Services.refresh_data`. Registrar el destino pendiente por proceso e inicio o por motor e ID, para bloquear duplicados incluso desde otro puerto. Limitar la espera de la orden y de la verificación. Al finalizar, solicitar una lectura nueva de ambas fuentes y descartar respuestas anteriores que lleguen tarde. Conservar el filtro activo y no reabrir el panel si se cerró.

Comprobar el resultado según el punto de entrada. Desde Docker comprobar que el ID ya no está activo. Desde un puerto publicado comprobar además si la escucha sigue ocupada. Si el contenedor se detuvo y otro proceso tomó el puerto, comunicar ambas cosas. Distinguir los errores de permisos, la ocupación persistente y la falta de una lectura concluyente. Una orden aceptada por sí sola no acredita la liberación.

## Risks / Trade-offs

- **Interrupción de otros servicios del mismo proceso** → mostrar los puertos conocidos incluso fuera del filtro y exigir confirmación antes de detener el responsable.
- **Cambios entre comprobación y parada** → revalidar inmediatamente antes de actuar, usar identidades estables y evitar reintentos automáticos. Un supervisor externo puede volver a ocupar el puerto.
- **Información insuficiente o soporte limitado de Linux** → explicar por fila cuándo solo se permite consultar. El resto de los recursos conserva sus controles.
- **Respuesta tardía de Docker** → mantener disponible el panel y permitir recargar para comprobar el estado antes de otro intento.
