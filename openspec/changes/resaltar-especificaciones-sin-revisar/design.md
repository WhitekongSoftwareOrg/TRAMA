# Design

## Context

El README y Cargo sitúan la aplicación actual en Rust con GPUI y un modo de terminal. El contexto de OpenSpec aún describe Textual. Las pruebas de Python en `tests/test_activity.py` sirven de referencia para conservar el comportamiento de los avisos.

En `crates/trama/src/sessions/alerts.rs`, `Alerts::tick` registra eventos y distingue la sesión visible. La campana cuenta sesiones y `Alerts::open` atiende una conversación. La lista de GPUI ya asocia agentes a entradas en `sidebar`. Una especificación puede reunir varias sesiones y una pregunta puede seguir sin respuesta después de la visita.

## Goals / Non-Goals

**Objetivos**

Compartir entre vistas el estado de revisión y confirmar la visita en el destino real. Mantener el trabajo actual durante la llegada de avisos.

**Fuera de alcance**

Persistencia entre ejecuciones, vigilancia adicional de Git o Markdown, cambios en los filtros de publicación y nuevos canales de aviso.

## Decisions

1. **Separar revisión y atención.** Usar el orden de emisión del historial en memoria para identificar la última novedad recibida en segundo plano y la última revisada por destino. Derivar la marca cuando la primera supere a la segunda. Reutilizar directamente el contador de la campana confundiría sesiones con entradas y reactivaría marcas ante preguntas ya vistas. Visitar el documento no contesta preguntas ni borra avisos.
2. **Resolver la identidad del catálogo.** Usar proyecto, origen de trabajo y clave de entrada. Reutilizar los vínculos verificables de rama y el archivo detectado para el cambio concreto. Conservar el evento si falta una asociación y volver a resolverlo al renovar el catálogo. Descartar coincidencias ambiguas por título o posición. Las sesiones libres no heredan la selección.
3. **Confirmar la apertura.** Capturar el último evento al iniciar una activación explícita. Avanzar la revisión hasta ese evento solo cuando se muestre la entrada o se enfoque su agente desde la notificación, el visor o F11. Usar el mismo criterio al activar el mapa. Comprobar la identidad final y conservar cualquier evento posterior. Un cambio automático de selección, la precarga y el renderizado carecen de confirmación de visita.
4. **Dibujar sobre la fila existente.** Aplicar acento y símbolo propio a las filas activables del resultado visible en GPUI y terminal. Añadir la descripción accesible «Sin revisar» o «Unreviewed» en GPUI. Reutilizar la zona de activación evita añadir paradas o alterar el gráfico, las columnas y el mapa. Actualizar ambas vistas al recibir o revisar novedades.

## Risks / Trade-offs

- **Diferencia entre contrato y código.** En Rust, el emergente y el visor confluyen en la apertura de sesión. El contrato de avisos pide mostrar el documento desde el emergente cuando existe y enfocar la conversación desde el visor cuando sigue activa. Distinguir el origen de la activación, respetar los destinos y alternativas vigentes y confirmar la revisión tras el éxito de cada ruta.
- **Solapamiento con la migración.** `migrar-trama-a-escritorio-rust` afecta a la edición y al catálogo. Mantener la protección de borradores y verificar la navegación en ambos modos. Los cambios de actualización automática y Tailscale afectan a controles superiores. Ninguno redefine estos requisitos.
- **Entrega tardía.** Una navegación iniciada antes de un nuevo evento podría ocultarlo. Probar dos emisiones con igual hora visible y una apertura intermedia controlada.

## Migration Plan

Integrar primero el estado compartido y después los puntos de apertura y presentación. No hay migración de datos. Para revertir, retirar la presentación y el registro en memoria sin modificar las sesiones ni el historial almacenado.
