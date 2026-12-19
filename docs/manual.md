# Manual de Trama

[Volver al README](../README.md)

Panel de terminal para organizar proyectos locales, cambios de OpenSpec y sesiones interactivas de Codex, Claude Code, Pi y OpenCode. Tiene interfaz en español e inglés y admite teclado y ratón.

## Instalar y abrir

Para instalar o actualizar la aplicación en tu cuenta, ejecuta `./scripts/install.sh` desde esta carpeta. El instalador usa Foot en Wayland y necesita `rsvg-convert`, `gtk-update-icon-cache` y `desktop-file-utils`. Crea una copia independiente en `~/.local/opt/trama`, un comando en `~/.local/bin` y una entrada de escritorio con [el icono de Trama](../desktop/trama.svg). Abre **Trama** desde el lanzador de aplicaciones (**Super + Espacio** en Omarchy) o ejecuta `trama` desde cualquier carpeta si `~/.local/bin` está en tu `PATH`. Vuelve a ejecutar el instalador tras modificar el código.

Para ver la interfaz con la tipografía prevista, instala **JetBrains Mono** y Fontconfig. Trama también reconoce **JetBrainsMono Nerd Font**. Si no encuentra ninguna de las dos, usa la fuente predeterminada de tu terminal. No modifica la configuración global.

Desde esta carpeta ejecuta `./trama`. También puedes ejecutar `/ruta/a/TRAMA/trama` desde la carpeta que quieras añadir. El selector empezará en ese directorio.

En otra máquina necesitas Linux, Bash, Git con soporte para `worktree`, Node.js 22.20 o posterior con npm y al menos uno de los agentes compatibles en el `PATH`. Para Codex se requiere soporte para `--no-daemon`. La primera ejecución instala las dependencias de los archivos de bloqueo en la propia carpeta. Si Codex aún no tiene cuenta, ejecuta `codex login`.

## Inicio de escritorio

Con **F1** vuelves a Inicio. Pulsa una fila de **Recientes** para abrir ese proyecto o escribe en **Abrir proyecto** para filtrar carpetas. También puedes pegar una ruta. **↑** y **↓** eligen una fila. **Intro** o un clic en el nombre abre el proyecto. Para explorar sin abrirlo, usa **→** o el botón de la derecha. Sube con **Alt+↑** o con la flecha junto a la ruta.

Usa **Tab** y **Mayús+Tab** para recorrer los controles. **Clonar** o **Ctrl+Mayús+O** abre el formulario. **Esc** lo cancela. En ventanas estrechas desplaza el panel con la rueda para ver los demás bloques. La barra global queda fuera del panel.

## Historial y sesiones recientes

En el escritorio, el campo inferior de Inicio muestra las seis sesiones más recientes. Escribe para buscar en todo el historial sin modificar la búsqueda de carpetas. Con **↑** y **↓** elige una conversación y pulsa **Intro**, o haz clic en la fila. Borra la consulta para volver a las recientes. **F3** abre una búsqueda independiente. Prueba **F4** para cambiar de cliente y **Esc** para regresar al campo con la consulta anterior.

Pulsa [**F3 Sesiones**](historial.png) en inicio, en un proyecto o durante una conversación para buscar en el historial local de Codex, Claude Code, Pi y OpenCode. Escribe parte del título, el agente, la ruta, el proyecto, la especificación o el identificador de sesión. Puedes combinar palabras sin distinguir mayúsculas ni tildes. Usa **↑** y **↓** para elegir, **Intro** o un clic para abrir y **Esc** o **F3** para cerrar.

El buscador incluye sesiones más antiguas que las de inicio. Si la conversación sigue viva en el servidor de sesiones de Trama, recupera esa terminal. Si Trama conserva la asociación con una especificación existente, abre el proyecto con esa especificación. Las demás conversaciones se abren en pestañas libres. Se conserva el directorio original cuando existe. Si ha desaparecido, se intenta reanudar desde la raíz de Trama. El agente debe estar instalado y tener acceso al registro de la sesión.


![Pantalla de inicio de Trama con proyectos y sesiones de ejemplo](inicio.png)

Debajo de los proyectos se muestran primero los agentes abiertos en Trama y después las conversaciones guardadas localmente, ordenadas por actividad reciente. Pulsa **S** para enfocar la lista, usa las flechas e **Intro** o haz clic en una fila. **Todos ›** alterna entre los agentes con historial disponible.

- **● Abierta** recupera la misma terminal activa. **F3** también permite recuperar terminales de comandos. Al volver por el historial o con **D**, el proceso vivo conserva sus permisos aunque hayas cambiado F9. Para aplicar el nuevo ajuste, termina el proceso y reanuda la conversación guardada. Trama abrirá el cliente original con la preferencia actual, aunque hayas elegido otro agente predeterminado.
- Una fila con fecha reanuda la conversación en su carpeta original mediante Codex, Claude Code, Pi u OpenCode. Si la carpeta corresponde a una rama de Trama, la sesión vuelve al proyecto y a la especificación correspondientes.
- Se consultan los índices y registros locales de los agentes instalados, también para conversaciones iniciadas fuera de Trama. Trama muestra el nombre de la conversación o un extracto breve de la petición inicial si falta el nombre. No copia los mensajes a su base de datos. El historial se actualiza al volver a inicio y cada diez segundos mientras está visible.
- El inicio omite las sesiones sin carpeta local. Las conversaciones archivadas en los índices y las que el agente no ha guardado pueden no aparecer en el historial. Se necesita el mismo perfil del agente con el que se guardó la sesión.

## Pestañas y paneles

- Pulsa **＋** o **Ctrl+T** para abrir el selector de proyectos en otra pestaña. **F1** lleva al selector. Elegir un proyecto ya abierto recupera su pestaña con la especificación y el documento seleccionados.
- La pestaña activa tiene la base abierta. El punto **●** indica sesiones abiertas. Para cambiar de proyecto, pulsa en cualquiera de las tres filas de la pestaña, incluidos los bordes. También puedes usar la rueda sobre la barra, las flechas o **Ctrl+Re Pág / Ctrl+Av Pág**.
- En la barra superior, el clic izquierdo solo cierra una pestaña si pulsas la **×** o uno de sus dos espacios contiguos en la fila central. Justo encima o debajo la seleccionas. El clic central en cualquier parte de la pestaña la cierra, aunque esté inactiva. **Ctrl+W** cierra la activa. Los agentes siguen ejecutándose y se pueden recuperar con **F3**.
- Arrastra las líneas verticales que separan las columnas para ajustar el ancho. Trama guarda los tamaños y los adapta al espacio disponible. En terminales estrechas, **F2**, **F4**, **F7** y **F12** dan acceso a las barras ocultas.
- En el catálogo, Archivos, Servicios y Diferencias, pulsa cualquier punto de las tres filas o lleva el foco a una pestaña con **Tab** y pulsa **Intro**. Solo la vista seleccionada tiene la base abierta. Si ves una abreviatura, pasa el puntero por encima para leer el nombre completo. Los controles de apertura, recarga y cierre están fuera de las pestañas.
- **F2 Especificaciones** permite volver al catálogo. **Todas** reúne las entradas, **Cambios** muestra los cambios activos y archivados y **Vigentes** muestra las especificaciones actuales. En una columna estrecha se llaman **Todo**, **Plan** y **Base**. El mapa sigue el orden de la lista filtrada.
- **F7 Archivos** abre o cierra el explorador. Empieza cerrado en cada pestaña nueva. Pulsa una carpeta para desplegarla o recogerla. Un clic en un archivo lo abre con la aplicación predeterminada de Linux mediante `xdg-open`. **O** o **↗** también abren la carpeta o el archivo seleccionado en el escritorio. **R** o **↻** actualizan el árbol. La pestaña **Rama** muestra la copia de trabajo de la especificación. Elige **Proyecto** (**Proy.**) para ver la carpeta original. Volver a pulsar la misma pestaña conserva el árbol. Si no hay copia, **Proyecto** está activa y **Rama** queda deshabilitada.
- **F12 Servicios** abre una barra con los puertos locales TCP y UDP en escucha y los nombres de los procesos visibles para tu usuario. La pestaña **Desarrollo** (**Des.**) está activa por defecto. Incluye puertos habituales de servidores locales, bases de datos y herramientas de desarrollo, como 3000, 4200, 4321, 5173, 5432, 8000 y 8080. Pulsa **Todos** para incluir los demás. Ambos filtros mantienen visibles los contenedores Docker en ejecución con su imagen, estado y puertos publicados. Consulta `ss` y `docker ps` cada cinco segundos mientras está abierta. Pulsa **↻** para actualizarla de inmediato.
- A partir de 142 columnas puedes mostrar **Archivos** y **Servicios** juntos. Con menos espacio aparece el último panel que abriste. En terminales de menos de 110 columnas, **Esc** vuelve al proyecto.

## Clonar un proyecto

En **F1 Proyectos** pulsa **⑂ Clonar URL** o **C**. Usa **Ctrl+V** en el campo de destino o pulsa **Pegar** junto a la URL para sustituirla. Si tu terminal gestiona el portapapeles, también puedes usar **Ctrl+Mayús+V**. Pega la dirección de clonación, por ejemplo `https://servidor/equipo/proyecto.git` o `git@servidor:equipo/proyecto.git`, y pulsa **Intro**. Git usa las claves SSH o las credenciales HTTPS que ya tengas configuradas. En repositorios privados, comprueba que puedes acceder sin que Git tenga que pedir una contraseña por terminal. Evita pegar contraseñas o tokens en la URL.

**Guardar en** indica la carpeta que contendrá el nuevo proyecto. Puedes cambiarla antes de clonar. Trama muestra la ruta final, evita sobrescribir carpetas existentes y abre automáticamente la copia local al terminar. Las especificaciones existentes se leen al abrirla.

## Documentar un proyecto existente

Al añadir una carpeta o clonar un proyecto sin especificaciones, pulsa [**Revisar con Codex**](revision.png) o **R**. También puedes crear una propuesta directamente con **N**. Si ya hay propuestas y faltan las especificaciones vigentes, abre **Vigentes** para ver la opción de revisión.

- La revisión siempre usa Codex CLI en modo de solo lectura y requiere que esté instalado y autenticado. Puede continuar en segundo plano al salir de Trama. Vuelve a ella con **F3**.
- Codex examina las funciones existentes y sus escenarios. Trama descarta los requisitos marcados como incompletos, previstos o dudosos y los que carezcan de un escenario y un archivo de implementación local. La detección de qué está terminado depende del análisis de Codex. Revisa los documentos antes de publicarlos.
- Trama valida el conjunto con `openspec validate --specs --strict` en una carpeta temporal. Guarda los resultados en `openspec/specs/<capacidad>/spec.md` como **Vigentes**, sin reemplazar archivos ni crear tareas, commits o propuestas.
- Las especificaciones iniciales quedan locales como las de cualquier proyecto importado. Puedes crearles una rama con **B**. Las nuevas ramas reciben también las especificaciones locales que faltan en la rama base para que el agente pueda consultarlas. Las de otras capacidades quedan fuera de la subida mientras se mantengan intactas.

## Terminal y sesiones libres

Pulsa **F5** o haz clic en **Terminal** para abrir la shell en la raíz del proyecto, incluso si has seleccionado una rama con su propia copia de trabajo. Si la shell ya está abierta, recuperarás el proceso y su directorio actual. Elige cómo verla en **F9 → Apertura de la terminal**.

- En **Vista central**, la terminal ocupa el lugar del documento o de la conversación. Pulsa **F2** o haz clic en **‹ F2 Especificaciones** para volver al proyecto.
- En **Panel inferior**, la terminal se despliega debajo del contenido. Haz clic arriba para seguir leyendo o escribir en el agente. Pulsa **F5** para devolver el foco a la shell. Con la shell enfocada, pulsa **F5** de nuevo o haz clic en **Ocultar**. La shell sigue ejecutándose y al reabrirla verás la salida pendiente.
- Para terminar la shell, escribe `exit` y pulsa **Intro**. La próxima apertura iniciará una nueva en la raíz del proyecto.
- Para recuperarla desde otra pestaña, pulsa **F3**, busca **Terminal** y el nombre del proyecto y pulsa **Intro** sobre la sesión. Trama activa su proyecto y la muestra en el modo guardado. Con **Panel inferior**, la conversación o el documento de esa pestaña vuelve a aparecer arriba.

### Sesiones libres

- Pulsa **＋ Sesión libre** o **Ctrl+N**. Para cambiar el agente, haz clic en **Agente** o pulsa **Tab**, abre la lista con **Intro** y elige con las flechas e **Intro**. Solo aparecen los agentes instalados. Pulsa **Tab** para volver a la confirmación. **Esc** cancela sin abrir una pestaña ni guardar la elección.
- Desde un proyecto o una de sus sesiones libres, confirma con un clic o con las flechas e **Intro** en **Proyecto actual** para usar su raíz, aunque la propuesta tenga su propia copia de trabajo, o en **Carpeta de Trama** para usar la instalación.
- Desde Inicio o una sesión libre global, la ruta es fija (`~/.local/opt/trama` si usaste el instalador o la raíz de la copia si ejecutas el código fuente). Confirma con **Abrir** o **Intro**.
- Al principio se propone el agente de **F9**. Puedes mantener **Codex** en F9 para las especificaciones y abrir una sesión libre con **Pi**. Trama recordará Pi en todos los proyectos y tras reiniciar. Si falta ese agente, se propondrá el de F9 o el primero disponible. La elección se guarda al abrir correctamente la pestaña, incluso si aceptas la preselección.
- Las sesiones de **Proyecto actual** y las de **Resolver incidencia** comparten una barra entre las pestañas generales y el panel de la especificación. Los dos botones pasan a esa barra hasta que cierres la última sesión del proyecto. Las sesiones de **Carpeta de Trama** se abren en la barra superior. El agente puede editar la carpeta de destino según sus permisos. Abrir la sesión no registra un proyecto ni crea una rama.
- Cerrar una pestaña libre con **×**, clic central o **Ctrl+W** termina esa sesión, incluso si el agente sigue trabajando. El historial que haya guardado el agente sigue disponible en **F3**. Al reanudarlo se abre una sesión nueva.
- Si sales de Trama con las pestañas libres abiertas, vuelven al arrancar mientras sus procesos sigan vivos. Las sesiones anteriores a esta actualización están disponibles en **F3** sin abrir pestañas automáticamente.

## Desarrollos en paralelo y avisos

Tras iniciar el desarrollo por primera vez, **Desarrollar** cambia a **Retomar**. Pulsa ese botón o **D** para volver a la terminal activa. Si terminó, Trama intenta abrir la última conversación de desarrollo con el agente original, aunque hayas cambiado la preferencia en **F9**. Si no puede recuperarla, puedes elegir **Iniciar nuevo desarrollo** para enviar de nuevo las instrucciones con el agente configurado en **F9**.

- **F2 Volver a leer la especificación** abre el documento desde la conversación. En una terminal estrecha, pulsa F2 otra vez para ver la lista. **Retomar** te lleva al mismo agente. Puedes cambiar de pestaña o salir con **F10** y los agentes seguirán trabajando en segundo plano.
- Mientras el agente trabaja, verás un indicador animado en **Retomar** y junto a **Trabajando** en la lista. **✓ Turno listo** indica que ha dejado de generar su respuesta. **✓ Hecha** indica que OpenSpec ha archivado el cambio. Si todas las tareas están marcadas y falta archivar, el panel de progreso indica **En revisión**.
- La **campana 🔔** del pie cuenta las sesiones pendientes. Se vuelve azul cuando hay preguntas. **F11** salta directamente a la primera pregunta pendiente o, si no hay preguntas, a un resultado. Si sales sin responder, la sesión vuelve a contar como pendiente.
- Haz clic en la campana o enfócala y pulsa **Intro** para abrir el buscador de avisos en el centro de la ventana. Incluso con el contador a cero puedes consultar los avisos de esta ejecución, del más reciente al más antiguo. Escribe palabras del aviso, agente, proyecto, cambio o identificador de sesión libre. Por ejemplo, `LUMBRE sesion` encuentra el cambio «sesión» de Lumbre. Borra la búsqueda para volver a verlos todos. **F3** busca conversaciones en el historial local.
- Usa la rueda o las flechas para recorrer los avisos. Un clic o **Intro** abre la conversación elegida con su cambio seleccionado. Si cerraste el proyecto o la pestaña, Trama los vuelve a abrir. Si el proceso terminó, Trama reanuda la sesión guardada con su agente original cuando puede identificarla en el historial. **Esc** cancela la consulta y conserva los pendientes.
- Con Trama abierta, las preguntas de otras sesiones y los finales de turno generan avisos en la aplicación y, si está disponible, en el escritorio mediante `notify-send`. El aviso identifica el agente y la sesión sin incluir el contenido del chat. Trama reconoce señales de actividad, preguntas y menús de aprobación en la salida de cada terminal. La detección depende de la interfaz del agente. Trama nunca responde por ti.
- El mensaje emergente de Trama dura seis segundos. Haz clic para abrir la conversación de origen, igual que desde la campana. Si se ha borrado la especificación o la sesión, verás un aviso.
- Cuando `notify-send` y el escritorio admiten acciones, activar la notificación tiene el mismo efecto mientras Trama siga abierta. Si hay un diálogo abierto, la acción espera a que lo cierres. Sin ese soporte, el escritorio puede mostrar un aviso simple. Cuando caduque el mensaje, abre la campana y busca su fila durante la misma ejecución. Los avisos se descartan al cerrar Trama.
- Las preguntas y los resultados tienen sonidos distintos. Necesitan los sonidos de freedesktop y `pw-play` o `paplay`. El archivado de un desarrollo se supervisa por separado y puede sonar incluso después de salir de Trama, mientras sigan activos el servidor local de sesiones y la sesión de usuario.
- **F3** muestra las sesiones de todos los proyectos y permite volver a una de ellas sin iniciar otra.

## Configuración

Abre [**F9 Ajustes**](ajustes.png) para configurar Git, el aspecto y los agentes predeterminados. Los desplegables muestran hasta doce opciones a la vez. Usa la rueda o las flechas para recorrer el resto.

- **Tema** incluye 112 variantes de [Terminal Colors](https://terminalcolors.com/), disponibles sin conexión. **GitHub Dark** es el valor inicial. Si ya elegiste otro tema, se conserva. Los colores de paneles y texto se derivan de la paleta. Prueba los colores antes de guardar o pulsa **Esc** para cancelar.
- **Color de acento** aplica azul (`#60ADFF`) por defecto al logotipo, las pestañas activas y los botones principales. Elige entre nueve colores o selecciona **Personalizado** y escribe un valor `#RRGGBB`. La vista previa se ajusta al contraste del tema. Pulsa **Guardar** para conservar el color al cambiar de tema o **Esc** para cancelar.
- Elige un agente para **sesiones libres**, otro para **planificación (N y M)**, otro para **desarrollo (D)** y otro para **conflictos de Git**. Puedes repetir cualquiera de los clientes instalados (`codex`, `claude`, `pi` y `opencode`). Si tu agente anterior sigue instalado, los cuatro selectores empiezan con él. Pulsa **Guardar** para aplicar las elecciones a las nuevas sesiones de todos tus proyectos. Cada CLI gestiona sus credenciales y permisos. La detección no verifica el inicio de sesión.
- **Permisos totales por defecto** viene desactivado. Marca la casilla y pulsa **Guardar** para solicitar acceso completo en todos los proyectos y sesiones libres con agentes compatibles. El agente podría ejecutar comandos y modificar archivos fuera del proyecto sin confirmación, incluso al planificar. Usa esta opción solo en un entorno aislado y de confianza. Para recuperar los permisos habituales, desmarca la casilla y guarda de nuevo. **Cancelar** y **Esc** descartan el cambio.
- **Idioma** cambia la interfaz y las instrucciones de las sesiones nuevas. Los documentos existentes y la salida de los programas se conservan.
- **Apertura de la terminal** permite elegir entre **Vista central** (valor inicial) y **Panel inferior** para todos los proyectos. Pulsa **Guardar** para aplicar la elección a partir de la próxima apertura. La terminal visible se queda donde está. **Cancelar** o **Esc** conservan la opción anterior.
- **Fuente monoespaciada** permite usar la selección automática de JetBrains Mono, conservar la fuente del terminal o elegir otra familia de ancho fijo detectada por `fc-list`. **Tamaño de letra** ofrece de 6 a 48 puntos. En Foot, el tamaño predeterminado para una familia elegida por Trama es de 12 puntos. Al cambiar la fuente o el tamaño, se abre una ventana con las mismas pestañas y se conserva la anterior. Trama admite Foot en Wayland, Kitty, Ghostty y Alacritty.
- Las preferencias se guardan en `settings.json` junto a la base de datos de Trama.

## Trabajar

[Ver una especificación con sus acciones y tareas](especificacion.png)

1. Pulsa **A** o **Añadir carpeta**. Entra en directorios con Intro o escribe una ruta. Confirma con **Usar esta carpeta**. Trama guarda la ruta local sin copiar el proyecto.
2. Pulsa **N** y escribe o pega la descripción de la nueva especificación. **Intro** añade una línea. Pulsa el botón **Enviar a** con el nombre del agente, **Ctrl+Intro** o **Ctrl+S** para enviar la descripción junto con las instrucciones de planificación. **Esc** cancela sin iniciar una sesión. Al enviar, Trama incorpora los archivos de configuración y las skills que falten en `openspec/` y `.agents/skills/`. Se conservan los archivos existentes.
   En el escritorio, al enviar se abre un bloque independiente con sus propias pestañas. Mientras el agente prepara la propuesta, el bloque muestra el nombre de la rama. Al aparecer los documentos, conserva las pestañas y adopta el nombre del cambio.
3. Pulsa **F2** para volver al panel. Selecciona un cambio de la lista o un cuadrado de actividad. Usa las flechas de la cabecera del documento para ver propuesta, diseño, tareas y requisitos.
4. **M** usa el agente de planificación para modificar el plan. **D** inicia el agente de desarrollo en la misma copia de trabajo o recupera el desarrollo activo. La confianza de la carpeta, la autenticación y los permisos de herramientas dependen del agente.
5. Con **F1** puedes cambiar de proyecto. Abre **F3** para retomar cualquier agente. **F10** cierra Trama y deja las sesiones activas en segundo plano. Para terminar una sesión concreta escribe `/exit` en Codex.

Mientras escribes en el agente, las letras se envían a su terminal. **F4** enfoca el progreso, **F6** amplía el panel central y **Esc** vuelve desde una barra lateral ampliada. Usa la rueda o Mayús + Re Pág/Av Pág para el historial disponible de la terminal. La interfaz adapta sus columnas al ancho de la terminal.

## Leer y editar Markdown

Cada documento se abre con formato en el panel central. Recorre los documentos con las flechas de la cabecera. **Copiar** conserva los marcadores de Markdown. Para corregir el texto, pulsa **Editar** junto a **Copiar** o selecciona el botón con **Tab** y pulsa **Intro**.

Comprueba la ruta que aparece sobre el editor. En un cambio activo se edita el archivo de la copia seleccionada, incluida la copia de su rama si la tiene. En **Vigentes**, **Guardar** escribe directamente en `openspec/specs/<capacidad>/spec.md`. Si quieres que el agente prepare una propuesta con las diferencias, vuelve al lector y elige **Modificar (M)**. En un cambio activo, **Modificar** pide al agente que revise el plan.

- **Intro** añade una línea. **Ctrl+V** pega texto. **Guardar** o **Ctrl+S** escribe el documento y vuelve a la previsualización. Al guardar las tareas se actualiza el progreso.
- **Cancelar** o **Esc** vuelve al lector. Si hay cambios pendientes, elige **Seguir editando** o **Descartar cambios**. Mientras editas, los atajos de navegación quedan bloqueados y las sesiones continúan en segundo plano.
- Si otro proceso cambia el archivo o falla el guardado, el borrador permanece abierto. Puedes reintentar tras corregir un problema de escritura. Ante un conflicto, usa **Ctrl+A** y **Ctrl+C** para conservar el borrador antes de descartarlo y leer la versión en disco.

Los cambios archivados, los archivos sin permiso de escritura y los documentos de Git sin copia local son de solo lectura. Si todavía no hay documento, el mensaje de espera tampoco se puede editar.

## Borrar una especificación

Abre la entrada y pulsa **Borrar** o **Ctrl+Supr**. Revisa la ruta y las ramas indicadas. **Cancelar** es la opción inicial y **Esc** cierra el aviso. Una propuesta activa o archivada pierde toda su carpeta, incluidos los archivos sin seguimiento. En Vigentes solo se elimina el archivo `spec.md` indicado. Un borrador se retira sin borrar carpetas.

Trama conserva la copia de trabajo sin rama y retira la rama administrada cuando es seguro. Si también va a eliminar la rama remota, lo indica en el aviso. Si hay una sesión activa, ediciones pendientes o desarrollo sin integrar, resuelve el bloqueo antes de volver a intentarlo.

Cuando la ruta ya está en `main`, **Borrar y subir a main** publica un commit que solo elimina la documentación confirmada. La copia principal debe estar en `main`, limpia y sincronizada con el remoto. Si se rechaza el envío, se conservan los archivos y la rama local. Si la publicación termina y falla la actualización local, comprueba el remoto y sincroniza la copia.

## Sigue la trama

Elige un cambio en la lista o en el mapa de actividad y pulsa **F4**. Debajo de la leyenda, **Sigue la trama** muestra el recorrido del cambio. Desplázate con la rueda o con Re Pág y Av Pág. Haz clic en un título o selecciónalo con **Tab** y pulsa **Intro** para enfocar su texto completo en la lista inferior. El salto conserva las casillas, el documento y la sesión. En terminales estrechas, **Esc** vuelve al panel central.

Por ejemplo, si `reservar-butacas` partió de `develop` y la solicitud apunta a `main`, puedes ver este recorrido tras editar un archivo ya publicado.

```text
Sigue la trama
✓ Especificación creada
│ reservar-butacas
✓ Rama creada
│ spec/reservas · desde develop
● Desarrollo · En curso
├ ✓ 1.1 Elegir butaca
├ ○ 1.2 Confirmar reserva
◐ Remoto con cambios locales
✓ PR abierta #42 → main ↗
○ En rama base · main
```

- **En revisión** indica que todas las tareas están marcadas. **Hecha** indica que OpenSpec archivó el cambio. Puede seguir solo en local.
- **Sincronizada** indica que la rama remota coincide con la local y no quedan archivos pendientes de envío. **Validar** integra la rama en su base local cuando todas las tareas tienen la marca de completadas.
- **En rama base** se marca cuando la versión actual está incluida en el destino o el proveedor confirma su fusión, incluso por *squash*, y no quedan cambios locales pendientes. Hasta confirmar la solicitud se muestra la rama de partida. Cambiar el selector o cancelar la revisión conserva ese origen.
- **Sin comprobar** indica que faltan datos. Puedes seguir leyendo las tareas mientras Trama consulta el remoto y el proveedor en segundo plano.

## Copiar y pegar texto

En la terminal de escritorio, pulsa un enlace HTTP o HTTPS subrayado para abrirlo en el navegador. Arrastra sobre el enlace para seleccionarlo sin abrirlo. Usa la rueda o el panel táctil para desplazarte. Si el agente gestiona la rueda, los eventos llegan a la sesión. En la pantalla normal, **Mayús + rueda** y **Mayús + Re Pág / Av Pág** recorren el historial de Trama.

- Selecciona texto con el ratón en el documento o la terminal y pulsa **Ctrl+C**. Si no hay selección, **Ctrl+C** conserva su función de interrupción en la terminal.
- **Copiar** en la barra del documento copia el Markdown completo. En la terminal, **Ctrl+Mayús+C** copia la selección o, si no hay selección, el texto visible. El botón de la cabecera cambia entre **Copiar** y **Copiar vista**. Puedes usar **Ctrl+A** en los campos de edición para seleccionar todo.
- Pulsa **Ctrl+V** para pegar en un campo, una conversación o la shell. En la terminal también puedes pulsar **Pegar**, **Ctrl+Mayús+V** o **Mayús+Insert**. Si el emulador intercepta los atajos, prueba **Ctrl+Mayús+V** para pegar desde él.
- El intercambio con el escritorio utiliza **wl-copy** y **wl-paste** en Wayland o **xclip** en X11. Sin estas herramientas, Trama conserva una copia interna y solicita la copia externa mediante OSC 52 si el terminal lo permite.

## Pegar contenido y adjuntar archivos

En la terminal de un agente, copia una captura y pulsa **Ctrl+V**. Trama pega la ruta de un PNG privado sin enviar el mensaje. Codex muestra `[Image #1]` al reconocerlo. Otros agentes pueden mostrar la ruta y necesitan acceso a ese archivo. La copia temporal se elimina al cerrar Trama normalmente. En el modo `--terminal`, necesitas `wl-paste` o `xclip` y que el emulador deje pasar **Ctrl+V**.

En [**Nueva especificación**](adjuntos.png), usa **Ctrl+V** o **Pegar** para insertar texto en el cursor, pegar una imagen o añadir archivos copiados desde el explorador. Requiere `wl-paste` del paquete `wl-clipboard` en Wayland o `xclip` en X11. Para texto también puedes usar el pegado de tu terminal, normalmente **Ctrl+Mayús+V**.

**Ctrl+O** o **Adjuntar** abre el selector de archivos. Puedes añadir varios, quitar uno pulsando su fila **×** y enviar con **Ctrl+S** aunque la descripción esté vacía. Hasta el envío puedes cancelar con **Esc**. Trama guarda las copias enviadas y las descripciones largas en `$XDG_DATA_HOME/trama/attachments/` (por defecto `~/.local/share/trama/attachments/`). Se conservan fuera del repositorio para reanudar las sesiones. Puedes borrarlas cuando ya no las necesites.

El agente recibe las rutas de las copias. Codex recibe también los PNG, JPEG y WebP como imágenes del mensaje inicial. La lectura de documentos depende de los formatos y herramientas compatibles con el agente. Adjunta solo contenido que quieras compartir con el agente seleccionado.

## Git y ramas

- **F9 Ajustes → Git** permite guardar el nombre y correo de los commits en la configuración local del repositorio. Si falta alguno, Trama exige configurarlo para trabajar. Puedes volver a la lista sin guardar. Las vistas de solo lectura siguen disponibles.
- Si no hay repositorio, Trama ejecuta `git init` al guardar la configuración o al preparar la primera rama. Si aún no hay commits, crea un commit base vacío sin incluir el índice del usuario.
- Cada propuesta nueva obtiene una rama `spec/…` y una copia de trabajo independiente. Las anteriores obtienen la suya al modificarlas, desarrollarlas o preparar su primera subida. Puedes consultar la ruta con `git worktree list` o pasando el ratón sobre el nombre de la rama. Las copias se conservan en el directorio de datos de Trama al cerrar la aplicación.
- Haz clic en **⑂ Base** junto al nombre del proyecto y busca una rama local o remota conocida por Git. Trama guarda la elección por proyecto. **Seguir HEAD** usa la rama actual de la carpeta principal. Si la rama elegida desaparece, tendrás que volver a elegirla.
- Cada minuto, también en las pestañas de proyecto en segundo plano, Trama ejecuta un `git fetch` limitado al origen de la base. Si la rama local carece de seguimiento, busca una rama del mismo nombre en `origin` o en el único remoto. La comprobación deja la base y los archivos intactos. **↻ ↓3** indica que faltan tres commits. **↑** señala commits locales, ambos contadores positivos indican divergencia y **⚠** avisa de un problema. Pasa el ratón por el botón para ver los detalles.
- Pulsa **↻** junto a la base para enviar los commits locales de la base o descargar los remotos por avance directo. **Ctrl+U** permite descargar sin subir. Si está activa, Trama actualiza los archivos y vuelve a leer las especificaciones. Si eliges otra rama local libre o una referencia como `origin/main`, solo se mueve esa referencia y las nuevas ramas partirán de ella. El catálogo de la carpeta principal sigue mostrando sus propios archivos.
- Si la base activa tiene cambios pendientes, los historiales han divergido o la rama está abierta en otra copia de trabajo, resuelve la situación en Git antes de reintentar. Las ramas `spec/…` quedan excluidas de la actualización.
- La selección solo afecta a las ramas nuevas. Al abrir una especificación, su rama propia aparece en el detalle y la base del proyecto permanece en la barra inferior. Trama crea la copia a partir del último commit local de la referencia elegida y lleva la carpeta de la especificación seleccionada. Los cambios locales de código de la carpeta principal no pasan a las ramas. En proyectos con una base vacía, Trama copia archivos no ignorados para dar contexto al agente y omite los que sigan intactos en la subida. Las ramas no se fusionan automáticamente. Para probar el código antes de fusionar, usa el directorio de trabajo de esa rama.
- La lista indica si la rama está sin publicar, modificada, sincronizada o tiene commits por delante (↑) o por detrás (↓). Si Git no conoce el commit remoto localmente, indica que el remoto es distinto. Trama comprueba el acceso al abrir el proyecto y cada minuto con `ls-remote` y una simulación de subida cuando ya existe un commit. Una regla del servidor aún podría rechazar la subida real.
- Trama usa `origin` o el único remoto configurado. Puedes añadir `origin` desde **F9 → Git** si no hay remoto. Para acceder usa las credenciales SSH o HTTPS de Git. Si falla la comprobación, aparece un aviso y se puede seguir trabajando localmente.
- Si GitHub pide credenciales HTTPS y ya tienes una clave SSH autorizada, abre **F9 → Git**, marca **Usar SSH solo para subir a GitHub** y pulsa **Guardar y comprobar**. Trama simula una subida antes de guardar el destino SSH en este repositorio. Las descargas siguen por HTTPS. Desmarca la opción para volver a subir por HTTPS. La opción aparece en remotos HTTPS de github.com sin un destino de subida personalizado. Si el primer intento ya creó un commit, vuelve a abrir **U** para enviarlo.
- En **Archivos**, usa el interruptor **Rama / Proyecto**. En **Rama**, Trama consulta el remoto cada minuto mientras ves el árbol. Pulsa el nombre de la rama al pie para sincronizarla. **↑ Nueva** indica que falta publicar la rama y **\*** señala archivos sin commit. Si hay archivos pendientes y no hay commits por descargar, Trama abre la revisión de la subida. También puedes abrirla con **U**. **Subir rama** crea el commit de los archivos enumerados y envía la rama con sus commits. Si falla la subida, el commit queda en local para reintentar. No se fuerza la actualización. Revisa los archivos antes de publicar, incluidos los cambios generados por el agente.

## Leer la lista de Actividad

Pulsa el icono de los dos cuadrados para copiar el nombre de una especificación sin cambiar la selección. Una marca confirma la copia. El indicador naranja gira mientras el agente trabaja y desaparece cuando termina o necesita una respuesta.

![Actividad en un proyecto de ejemplo con precios integrada en entradas, entradas integrada en main y el agente trabajando en pagos](actividad.png)

La línea azul representa la base seleccionada. Lee cada rama de abajo hacia arriba. La curva sale del punto inferior, pasa por el círculo de la especificación y, si hay una fusión, vuelve al destino por arriba. Un círculo hueco indica que sigue abierta. Si hay un punto en el centro, Trama aún no ha podido verificar la integración. Cuando la rama se integra, el círculo se rellena y la curva vuelve a un anillo del color del destino. En la captura, la curva turquesa de **precios** vuelve a la línea naranja de **entradas**. La curva de **entradas** vuelve a la línea azul de **main**. Pasa el ratón por el gráfico para consultar los nombres y el estado.

### Identificar a los agentes

En **Actividad**, pasa el ratón por los iconos junto al estado de una especificación para leer los nombres de los agentes que tienen una sesión abierta. El icono permanece mientras la sesión está en reposo. El indicador naranja gira solo mientras el agente trabaja. La pestaña del proyecto reúne los iconos de sus agentes sin repetirlos.

![Proyecto de ejemplo con Pi en la especificación butacas y dos agentes en pagos](agentes-actividad.png)

En **F9 → Agentes**, cada selector muestra el icono del agente elegido. El menú ofrece los agentes instalados. Las capturas usan sesiones simuladas para ilustrar los cinco clientes.

![Selector de agentes en Ajustes](agentes-ajustes.png)

## Validar y fusionar una especificación

Si una especificación importada no tiene rama propia, usa **B** para crearla. En **Actividad**, pasa el ratón por el icono de verificación de la fila para ver la rama de destino. También encontrarás **Validar** en **Sigue la trama**, en la vista ampliada de progreso y junto a **Diferencias** en el árbol de la rama.

1. Marca todas las tareas de `tasks.md` y guarda el trabajo en un commit. El botón queda desactivado si faltan tareas o la lista está vacía. Trama vuelve a comprobar las tareas al pulsarlo y avisa si quedan cambios sin guardar en Git.
2. Pulsa **Validar** para ejecutar un `git merge` local. El destino es la base guardada al crear la rama. Para `origin/develop` se usa la rama local `develop`, que debe existir. Si la base está abierta, Git trabaja en esa copia. Si está libre, Trama crea una copia temporal y la retira al terminar correctamente. El merge no sube cambios, archiva la especificación ni borra la rama.
3. Si hay conflictos, el diálogo muestra la carpeta y los archivos afectados. **Resolver con Codex** abre el agente configurado en **F9 → Agente para conflictos de Git** en la copia de la base. El agente recibe el encargo de resolver, comprobar y preparar los archivos, y pedir permiso antes del commit.
4. Si cierras el diálogo, el merge queda pendiente en la carpeta indicada. Vuelve a pulsar **Validar** para recuperar el diálogo mientras sigan los mismos conflictos. Puedes terminarlo allí con Git o cancelarlo con `git merge --abort`. Si se creó una copia temporal, se conserva para resolver el conflicto. Después puedes retirarla con `git worktree remove <ruta>` desde la carpeta del proyecto.

## Revisar diferencias

Selecciona una especificación y pulsa **Diferencias** al pie del árbol o **F8**. Arrastra el separador entre la lista de archivos y el código para cambiar el ancho. Pasa el puntero por una ruta para verla completa.

Al seleccionar un archivo con el ratón o las flechas, **Archivos** despliega las carpetas y marca el archivo. Si la especificación tiene rama propia, el árbol cambia a **Rama**. Pulsa el archivo marcado en el árbol para abrirlo. Si se ha eliminado, Trama muestra un aviso y señala la carpeta más cercana que aún exista en el árbol.

Las líneas con `−` corresponden al contenido anterior y las marcadas con `+` al nuevo. **↻** vuelve a leer los cambios sin cambiar la pestaña seleccionada y **Esc** cierra el visor.

- **Rama completa** compara la copia de trabajo con el commit de partida. Incluye lo que ya se ha confirmado o subido. En ramas antiguas sin base registrada se usa la primera revisión disponible en el historial local de la rama.
- **Sin commit** compara con el último commit de la rama. Incluye los cambios preparados, los pendientes y los archivos nuevos sin seguimiento.
- Sin rama propia, **Rama completa** queda deshabilitada y **Sin commit** está activa. El visor indica **Proyecto entero**. Son los cambios locales del repositorio y pueden pertenecer a varias especificaciones.
- El visor omite rutas privadas como `.env` y claves, además de los archivos auxiliares de OpenSpec generados por Trama. Limita la vista a 6000 líneas y 2 MB por archivo. Consultar el diff no prepara ni publica cambios.

## Abrir OpenSpec existente

Puedes seleccionar la raíz del proyecto, su carpeta `openspec/` o una carpeta dentro de ella. La vista **Todas** reúne cambios activos, especificaciones vigentes y cambios archivados. No hace falta inicializar OpenSpec de nuevo.

Si falta la carpeta `openspec/` y el último commit la contiene, Trama muestra los documentos disponibles en Git en **solo lectura**. Esta vista requiere Git con soporte para `--no-lazy-fetch`. La lectura de los documentos no descarga objetos ni restaura archivos. En un clon parcial puede verse el nombre de un cambio aunque su contenido aún no esté disponible. Para modificar o desarrollar, abre una copia de trabajo con los archivos del proyecto. Trama prioriza siempre la carpeta local en cuanto aparece.

### Leer y recorrer la tabla

Cada fila empieza con un título en negrita. La línea horizontal marca el límite entre entradas, incluso cuando dos se llaman igual. En el lateral, debajo del título verás el estado y, si hay tareas, el recuento. Si falta espacio, el recuento pasa a la línea siguiente. Después aparecen los datos de Git, incluida la alerta de conflicto de una PR.

Arrastra el separador derecho de la lista para ampliarla. A partir de 76 celdas útiles verás las columnas **Especificación**, **Estado**, **Tareas** y **Git**. La barra de cinco segmentos acompaña al recuento exacto. Una barra llena indica que se han marcado todas las tareas. El cambio sigue **En revisión** hasta que se archiva y pasa a **Hecha**.

- **▌** identifica la entrada abierta. **›** señala el cursor cuando la lista tiene el foco. Si coinciden, verás **▌›**.
- Pulsa **↑** o **↓** para recorrer las filas sin cambiar de documento. El puntero resalta la fila sobre la que pasa y deja el cursor en su sitio. Pulsa **Intro** para activar la fila del cursor.
- Haz clic en cualquier línea de la fila, incluidos los datos de Git, o en su cuadrado del mapa de actividad para abrir la misma entrada. En una terminal estrecha, pulsa **F2** desde el documento para mostrar la lista.

## Estado y persistencia

- **Cambios** incluye una entrada por carpeta de `openspec/changes/` y por cambio archivado. Cada cuadrado representa una entrada en el mismo orden. **Vigentes** muestra los documentos `openspec/specs/**/spec.md`. Al modificar una especificación vigente se pide una propuesta nueva.
- Trama lee las casillas de `tasks.md` cada segundo. La leyenda identifica desarrollo abierto, avance parcial, revisión y cambios terminados con los colores del tema. Una sesión abierta puede estar esperando tu respuesta.
- El prompt de desarrollo encarga al agente marcar tareas, probar, validar, sincronizar y archivar el cambio. Trama no mueve archivos por el mero hecho de llegar al 100 %. La separación entre planificación y desarrollo se indica en los prompts. Por defecto, Codex usa el aislamiento `workspace-write` y los demás agentes siguen su configuración. Con **Permisos totales por defecto**, Trama solicita a Codex ejecutar sin ese aislamiento ni aprobaciones ordinarias. Las instrucciones de planificación siguen vigentes. Si no puede verificar el modo, Trama avisa y conserva los permisos habituales. **R** mantiene la revisión de solo lectura y **F5** abre la shell sin cambios.
- Las sesiones de una misma especificación comparten su rama. Evita pedirles ediciones incompatibles. Trama detecta el cambio nuevo dentro de cada copia de trabajo y conserva la asociación al archivarlo.
- Las rutas y asociaciones se guardan en `$XDG_DATA_HOME/trama/trama.db` o `~/.local/share/trama/trama.db`. El servidor nativo de sesiones PTY mantiene los procesos al cerrar el panel o la terminal. Reiniciar el equipo, detener el servidor de sesiones o terminar la sesión del sistema si este mata los procesos del usuario interrumpe los agentes.

## Pruebas

Después de la primera ejecución, ejecuta las pruebas desde esta carpeta.

```bash
.venv/bin/python -m unittest discover -s tests -v
TRAMA_TEST_TMUX=1 .venv/bin/python -m unittest discover -s tests -v
```

La segunda variante incluye una terminal y agentes simulados en un servidor temporal de tmux, además de pruebas de clonación y subida a repositorios locales temporales. No usa una cuenta ni modifica proyectos reales.

## Fondos del selector de proyectos

En Inicio de escritorio, una banda de Möbius azul hielo se dibuja localmente detrás del panel translúcido. Solo caracteres ASCII forman la superficie, los bordes y el cruce. Los signos avanzan por la cinta en un bucle continuo, incluso sin conexión, y entre ellos se ve el fondo. Al abrir un proyecto se detiene el dibujo y **F1** lo reanuda.

En modo terminal, las pantallas de proyectos, selección de carpeta y clonación muestran las 15 escenas de [bas3line/ascii](https://github.com/bas3line/ascii) incluidas en `ascii.rest` 0.4.0, bajo [licencia MIT](../panel/scenes/LICENSE). Cambian cada diez segundos, con el nombre de la escena y el crédito en la esquina inferior derecha. La animación se detiene dentro del proyecto.

El selector permanece centrado al cambiar el tamaño de la terminal. El fondo se transparenta en el panel y se atenúa más en las listas para mantener el texto opaco y legible. En ventanas pequeñas se acortan los botones y se ocultan detalles secundarios.

Al arrancar, Trama comprueba si la terminal admite gráficos [SIXEL](https://en.wikipedia.org/wiki/Sixel) o el [protocolo de Kitty](https://sw.kovidgoyal.net/kitty/graphics-protocol/) y comunica el tamaño de las celdas en píxeles. En ese caso dibuja el paisaje alrededor del selector con puntos de **2 × 2 píxeles** separados por **1 píxel**. El texto y los controles conservan la fuente y el tamaño de la terminal.

Debajo del panel translúcido se usan caracteres braille Unicode de hasta ocho puntos por celda. Ese modo también se usa para toda la escena cuando no hay gráficos compatibles, al ejecutar Trama dentro de tmux o GNU Screen, y mientras se ajusta la imagen a una ventana nueva. Para usarlo siempre, inicia Trama con `TRAMA_ART=text ./trama`.

Las escenas se reproducen sin conexión desde `panel/scenes/`. Para regenerarlas, descomprime el paquete oficial `ascii.rest@0.4.0` y ejecuta `node scripts/build_scenes.mjs /ruta/al/package` desde el directorio de Trama.

## Color y referencias

Para ver las paletas completas usa una terminal con color de 24 bits. La interfaz usa el tema seleccionado aunque el entorno defina `NO_COLOR` para los comandos.

En terminales compatibles, Trama usa la secuencia OSC 11 para igualar el fondo del margen al color de las barras y OSC 111 para restablecer el color predeterminado al salir. Si tu terminal ya usa un color temporal personalizado y quieres conservarlo, inicia la aplicación con `TRAMA_TERMINAL_BG=0 ./trama`. Las ventanas nuevas que abre Trama al elegir una fuente solicitan un margen interior de cero. El borde exterior del gestor de ventanas se conserva.

Consulta [OpenSpec](https://github.com/Fission-AI/OpenSpec) para el flujo de cambios y [las skills de Codex](https://developers.openai.com/codex/skills/) para personalizar las instrucciones de cada proyecto.

## Tareas programadas con el panel cerrado

F10 cierra el panel. El planificador de ese directorio de datos continúa en una sesión local del servidor de sesiones mientras sigan activos este y tu sesión del sistema. Con el equipo apagado no se ejecutan encargos. Abre Trama para recuperar los pendientes si el planificador se detuvo.

Si se interrumpe de 09:59 a 10:37 UTC, una tarea única de las 10:00 se inicia al volver. De una periódica cada 15 minutos desde las 10:00 solo se recupera el turno de las 10:30. Si acaba a las 10:40, incluso con fallo, la próxima ejecución sigue siendo a las 10:45. El último resultado describe el intento anterior. Los turnos que coinciden con otro intento activo se omiten. Un intento reservado cuyo proceso desapareció sin dejar resultado figura como interrumpido y no se repite.

Los intervalos miden segundos transcurridos incluso al cambiar la hora local. Trama muestra la hora local con su desplazamiento UTC. Las ejecuciones usan el agente y la carpeta guardados, sin los permisos totales de las sesiones interactivas de F9.

### Desde Inicio hasta el próximo turno

1. Pulsa **Alt+J** o haz clic en **Tareas Alt+J** (**Tasks Alt+J**). En una ventana estrecha el botón muestra solo **Alt+J**.
2. Desde el campo **Nombre o ID** (**Name or ID**), pulsa **Tab** y **Enter** o haz clic en **Programar tarea** (**Schedule task**). Se abre el agente de F9 en una conversación separada.
3. Pide «Genera un informe de pruebas cada 15 minutos desde mañana a las 10:00 UTC en /ruta/absoluta». Sustituye la ruta por tu carpeta y responde a las preguntas del agente. Espera el identificador y la primera fecha antes de cerrar la conversación con **Ctrl+W** o la cruz de su pestaña.
4. Vuelve con **Alt+J** o el botón de tareas. Escribe parte del nombre o pega el identificador. En la fila **Periódica** (**Periodic**) comprueba **Próxima ejecución** (**Next run**) y **Último resultado** (**Last result**). Borra el filtro para ver todas las tareas. Cerrar la conversación conserva la programación.
## Control local desde una sesión de agente

Usa `"$TRAMA_CLI" agent help` para leer la guía del idioma de la sesión. En los ejemplos, `trama` es ese mismo ejecutable. Ejecuta las consultas desde el proceso vinculado. El lanzador lee un objeto JSON de la entrada estándar en `run` y `schedule create` y escribe una sola respuesta JSON. No pongas datos privados en los argumentos.

```bash
trama agent context
trama agent actions
echo '{}' | trama agent run targets.list
echo '{"tab":"t1"}' | trama agent run documents.list
echo '{"tab":"t1","entry":"changes/reservar-butacas","document":"design.md"}' | trama agent run document.open
trama agent status ID
```

La versión 1 devuelve `version`, `id`, `target`, `status` y `data` o `error`. El código de salida cero admite una solicitud o confirma una consulta. Solo `succeeded` confirma el efecto descrito. Consulta el identificador de una operación `pending` o `awaiting_user` hasta que termine. La segunda requiere una decisión de la persona en Trama. Si devuelve `cancelled` o `failed`, comprueba el motivo o el código de error antes de continuar. Un rechazo inmediato sale con código distinto de cero.

El filtro `catalog.filter` admite `pending` y una búsqueda opcional en `query`. Para `changes` también puedes indicar `status` con `all`, `working`, `push` o `pr`. Abrir el editor, el formulario de incidencias o la pestaña de tareas desde un agente requiere tu aprobación. Las acciones con motivo `local` se realizan en la interfaz, como guardar Markdown, marcar un cambio como completado, confirmar la parada de un servicio o iniciar la conversación de programación.

### Autorización

**Ctrl+G** muestra el origen y la fase de los agentes locales. Elige la fila para revocar o renovar su acceso. Al recuperar una terminal que sobrevivió a F10, vincúlala de nuevo desde esa pantalla. Comprueba el origen de una conversación sin fase acreditada antes de vincularla. R y F5 quedan fuera del canal.

Trama verifica en Linux el usuario, el proceso de origen, la asociación local y el vínculo efímero. Mantiene el socket Unix en un directorio privado. Conexiones y sus códigos para Tailscale no aceptan consultas ni acciones. El control local no aísla procesos que ya dominan la cuenta del usuario. Mantén las restricciones del cliente. Los permisos totales del cliente tampoco amplían el alcance en Trama. Planificación y desarrollo siguen ligados a su copia. Solo la persona puede aceptar en la interfaz una operación sensible, una ampliación de ámbito o la revisión de Git.

Para abrir el diseño en Lumbre, elige la ruta completa en `targets.list` si hay dos proyectos homónimos. Sustituye `t1` y la entrada del ejemplo anterior por los valores de esa pestaña. Después de abrir el diseño, oculta Archivos y consulta los temas. Usa un nombre devuelto por la instancia en lugar del tema de ejemplo.

```bash
echo '{"tab":"t1","section":"files"}' | trama agent run section.close
echo '{"tab":"t1"}' | trama agent run sections.list
echo '{}' | trama agent run theme.list
echo '{"theme":"GitHub Dark"}' | trama agent run theme.set
```

### Incorporar un control

Al añadir una tecla, botón, menú o gesto, registra su efecto en la vista correspondiente de `VIEWS` en `tests/test_agent_control.py`. Usa un identificador común para los accesos equivalentes. Por ejemplo, P y el botón del gráfico usan `pr.create`. Declara argumentos y traducciones en `panel/agent_protocol.py`, revisa en `Control.prepare` los permisos de fase y destino, y llama al mismo controlador de la interfaz desde el adaptador. Añade una prueba del estado resultante, del rechazo y de la revisión cuando corresponda. Ejecuta las pruebas de inventario y los recorridos en español e inglés.

Las flechas y la selección del mapa equivalen a elegir la entrada o el documento por identificador. Los selectores y las casillas son parámetros de su operación. Para editar un formulario se puede abrir su sección y usar `folder.browse`, `plan.draft`, `plan.attach`, `settings.preview`, `field.select` y `clipboard.paste`. Los índices empiezan en cero. Guardar o descartar datos pendientes requiere una decisión explícita. Los botones de confirmación de Git, la gestión de vínculos y las respuestas a revisiones son pasos exclusivos de la persona en la interfaz local. El historial de avisos de la campana también es local: `alert.open` conserva la acción de F11 (abrir el aviso prioritario), no da acceso al historial.
