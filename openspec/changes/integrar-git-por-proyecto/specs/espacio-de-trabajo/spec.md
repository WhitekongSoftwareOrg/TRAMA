# Spec Delta

## ADDED Requirements

### Requirement: Alternar entre Trama y Kagi

Trama debe (SHALL) ofrecer Git junto al selector de rama base de cada proyecto de escritorio y abrir o enfocar una única ventana principal de Kagi asociada a la ventana de Trama de origen. Kagi debe (SHALL) ofrecer Volver a Trama para regresar al proyecto seleccionado.

#### Scenario: Activar por ratón y teclado
- **WHEN** se pulsa Git dos veces durante el arranque en A y después se activa por teclado desde B
- **THEN** se reutiliza el cliente gráfico nativo en un proceso separado y queda seleccionado B, sin pestañas duplicadas, terminal ni navegador
- **AND** funciona aunque el proyecto carezca de especificaciones y sesiones.

#### Scenario: Controles compactos
- **WHEN** se reduce la ventana con una rama base larga y novedades pendientes
- **THEN** Git sigue accesible con ratón y teclado sin tapar la selección ni la actualización de base, Sesión libre, Resolver incidencia o los accesos globales
- **AND** Git no aparece en Inicio ni en una sesión libre global.

#### Scenario: Regresar desde otro proyecto
- **WHEN** se abre Kagi desde A, se elige B, se consulta un commit y se pulsa Volver a Trama
- **THEN** se activa B en la ventana de origen con su especificación, borrador, shell y sesiones conservados
- **AND** al regresar a Git en B se conservan el commit y el desplazamiento si siguen disponibles y solo la ventana enfocada recibe la navegación.

#### Scenario: Idioma y apariencia
- **WHEN** se alternan español e inglés o se cambia el tema de Trama
- **THEN** los controles, avisos y ayudas de integración en ambas ventanas usan el idioma seleccionado y Kagi aplica el tema compatible más próximo
- **AND** si Kagi carece de ese idioma para sus controles propios, estos usan inglés sin modificar mensajes de commits ni preferencias personales.

### Requirement: Sincronizar los proyectos de la ventana

La aplicación compañera debe (SHALL) mostrar una pestaña por raíz Git válida abierta en la ventana vinculada, reflejar altas y bajas y aislar su estado de otras ventanas y del Kagi personal.

#### Scenario: Primera apertura con varios proyectos
- **WHEN** hay dos proyectos válidos, una ruta equivalente a uno de ellos, una sesión libre y una especificación con worktree propio
- **THEN** aparecen los dos proyectos una sola vez, con el activo seleccionado y sus worktrees accesibles desde el repositorio correspondiente
- **AND** una ruta inválida adicional se identifica sin impedir abrir los demás proyectos.

#### Scenario: Cambios mientras Kagi sigue abierto
- **WHEN** se abre C en Trama y se cierra A sin operaciones pendientes
- **THEN** C aparece y A desaparece en Kagi sin reiniciar, robar el foco ni perder la selección de B
- **AND** si se retira el proyecto seleccionado se elige otro abierto o se muestra el estado vacío con acceso de vuelta.

#### Scenario: Cierre con trabajo pendiente
- **WHEN** se retira un proyecto con una operación en curso o un borrador de Kagi
- **THEN** deja de ofrecerse como proyecto vinculado, se conserva lo pendiente hasta terminar o resolver el borrador y se impiden nuevas escrituras para ese vínculo
- **AND** cerrar Kagi no cierra proyectos, shells ni sesiones de Trama ni añade entradas al historial de agentes.

#### Scenario: Ventanas independientes y recuperación
- **WHEN** hay dos ventanas de Trama y una instalación personal de Kagi abierta, y una de las compañeras falla
- **THEN** solo la ventana afectada ofrece reintentar y reconstruye su lista actual sin mezclar proyectos, cerrar la otra compañera ni alterar el perfil personal
- **AND** al cerrar la ventana de origen se retira su vínculo y se cierra su compañera cuando ya no queda trabajo pendiente.
