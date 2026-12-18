# acceso-web-local Specification

## Purpose

Permitir que la persona que trabaja en Trama abra y utilice esa misma instancia en un navegador de su equipo mientras la aplicación esté abierta.

## Requirements

### Requirement: Ofrecer una dirección local desde el arranque

Cada instancia de Trama debe (SHALL) ofrecer automáticamente la vista web en `http://localhost:<puerto>/` con un puerto libre y estable durante su ejecución, sin abrir el navegador por iniciativa propia ni exigir configuración, Internet o Tailscale.

#### Scenario: Acceso antes del primer clic
- **WHEN** se abre Trama sin proyectos, sin Internet y sin Tailscale y se escribe la dirección indicada en un navegador del mismo equipo
- **THEN** la dirección responde y permite acceder a Inicio tras autorizar el acceso local
- **AND** no ha hecho falta pulsar el icono, generar un código remoto ni arrancar otro programa servidor.

#### Scenario: Segunda instancia con puertos ocupados
- **WHEN** se inicia B mientras A ya sirve su vista en un puerto y otro programa ocupa otro
- **THEN** B utiliza un puerto distinto de ambos y las direcciones de A y B conducen cada una a su propia instancia
- **AND** el otro programa sigue atendiendo en su puerto original.

#### Scenario: Imposibilidad de escuchar en localhost
- **WHEN** el sistema impide reservar un puerto local
- **THEN** Trama sigue siendo utilizable en la terminal, indica en el idioma activo que el acceso web no está disponible y no ofrece una dirección inoperante.

### Requirement: Compartir la interfaz en curso

Trama debe (SHALL) mostrar en el navegador la interfaz interactiva de la instancia abierta. Las dos vistas deben reflejar los cambios de contexto y la actividad de la misma sesión sin duplicar pestañas de Trama, agentes ni procesos de terminal.

#### Scenario: Continuar una lectura
- **WHEN** se abre la vista web con un proyecto y una especificación seleccionados en la terminal
- **THEN** se ven la misma pestaña, el mismo documento y el idioma activo
- **AND** al seleccionar otro documento en el navegador la terminal refleja la selección y al volver al primero en la terminal el navegador se actualiza sin recargar.

#### Scenario: Sesión en curso
- **WHEN** se abre la web durante una sesión libre y se envía un texto de prueba desde el navegador
- **THEN** la sesión enfocada recibe el texto una sola vez y su respuesta se ve en ambas vistas
- **AND** al recargar la página se recupera esa misma sesión sin repetir el envío.

### Requirement: Reservar la vista para el equipo local

Trama debe (SHALL) limitar la vista al bucle local y autorizar el acceso a la instancia antes de mostrar su contenido o aceptar entradas. El clic en la terminal debe bastar para abrir la vista. Una visita manual sin autorización previa debe permitir confirmarla en la terminal.

#### Scenario: Visita manual desde un navegador nuevo
- **WHEN** se escribe la dirección local en un navegador sin autorización y se solicita acceso
- **THEN** la terminal permite aceptar o rechazar esa solicitud identificable y hasta entonces el navegador no ve datos de Trama ni puede operar sobre ella
- **AND** si se acepta, solo la solicitud elegida obtiene acceso y si se rechaza la vista continúa protegida.

#### Scenario: Intento desde otra red u otro sitio
- **WHEN** otro equipo intenta acceder al puerto por la IP de red de Trama o una página de otro origen intenta leer la vista o enviar entradas
- **THEN** el intento no obtiene contenido de la instancia ni ejecuta acciones, incluso con Tailscale conectado.

#### Scenario: Independencia de las conexiones remotas
- **WHEN** se abre la vista local mientras hay una invitación remota pendiente y después se pierde la conexión a Tailscale
- **THEN** la apertura local no consume la invitación ni añade un cliente remoto y la vista local sigue funcionando tras la desconexión.

### Requirement: Vincular el acceso a la ejecución de Trama

Trama debe (SHALL) mantener el acceso local al cerrar una pestaña del navegador y finalizarlo al salir de la aplicación, respetando la persistencia de las sesiones activas.

#### Scenario: Cerrar solo la pestaña web
- **WHEN** se cierra la última pestaña web y se vuelve a abrir la vista desde la terminal
- **THEN** la terminal ha seguido operativa y la misma dirección permite ver el estado actual de la instancia.

#### Scenario: Salir con una sesión activa
- **WHEN** se sale de Trama con F10 mientras la web está conectada y el servidor de sesiones mantiene una sesión
- **THEN** se desconecta la vista, el puerto queda libre y dejan de funcionar las autorizaciones de esa ejecución
- **AND** al volver a abrir Trama la sesión sigue siendo recuperable y la vista anterior no puede controlar la nueva instancia aunque se reutilice el puerto.
