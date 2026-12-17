# Puertos y contenedores

## Purpose

Encontrar servidores de desarrollo y consultar contenedores sin abandonar el proyecto.

## Requirements

### Requirement: Filtrar por desarrollo

Trama debe (SHALL) mostrar inicialmente puertos habituales de desarrollo mediante F12. Trama debe (SHALL) presentar Desarrollo y Todos como pestañas e indicar qué filtro está aplicado a la lista de puertos.

#### Scenario: Servidor web junto a un servicio del sistema
- **WHEN** se detectan los puertos 22, 3000 y 5173
- **THEN** el filtro Desarrollo incluye 3000 y 5173 y oculta 22.

#### Scenario: Alternar filtros sin perder la vista de contenedores
- **WHEN** con los puertos 22, 3000 y 5173 y un contenedor visible se abre Servicios por primera vez, se pulsa Todos y se vuelve a Desarrollo
- **THEN** Desarrollo aparece activa al inicio y al final, y solo mientras Todos está activa se ven los tres puertos
- **AND** el contenedor sigue visible y el panel permanece abierto.

### Requirement: Consultar todos los puertos

Trama debe (SHALL) mostrar los puertos TCP y UDP disponibles para el usuario al elegir Todos.

#### Scenario: Desactivar el filtro inicial
- **WHEN** la persona cambia el filtro anterior a Todos
- **THEN** el puerto 22 se añade a la vista.

### Requirement: Mantener los contenedores

Trama debe (SHALL) mostrar nombre, imagen, estado y puertos publicados de los contenedores que devuelve Docker.

#### Scenario: Docker durante el filtrado
- **WHEN** se cambia de filtro de puertos con Docker activo
- **THEN** la lista de contenedores sigue visible.

### Requirement: Degradar por servicio

Trama debe (SHALL) consultar de forma independiente los puertos y Docker.

#### Scenario: Equipo sin Docker
- **WHEN** el cliente Docker no está instalado
- **THEN** los puertos continúan disponibles y se informa de la ausencia del cliente.

### Requirement: Confirmar la detención desde Servicios

Trama debe (SHALL) ofrecer «Liberar puerto» y «Detener contenedor» en las filas correspondientes de Servicios (F12), por teclado y ratón, en español e inglés. Debe exigir confirmación explícita de un único proceso o contenedor e indicar los demás puertos conocidos que podrían cerrarse, incluso si el filtro los oculta.

#### Scenario: Proceso con dos puertos
- **WHEN** se solicita por teclado liberar 127.0.0.1:3000 TCP en Desarrollo y el mismo proceso escucha en 62000 TCP
- **THEN** la confirmación muestra dirección, protocolo, puerto, nombre del proceso y PID
- **AND** advierte que se detendrá el proceso completo y que también puede cerrarse 62000, sin ejecutar aún la acción.

#### Scenario: Cancelar desde el panel
- **WHEN** se pulsa con el ratón la acción de un contenedor y se elige Cancelar o se pulsa Esc
- **THEN** no se envía ninguna orden de detención y se vuelve a Servicios con el mismo filtro y el foco en la fila si sigue presente.

### Requirement: Liberar un puerto local

Trama debe (SHALL) permitir solicitar la terminación ordenada del proceso local que mantiene abierto el puerto TCP o UDP elegido, con los permisos del usuario y sin forzar su salida. Debe distinguir las escuchas por dirección, protocolo y número de puerto.

#### Scenario: Dos protocolos con el mismo número
- **WHEN** dos procesos distintos usan 127.0.0.1:3000, uno por TCP y otro por UDP, y se confirma liberar el TCP
- **THEN** solo el proceso TCP recibe la solicitud de terminación
- **AND** cuando deja de escuchar, la fila TCP desaparece y la UDP permanece disponible.

#### Scenario: Puerto UDP fuera del filtro de desarrollo
- **WHEN** se confirma liberar 62000 UDP en Todos con Docker ausente y el proceso abandona el puerto
- **THEN** Trama confirma la liberación, retira esa fila y mantiene seleccionado Todos.

### Requirement: Detener un contenedor activo

Trama debe (SHALL) permitir detener individualmente un contenedor desde su fila o desde una escucha atribuida inequívocamente a una publicación local de ese contenedor. Debe mostrar su nombre, identificador y puertos publicados antes de confirmar. La acción se limita a solicitar la parada del contenedor, sin ordenar el borrado de contenedores, imágenes o volúmenes.

#### Scenario: Contenedor sin puertos publicados
- **WHEN** se confirma detener el contenedor activo «worker» sin puertos publicados mientras «web» sigue activo
- **THEN** solo se solicita la parada de «worker» y, tras verificarla, desaparece de los activos mientras «web» sigue visible.

#### Scenario: Contenedor con eliminación automática
- **WHEN** se solicita detener un contenedor configurado para que Docker lo elimine al salir
- **THEN** la confirmación advierte de esa consecuencia antes de permitir la parada.

#### Scenario: Liberar un puerto publicado por Docker
- **WHEN** se elige liberar 8080 TCP publicado por «web» que también publica 8443 TCP
- **THEN** se pide confirmar la parada de «web» con ambos puertos visibles
- **AND** al confirmar se solicita la parada de ese contenedor una sola vez, sin terminar el intermediario de red ni el motor Docker
- **AND** tras la parada se actualizan ambos listados y se mantienen las escuchas que sigan presentes.

### Requirement: Proteger la identidad del recurso seleccionado

Trama debe (SHALL) comprobar justo antes de actuar que el recurso coincide con el confirmado. Debe impedir la acción y explicar el motivo si la identidad es incierta, ha cambiado el alcance de la detención o el destino es la propia instancia de Trama. No debe elevar privilegios.

#### Scenario: Escucha sin responsable único
- **WHEN** no se identifica un único proceso o contenedor responsable de una escucha, incluido el caso de un intermediario Docker sin contenedor verificable
- **THEN** la fila sigue siendo consultable y se explica por qué no se puede liberar desde ella, sin detener ningún proceso.

#### Scenario: Reasignación durante la confirmación
- **WHEN** antes de confirmar, otro proceso ocupa el puerto aunque reutilice el PID, o un contenedor nuevo sustituye al seleccionado con el mismo nombre
- **THEN** Trama descarta la operación, informa del cambio y actualiza la lista sin actuar sobre el sustituto.

#### Scenario: Escucha de la propia aplicación
- **WHEN** Todos muestra un puerto de la instancia actual de Trama
- **THEN** se identifica como propio y no se permite detener la aplicación desde esa fila.

### Requirement: Verificar el resultado y mantener el panel disponible

Trama debe (SHALL) indicar la operación pendiente, evitar solicitudes duplicadas para el mismo destino y actualizar ambos listados al terminar sin cambiar el filtro. Solo debe anunciar que un puerto está libre si ya no está en escucha y que un contenedor se ha detenido si ya no está activo. Los fallos de una fuente deben dejar operativa la otra.

#### Scenario: Doble activación durante una parada
- **WHEN** se vuelve a solicitar la parada de un contenedor pendiente desde otra de sus filas
- **THEN** se mantiene una única solicitud y el panel permite seguir consultando los demás servicios.

#### Scenario: El puerto sigue ocupado
- **WHEN** vence el plazo de comprobación y el puerto solicitado sigue ocupado, incluso si lo ha retomado otro proceso
- **THEN** Trama informa de que sigue ocupado, muestra la lectura actual y no repite la detención automáticamente.

#### Scenario: Fallo de permisos o de verificación
- **WHEN** Docker deniega la parada o no se puede comprobar el resultado dentro del plazo
- **THEN** se indica el error o que la parada está sin verificar, sin anunciar éxito ni ocultar la fila por anticipado
- **AND** se pueden seguir consultando y liberando puertos locales independientes y volver a solicitar la acción tras actualizar.
