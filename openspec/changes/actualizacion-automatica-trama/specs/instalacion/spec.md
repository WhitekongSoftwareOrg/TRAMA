# Arranque e integración de escritorio

## ADDED Requirements

### Requirement: Publicar una versión inicial de Trama

El proyecto debe (SHALL) publicar en GitHub Releases de `WhitekongSoftwareOrg/TRAMA` una primera entrega estable instalable. La etiqueta, la versión del programa y el paquete verificable deben identificar la misma entrega.

#### Scenario: Primera instalación desde GitHub
- **WHEN** se publica la entrega inicial para la versión `0.1.0`
- **THEN** la release `v0.1.0` es pública, no figura como borrador ni como preliminar y contiene el paquete y su información de integridad
- **AND** con los requisitos documentados se puede instalar en una cuenta limpia y abrir Trama `0.1.0` sin un clon previo.

### Requirement: Consultar las versiones después del arranque

La aplicación instalada debe (SHALL) iniciar una única comprobación asíncrona de GitHub Releases por ejecución, cinco segundos después de que la primera vista sea interactiva. La consulta debe ser independiente del proyecto y mantener los datos locales en el equipo.

#### Scenario: Arranque con respuesta lenta
- **WHEN** se abre Trama desde el comando instalado o el escritorio y se cambia de pestaña durante los primeros cinco segundos
- **THEN** no se realiza ninguna petición de actualización antes de vencer la espera
- **AND** al vencerla se inicia una sola comprobación del repositorio oficial y se puede seguir escribiendo y navegando mientras se espera la respuesta, sin enviar rutas, sesiones, adjuntos ni credenciales de proyectos.

#### Scenario: Cierre anticipado
- **WHEN** se sale antes de los cinco segundos o con la consulta pendiente
- **THEN** la salida no espera a GitHub, se cancela la comprobación pendiente y ningún resultado tardío inicia una instalación ni vuelve a abrir Trama.

#### Scenario: Sin conexión o respuesta no válida
- **WHEN** la consulta falla, agota su tiempo de espera, recibe un límite de peticiones o devuelve datos ilegibles
- **THEN** la aplicación sigue disponible sin diálogo bloqueante ni botón de actualización y vuelve a comprobar al siguiente arranque.

#### Scenario: Ejecución desde una copia de desarrollo
- **WHEN** se ejecuta `./trama` desde un clon o un worktree, aunque también exista una copia instalada
- **THEN** esa ejecución no consulta releases ni ofrece reemplazar la aplicación y deja intactos los archivos de trabajo.

### Requirement: Seleccionar la versión estable que aumenta el componente mayor o menor

Trama debe (SHALL) elegir la versión estable más alta disponible para instalar cuya pareja numérica (mayor, menor) sea superior a la instalada. Debe excluir borradores, versiones preliminares, etiquetas inválidas y entregas sin el paquete o sus datos de integridad.

#### Scenario: Solo cambia el parche
- **WHEN** la instalación es `0.1.0` y solo están disponibles `0.0.9`, `0.1.0`, `0.1.1` y `0.1.12`
- **THEN** no se ofrece ninguna actualización.

#### Scenario: Salto menor o mayor
- **WHEN** desde `0.1.0` se detecta como única entrega apta `0.2.0` o, en otra ejecución, `1.0.0`
- **THEN** se ofrece la entrega correspondiente en ambos casos.

#### Scenario: Varias entregas en distinto orden
- **WHEN** desde `0.1.9` se reciben `0.10.2`, `0.2.0`, `0.10.0`, `1.0.0-rc.1`, un borrador `2.0.0` y una entrega `3.0.0` sin paquete
- **THEN** se ofrece solo `0.10.2`, aunque la publicación más reciente por fecha sea otra
- **AND** desde `0.10.0`, con esas mismas entregas, no se ofrece ninguna.

### Requirement: Instalar la versión ofrecida y reiniciar bajo petición

Trama debe (SHALL) esperar a que la persona active «Actualizar y reiniciar» para descargar, verificar e instalar la versión ofrecida en la copia de usuario. Tras una instalación correcta debe reiniciar automáticamente esa instancia una sola vez.

#### Scenario: La persona sigue trabajando
- **WHEN** se detecta una entrega apta y la persona sigue trabajando o sale sin activar la acción
- **THEN** no se descarga el paquete, no se instala nada y Trama no se reinicia.

#### Scenario: Actualización con trabajo en curso
- **WHEN** se activa la acción con un proyecto abierto y una sesión libre de tmux activa y la instalación finaliza correctamente
- **THEN** se abre una única instancia de reemplazo con la versión ofrecida, sin pasos manuales y sin volver a ofrecer esa misma versión
- **AND** se recuperan las pestañas y la sesión viva, se mantienen preferencias, historial y adjuntos y quedan intactos los repositorios y worktrees
- **AND** el comando y el acceso de escritorio abren la versión nueva.

#### Scenario: Fallo antes del reinicio
- **WHEN** falla la descarga, el paquete no coincide con la versión o la integridad anunciadas, o no se pueden preparar sus dependencias
- **THEN** se conserva la instalación anterior en funcionamiento, se informa del error en el idioma activo y se permite reintentar sin reiniciar.

#### Scenario: Fallo al abrir la nueva versión
- **WHEN** la versión instalada no consigue mostrar su primera vista tras el cambio
- **THEN** se recupera la versión anterior, se comunica el fallo y no se repite automáticamente el intento.
