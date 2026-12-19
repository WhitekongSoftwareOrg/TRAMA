# Arranque e integración de escritorio

## Purpose

Ejecutar Trama desde un clon o desde el lanzador de aplicaciones del usuario.

## Requirements

### Requirement: Preparar dependencias

Trama debe (SHALL) instalar localmente las dependencias bloqueadas que falten al arrancar desde el clon y preparar el ejecutable Rust. El programa instalado debe funcionar sin herramientas de compilación, Python, Textual, uv ni foot.

#### Scenario: Clon sin dependencias
- **WHEN** la primera ejecución encuentra npm y las herramientas de compilación documentadas pero aún no hay entorno Python ni binario
- **THEN** el lanzador prepara el entorno antes de abrir el panel sin crear un entorno Python.

#### Scenario: Falta una herramienta de compilación
- **WHEN** se necesita compilar desde el clon y falta Cargo
- **THEN** el arranque identifica la herramienta ausente, termina con error y deja intactos la instalación anterior y los datos.

### Requirement: Registrar la aplicación

Trama debe (SHALL) instalar el comando, el icono y la entrada de escritorio en las rutas de usuario. El lanzador, `trama --desktop` y `trama` en entorno gráfico deben abrir la ventana Rust. Se deben conservar los comandos sin interfaz gráfica. La interfaz interactiva de terminal es opcional.

#### Scenario: Instalación en la cuenta local
- **WHEN** se ejecuta scripts/install.sh con sus dependencias disponibles
- **THEN** la aplicación se puede abrir con el lanzador o desde el comando instalado.

#### Scenario: Lanzar la versión 1.0.0 desde el escritorio
- **WHEN** la persona selecciona Trama desde el menú gráfico
- **THEN** se abre directamente el ejecutable Rust instalado sin crear una ventana de terminal ni necesitar el clon.

#### Scenario: Terminal explícita o sin escritorio
- **WHEN** se ejecuta `trama --terminal` en una terminal interactiva o `trama` en una terminal sin sesión gráfica
- **THEN** puede abrirse el modo heredado si está disponible o se informa de la necesidad de una sesión gráfica, sin modificar datos por el error.

#### Scenario: Entradas de automatización
- **WHEN** se invocan `--version`, `agent`, `jobs` o `mcp` desde el clon o la instalación sin entorno gráfico
- **THEN** se conservan los argumentos, protocolos, salidas, errores y códigos de retorno actuales sin abrir paneles ni mezclar diagnósticos con la salida de protocolo.

### Requirement: Preservar los datos

Trama debe (SHALL) separar los archivos de instalación de las preferencias, la base de datos y los worktrees. La actualización a Rust debe reutilizar los datos locales de la cuenta sin importación manual, pérdida ni duplicación.

#### Scenario: Actualización con datos existentes
- **WHEN** se actualiza una instalación existente mediante el instalador
- **THEN** se reemplaza el programa y se mantienen los datos del usuario.

#### Scenario: Dos arranques tras actualizar
- **WHEN** se abre dos veces la versión Rust con proyectos, ajustes, historial, adjuntos, credenciales configuradas, sesiones tmux, tareas y worktrees con cambios locales de la versión anterior
- **THEN** se conservan las identidades, asociaciones, permisos, rutas, contenidos y estados recuperables, sin revelar secretos ni crear sesiones adicionales
- **AND** una tarea puntual vencida y ya ejecutada no se repite.

#### Scenario: Datos incompatibles
- **WHEN** el arranque detecta un esquema desconocido o falla una conversión necesaria
- **THEN** explica el error, conserva los originales recuperables y evita abrir un perfil vacío, ejecutar tareas o escribir datos parciales.
