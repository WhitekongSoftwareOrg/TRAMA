# Arranque e integración de escritorio

## ADDED Requirements

### Requirement: Distribuir la primera versión con actualizador

El proyecto debe (SHALL) distribuir en GitHub Releases de `WhitekongSoftwareOrg/TRAMA` una entrega estable instalable sin clon, con etiqueta, paquete, versión ejecutable y suma SHA-256 coherentes, y ofrecer una vía manual de migración desde instalaciones anteriores.

#### Scenario: Instalación limpia de la entrega prevista
- **WHEN** se publica la entrega prevista `v0.3.0`
- **THEN** la release es pública, estable y permite descargar sin credenciales `trama-0.3.0.tar.gz` y comprobar su SHA-256
- **AND** al instalarla en una cuenta limpia con los requisitos documentados, el comando y el escritorio abren Trama, `trama --version` indica `0.3.0` y funcionan la vista web local, las instrucciones de agentes en ambos idiomas y la programación de tareas.

#### Scenario: Migración manual desde la serie anterior
- **WHEN** se instala manualmente la entrega con actualizador sobre una copia gestionada de `0.2.6` sin actualizador
- **THEN** los accesos existentes abren la nueva versión y se mantienen archivos ajenos, preferencias, historial, adjuntos, borradores, tareas y resultados
- **AND** a partir de ese arranque se pueden recibir ofertas sin volver a instalar manualmente.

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

#### Scenario: Uso sin interfaz
- **WHEN** se ejecuta `trama --version`, `trama agent`, `trama jobs` o `trama mcp` en la instalación gestionada
- **THEN** el actualizador no consulta GitHub, no inicia la interfaz y no añade mensajes a la salida del comando.

### Requirement: Seleccionar la versión estable superior más alta

Trama debe (SHALL) comparar numéricamente la terna (mayor, menor, parche) y ofrecer solo la versión estable más alta estrictamente superior a la instalada. Debe excluir borradores, versiones preliminares, etiquetas inválidas y entregas sin el paquete correspondiente o sin su suma SHA-256 válida.

#### Scenario: Solo cambia el parche
- **WHEN** desde `0.3.0` están disponibles `0.3.2`, `0.3.10` y `0.3.1`
- **THEN** se ofrece únicamente `0.3.10`.

#### Scenario: Sin versión superior
- **WHEN** desde `0.3.1` solo se encuentran `0.2.9`, `0.3.0` y `0.3.1`
- **THEN** no aparece ninguna oferta.

#### Scenario: Salto menor o mayor
- **WHEN** desde `0.3.0` se detecta como única entrega apta `0.4.0` o, en otra ejecución, `1.0.0`
- **THEN** se ofrece la entrega correspondiente en ambos casos.

#### Scenario: Varias entregas en distinto orden
- **WHEN** desde `0.3.9` se reciben en distintas páginas `0.10.2`, `0.4.0`, `0.10.0`, `1.0.0-rc.1`, un borrador `2.0.0`, una entrega `3.0.0` sin paquete y otra `4.0.0` sin suma
- **THEN** se ofrece solo `0.10.2`, aunque la publicación más reciente por fecha sea otra
- **AND** si la consulta queda incompleta no se ofrece una versión parcial.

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

#### Scenario: Continuidad del trabajo y de los accesos
- **WHEN** se reinicia por actualización con un borrador guardado, una shell de proyecto en el panel inferior, un agente en tmux, una vista web local y una invitación de Conexiones pendiente
- **THEN** se recuperan la pestaña activa, su selección, el borrador y los mismos procesos de terminal y agente, sin repetir comandos ni cambiar sus permisos
- **AND** se cierran los canales de la instancia saliente, el código anterior deja de ser válido y el acceso web apunta a la instancia que queda en ejecución.

#### Scenario: Tarea que vence durante el reinicio
- **WHEN** vence una tarea única con el planificador activo durante una actualización correcta o durante la recuperación de la versión anterior
- **THEN** se registra una sola ejecución para ese vencimiento y se pueden consultar su resultado, los resultados previos y la programación periódica existente.

#### Scenario: Dos instancias con ofertas pendientes
- **WHEN** una instancia activa una versión y otra intenta instalar la misma versión o una inferior desde una oferta anterior
- **THEN** se conserva la versión más alta, sin repetir la activación ni reiniciar la segunda instancia.

#### Scenario: Recuperación sin pérdida de trabajo
- **WHEN** la versión nueva falla o no confirma el arranque en el plazo previsto
- **THEN** el intento se detiene y se abre una sola vez la versión previa con el aviso en el idioma activo
- **AND** siguen accesibles los borradores, las sesiones vivas, las preferencias, el historial, los adjuntos, las tareas y sus resultados, incluidos los generados durante el intento.
