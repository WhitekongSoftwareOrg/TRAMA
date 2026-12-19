# Conexiones remotas a Trama

## Purpose

Permitir que aplicaciones Android y web se conecten a una instancia abierta de Trama mediante un código y que la persona en la terminal pueda consultar quién está conectado.

## ADDED Requirements

### Requirement: Limitar el acceso remoto a Tailscale

Trama debe (SHALL) aceptar conexiones remotas solo por un canal cifrado entre dispositivos autorizados de la misma red privada de Tailscale (tailnet). El uso local debe seguir disponible sin Tailscale.

#### Scenario: Uso exclusivamente local
- **WHEN** se abre Trama y se consulta Conexiones sin generar un código
- **THEN** se puede trabajar en local y Trama no abre ningún servicio de red para clientes remotos.

#### Scenario: Tailscale ausente o desconectado
- **WHEN** se solicita un código sin Tailscale instalado o sin conexión a la red privada
- **THEN** Trama indica si hay que instalar o conectar Tailscale, permite reintentar y no emite ningún código.

#### Scenario: Acceso privado no disponible
- **WHEN** no se puede establecer el canal privado cifrado o verificar su aislamiento
- **THEN** Trama explica el problema y no genera el código ni habilita una ruta alternativa por la red local o Internet.

#### Scenario: Dispositivo ajeno o sin permiso
- **WHEN** un dispositivo fuera de la misma tailnet o bloqueado por su política de acceso intenta usar un código vigente, incluso desde la misma wifi
- **THEN** no obtiene una conexión ni consume la invitación.

### Requirement: Identificar la instancia con un solo código

Trama debe (SHALL) ofrecer «Generar código» en Conexiones y entregar un único código que permita a un cliente Android o web localizar y autenticar la conexión con esa instancia sin introducir aparte el equipo, la IP ni el puerto.

#### Scenario: Android elige entre dos instancias
- **WHEN** hay dos instancias A y B accesibles en la misma tailnet y un cliente Android autorizado introduce únicamente el código que muestra B
- **THEN** el cliente recibe la confirmación y el identificador de B visible en su panel
- **AND** solo B registra la conexión.

#### Scenario: Conexión desde el navegador
- **WHEN** una aplicación web en un navegador de un dispositivo autorizado usa solo un código vigente
- **THEN** puede establecer el canal y recibir la misma confirmación que Android sin instalar una extensión, enumerar equipos ni desactivar la validación del certificado.

### Requirement: Proteger los códigos de conexión

Trama debe (SHALL) emitir códigos impredecibles de un uso, válidos durante cinco minutos desde su emisión y vinculados a la instancia que los generó. Debe mostrar su vigencia y evitar guardar el secreto en registros, historial o almacenamiento persistente.

#### Scenario: Sustitución de una invitación
- **WHEN** se genera un segundo código con el primero pendiente
- **THEN** el primero deja de funcionar, se muestra el nuevo con su tiempo restante y las conexiones establecidas se mantienen.

#### Scenario: Código ausente, erróneo, de otra instancia o caducado
- **WHEN** un cliente de la misma tailnet omite el código, lo altera, lo presenta a otra instancia o intenta usarlo transcurridos cinco minutos
- **THEN** Trama rechaza el intento sin mostrar el secreto en el error ni añadir una conexión activa.

#### Scenario: Dos clientes usan el mismo código
- **WHEN** dos clientes autorizados presentan simultáneamente la misma invitación válida
- **THEN** solo uno establece la conexión, el código deja de mostrarse como vigente y cualquier reutilización posterior falla.

### Requirement: Consultar conexiones activas

Trama debe (SHALL) mostrar en Conexiones las conexiones autenticadas de la instancia, independientemente de la pestaña activa. Cada fila debe distinguir la conexión e indicar el tipo de cliente declarado, sin mostrar secretos.

#### Scenario: Sin clientes
- **WHEN** se abre Conexiones sin clientes autenticados, aunque haya un código pendiente
- **THEN** el panel indica que no hay conexiones activas y ofrece generar un código.

#### Scenario: Móvil y navegador conectados a la vez
- **WHEN** Android y web se conectan con códigos distintos y se cambia de proyecto
- **THEN** el panel muestra ambas conexiones con identificadores diferentes
- **AND** al desconectarse el móvil desaparece solo su fila sin reiniciar Trama.

### Requirement: Restringir el alcance del canal

Trama debe (SHALL) limitar el intercambio remoto a establecer la conexión, identificar la instancia, comprobar que el canal sigue activo y cerrarlo.

#### Scenario: Solicitud de datos u órdenes
- **WHEN** un cliente conectado solicita archivos, credenciales, historial, adjuntos, contenido de sesiones o la ejecución de una orden
- **THEN** Trama rechaza la operación sin revelar datos locales ni ejecutar acciones.

### Requirement: Vincular el servicio a la ejecución de Trama

Trama debe (SHALL) cerrar el acceso remoto e invalidar las invitaciones al salir de la aplicación o perder la conexión a Tailscale, sin alterar la persistencia de las sesiones locales.

#### Scenario: Salida y reapertura
- **WHEN** se sale con F10 con un cliente conectado, un código pendiente y una sesión de tmux activa
- **THEN** se cierra el canal y el servicio deja de aceptar conexiones
- **AND** al reabrir Trama la sesión local sigue siendo recuperable si tmux sigue activo y el código anterior resulta inválido.

#### Scenario: Pérdida de la red privada
- **WHEN** Trama detecta la desconexión de Tailscale
- **THEN** elimina las conexiones activas e indica la pérdida de acceso en el panel
- **AND** al recuperar la red se necesita un código nuevo.

### Requirement: Explicar el acceso opcional en el README

El README del proyecto debe (SHALL) indicar que Tailscale es opcional para trabajar en local y obligatorio para conectarse desde Android o la web.

#### Scenario: Preparar la primera conexión
- **WHEN** una persona que no tiene Tailscale consulta los requisitos del README
- **THEN** encuentra cómo instalarlo y conectarlo en el ordenador y el dispositivo cliente, comprobar la misma tailnet y los permisos necesarios, mantener Trama abierta y usar Conexiones para generar e introducir el código en un cliente compatible
- **AND** puede identificar cuándo debe solicitar otro código y qué ocurre al cerrar Trama.
