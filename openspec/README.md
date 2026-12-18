# Trama en OpenSpec

[Volver al proyecto](../README.md) · [Especificaciones vigentes](specs/) · [Cambios archivados](changes/archive/) · [Configuración del proyecto](config.yaml)

## Leer el catálogo desde Trama

1. Abre Trama y añade este clon con **A**. Elige la carpeta que contiene `pyproject.toml`.
2. En **Vigentes**, abre [avisos](specs/avisos/spec.md). Cada requisito indica qué debe hacer Trama. Los escenarios indican en qué situación y cómo comprobar el resultado.
3. En **Todas**, busca la propuesta archivada [avisos](changes/archive/2026-12-17-avisos/). Abre la propuesta y pasa a las tareas con las flechas de la cabecera. La marca verde y las casillas completadas muestran el cierre del cambio.
4. Si necesitas modificar ese comportamiento, vuelve a **Vigentes** y usa **M** para preparar una propuesta nueva. El documento archivado conserva la versión anterior.

## Registro inicial

El 17 de diciembre de 2026 se documentaron retrospectivamente **20 capacidades**, con **78 escenarios** y **141 tareas y comprobaciones completadas**. La fecha corresponde al registro de la versión 0.1.0. Para preparar el catálogo se utilizó el módulo de ramas de Trama en un `worktree` aislado, se validaron y archivaron los cambios con OpenSpec y se comprobó su lectura desde la propia aplicación.

La columna de cierre enlaza el plan de tareas y la propuesta de cada cambio. Las pruebas enlazadas cubren partes concretas de cada capacidad. Los flujos que dependen de proveedores, sonido o hardware también necesitan verificación en el entorno de destino.

| Capacidad vigente | Cierre | Implementación | Pruebas |
| --- | --- | --- | --- |
| [Proyectos y panel de inicio](specs/proyectos/spec.md) | [✓ 5/5](changes/archive/2026-12-17-proyectos/tasks.md) · [Propuesta](changes/archive/2026-12-17-proyectos/proposal.md) | [`panel/app.py`](../panel/app.py), [`panel/widgets.py`](../panel/widgets.py), [`panel/agents.py`](../panel/agents.py) | [`tests/test_trama.py`](../tests/test_trama.py), [`tests/test_history.py`](../tests/test_history.py) |
| [Importación de repositorios Git](specs/clonacion/spec.md) | [✓ 6/6](changes/archive/2026-12-17-clonacion/tasks.md) · [Propuesta](changes/archive/2026-12-17-clonacion/proposal.md) | [`panel/clone.py`](../panel/clone.py), [`panel/repository.py`](../panel/repository.py) | [`tests/test_sessions.py`](../tests/test_sessions.py) |
| [Pestañas y distribución](specs/espacio-de-trabajo/spec.md) | [✓ 6/6](changes/archive/2026-12-17-espacio-de-trabajo/tasks.md) · [Propuesta](changes/archive/2026-12-17-espacio-de-trabajo/proposal.md) | [`panel/workspace.py`](../panel/workspace.py), [`panel/app.py`](../panel/app.py) | [`tests/test_workspace.py`](../tests/test_workspace.py), [`tests/test_trama.py`](../tests/test_trama.py) |
| [Lectura de OpenSpec](specs/catalogo-openspec/spec.md) | [✓ 7/7](changes/archive/2026-12-17-catalogo-openspec/tasks.md) · [Propuesta](changes/archive/2026-12-17-catalogo-openspec/proposal.md) | [`panel/specs.py`](../panel/specs.py), [`panel/git_specs.py`](../panel/git_specs.py), [`panel/app.py`](../panel/app.py) | [`tests/test_trama.py`](../tests/test_trama.py) |
| [Documentación de proyectos existentes](specs/revision-inicial/spec.md) | [✓ 7/7](changes/archive/2026-12-17-revision-inicial/tasks.md) · [Propuesta](changes/archive/2026-12-17-revision-inicial/proposal.md) | [`panel/baseline.py`](../panel/baseline.py), [`panel/app.py`](../panel/app.py), [`panel/agents.py`](../panel/agents.py) | [`tests/test_baseline.py`](../tests/test_baseline.py) |
| [Creación y modificación de propuestas](specs/planificacion/spec.md) | [✓ 7/7](changes/archive/2026-12-17-planificacion/tasks.md) · [Propuesta](changes/archive/2026-12-17-planificacion/proposal.md) | [`panel/specs.py`](../panel/specs.py), [`panel/app.py`](../panel/app.py), [`panel/widgets.py`](../panel/widgets.py) | [`tests/test_trama.py`](../tests/test_trama.py) |
| [Texto, imágenes y documentos](specs/adjuntos/spec.md) | [✓ 6/6](changes/archive/2026-12-17-adjuntos/tasks.md) · [Propuesta](changes/archive/2026-12-17-adjuntos/proposal.md) | [`panel/attachments.py`](../panel/attachments.py), [`panel/widgets.py`](../panel/widgets.py), [`panel/agents.py`](../panel/agents.py) | [`tests/test_inputs.py`](../tests/test_inputs.py) |
| [Selección y ejecución de agentes](specs/agentes/spec.md) | [✓ 7/7](changes/archive/2026-12-17-agentes/tasks.md) · [Propuesta](changes/archive/2026-12-17-agentes/proposal.md) | [`panel/preferences.py`](../panel/preferences.py), [`panel/agents.py`](../panel/agents.py), [`panel/specs.py`](../panel/specs.py), [`panel/app.py`](../panel/app.py) | [`tests/test_workspace.py`](../tests/test_workspace.py), [`tests/test_trama.py`](../tests/test_trama.py) |
| [Persistencia, sesiones libres y terminal](specs/sesiones/spec.md) | [✓ 7/7](changes/archive/2026-12-17-sesiones/tasks.md) · [Propuesta](changes/archive/2026-12-17-sesiones/proposal.md) | [`panel/agents.py`](../panel/agents.py), [`panel/workspace.py`](../panel/workspace.py), [`panel/app.py`](../panel/app.py), [`panel/widgets.py`](../panel/widgets.py) | [`tests/test_sessions.py`](../tests/test_sessions.py), [`tests/test_trama.py`](../tests/test_trama.py), [`tests/test_inputs.py`](../tests/test_inputs.py) |
| [Historial unificado](specs/historial/spec.md) | [✓ 8/8](changes/archive/2026-12-17-historial/tasks.md) · [Propuesta](changes/archive/2026-12-17-historial/proposal.md) | [`panel/history.py`](../panel/history.py), [`panel/recent.py`](../panel/recent.py), [`panel/agents.py`](../panel/agents.py) | [`tests/test_history.py`](../tests/test_history.py) |
| [Progreso y lectura durante el desarrollo](specs/progreso/spec.md) | [✓ 7/7](changes/archive/2026-12-17-progreso/tasks.md) · [Propuesta](changes/archive/2026-12-17-progreso/proposal.md) | [`panel/app.py`](../panel/app.py), [`panel/specs.py`](../panel/specs.py), [`panel/widgets.py`](../panel/widgets.py) | [`tests/test_trama.py`](../tests/test_trama.py), [`tests/test_activity.py`](../tests/test_activity.py) |
| [Actividad y avisos entre sesiones](specs/avisos/spec.md) | [✓ 9/9](changes/archive/2026-12-17-avisos/tasks.md) · [Propuesta](changes/archive/2026-12-17-avisos/proposal.md) | [`panel/activity.py`](../panel/activity.py), [`panel/watch.py`](../panel/watch.py), [`panel/app.py`](../panel/app.py), [`panel/workspace.py`](../panel/workspace.py) | [`tests/test_activity.py`](../tests/test_activity.py) |
| [Identidad, base y aislamiento Git](specs/ramas-git/spec.md) | [✓ 10/10](changes/archive/2026-12-17-ramas-git/tasks.md) · [Propuesta](changes/archive/2026-12-17-ramas-git/proposal.md) | [`panel/repository.py`](../panel/repository.py), [`panel/git_ui.py`](../panel/git_ui.py), [`panel/agents.py`](../panel/agents.py) | [`tests/test_git.py`](../tests/test_git.py), [`tests/test_inputs.py`](../tests/test_inputs.py) |
| [Revisión de diferencias](specs/diferencias-git/spec.md) | [✓ 6/6](changes/archive/2026-12-17-diferencias-git/tasks.md) · [Propuesta](changes/archive/2026-12-17-diferencias-git/proposal.md) | [`panel/diffs.py`](../panel/diffs.py), [`panel/repository.py`](../panel/repository.py) | [`tests/test_workspace.py`](../tests/test_workspace.py) |
| [Subida y solicitudes de integración](specs/publicacion-git/spec.md) | [✓ 10/10](changes/archive/2026-12-17-publicacion-git/tasks.md) · [Propuesta](changes/archive/2026-12-17-publicacion-git/proposal.md) | [`panel/repository.py`](../panel/repository.py), [`panel/git_ui.py`](../panel/git_ui.py), [`panel/pulls.py`](../panel/pulls.py) | [`tests/test_git.py`](../tests/test_git.py), [`tests/test_reviews.py`](../tests/test_reviews.py) |
| [Explorador del proyecto](specs/archivos/spec.md) | [✓ 4/4](changes/archive/2026-12-17-archivos/tasks.md) · [Propuesta](changes/archive/2026-12-17-archivos/proposal.md) | [`panel/workspace.py`](../panel/workspace.py), [`panel/app.py`](../panel/app.py) | [`tests/test_workspace.py`](../tests/test_workspace.py) |
| [Puertos y contenedores](specs/servicios/spec.md) | [✓ 8/8](changes/archive/2026-12-17-servicios/tasks.md) · [Propuesta](changes/archive/2026-12-17-servicios/proposal.md) | [`panel/services.py`](../panel/services.py), [`panel/workspace.py`](../panel/workspace.py) | [`tests/test_sessions.py`](../tests/test_sessions.py) |
| [Apariencia, idioma y fuente](specs/preferencias/spec.md) | [✓ 8/8](changes/archive/2026-12-17-preferencias/tasks.md) · [Propuesta](changes/archive/2026-12-17-preferencias/proposal.md) | [`panel/preferences.py`](../panel/preferences.py), [`panel/workspace.py`](../panel/workspace.py), [`panel/language.py`](../panel/language.py), [`panel/style.tcss`](../panel/style.tcss) | [`tests/test_baseline.py`](../tests/test_baseline.py), [`tests/test_inputs.py`](../tests/test_inputs.py), [`tests/test_workspace.py`](../tests/test_workspace.py) |
| [Paisajes y renderizado de terminal](specs/fondos/spec.md) | [✓ 8/8](changes/archive/2026-12-17-fondos/tasks.md) · [Propuesta](changes/archive/2026-12-17-fondos/proposal.md) | [`panel/scenery.py`](../panel/scenery.py), [`panel/dot_art.py`](../panel/dot_art.py), [`scripts/build_scenes.mjs`](../scripts/build_scenes.mjs) | [`tests/test_reviews.py`](../tests/test_reviews.py), [`tests/test_dot_art.py`](../tests/test_dot_art.py), [`tests/test_history.py`](../tests/test_history.py) |
| [Arranque e integración de escritorio](specs/instalacion/spec.md) | [✓ 5/5](changes/archive/2026-12-17-instalacion/tasks.md) · [Propuesta](changes/archive/2026-12-17-instalacion/proposal.md) | [`panel/__main__.py`](../panel/__main__.py), [`panel/preferences.py`](../panel/preferences.py), [`trama`](../trama), [`scripts/install.sh`](../scripts/install.sh), [`desktop/trama.desktop`](../desktop/trama.desktop) | [`tests/test_reviews.py`](../tests/test_reviews.py), [`tests/test_inputs.py`](../tests/test_inputs.py) |

## Cambios posteriores

- [Pegar una URL de Git](changes/archive/2026-12-17-pegar-url-git/proposal.md) · [✓ 4/4](changes/archive/2026-12-17-pegar-url-git/tasks.md) · [Clonación](specs/clonacion/spec.md) · [Pruebas del formulario](../tests/test_sessions.py)

- [Normalizar escenarios de revisión](changes/archive/2026-12-17-normalizar-escenarios/proposal.md) · [✓ 3/3](changes/archive/2026-12-17-normalizar-escenarios/tasks.md) · [Revisión inicial](specs/revision-inicial/spec.md) · [Pruebas de revisión](../tests/test_baseline.py)

- [Portapapeles del sistema](changes/archive/2026-12-17-portapapeles-del-sistema/proposal.md) · [✓ 4/4](changes/archive/2026-12-17-portapapeles-del-sistema/tasks.md) · [Sesiones](specs/sesiones/spec.md) · [Pruebas de portapapeles](../tests/test_clipboard.py)

- [Subir a GitHub por SSH](changes/archive/2026-12-17-subir-a-github-por-ssh/proposal.md) · [✓ 4/4](changes/archive/2026-12-17-subir-a-github-por-ssh/tasks.md) · [Ramas Git](specs/ramas-git/spec.md) · [Pruebas de Git](../tests/test_git.py)

- [Actualizar la rama base](changes/archive/2026-12-17-actualizar-rama-base/proposal.md) · [✓ 7/7](changes/archive/2026-12-17-actualizar-rama-base/tasks.md) · [Ramas Git](specs/ramas-git/spec.md) · [Pruebas de actualización](../tests/test_base.py)

- [Evitar solicitudes duplicadas](changes/archive/2026-12-17-evitar-pr-duplicadas/proposal.md) · [✓ 4/4](changes/archive/2026-12-17-evitar-pr-duplicadas/tasks.md) · [Publicación Git](specs/publicacion-git/spec.md) · [Pruebas de solicitudes](../tests/test_reviews.py)

- [Sesiones libres e integración](changes/archive/2026-12-17-sesiones-e-integracion/proposal.md) · [✓ 6/6](changes/archive/2026-12-17-sesiones-e-integracion/tasks.md) · [Sesiones](specs/sesiones/spec.md) · [Publicación Git](specs/publicacion-git/spec.md)

- [Comprobar conflictos](changes/archive/2026-12-17-comprobar-conflictos/proposal.md) · [✓ 4/4](changes/archive/2026-12-17-comprobar-conflictos/tasks.md) · [Publicación Git](specs/publicacion-git/spec.md) · [Pruebas](../tests/test_reviews.py)

## Trabajar con el siguiente cambio

- Consulta la capacidad vigente en `specs/<capacidad>/spec.md`. Usa **N** para un cambio nuevo o **M** para proponer una modificación.
- Delimita el objetivo en `proposal.md` y las tareas en `tasks.md`. Añade `design.md` cuando haya decisiones técnicas que explicar. En `specs/<capacidad>/spec.md` dentro del cambio, recoge los requisitos añadidos, modificados o retirados y sus escenarios.
- Revisa las tareas, ejecuta las pruebas indicadas en el [README](../README.md#desarrollo-y-pruebas) y valida los cambios antes de archivarlos. Al archivar, sincroniza el contrato vigente y conserva la propuesta y las tareas en `changes/archive/`.
- La vista **Vigentes** describe el comportamiento actual. Una propuesta puede estar **Hecha** aunque una revisión posterior amplíe o sustituya alguno de sus requisitos.

Desde la raíz del repositorio con las dependencias instaladas puedes consultar y validar el catálogo.

```bash
node_modules/.bin/openspec list --specs
node_modules/.bin/openspec show avisos --type spec
node_modules/.bin/openspec validate --all --strict
node_modules/.bin/openspec validate --archived --strict
```

[Guía de inicio de OpenSpec](https://github.com/Fission-AI/OpenSpec/blob/main/docs/getting-started.md) · [Conceptos y ciclo de vida](https://github.com/Fission-AI/OpenSpec/blob/main/docs/concepts.md)
