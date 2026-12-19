---
name: trama
description: Consultar y controlar la instancia local de Trama asociada a esta sesión.
---

Ejecuta `"$TRAMA_CLI" agent help` aunque el cliente no cargue esta skill. La ruta de la guía está en `TRAMA_AGENT_GUIDE`. Conserva las instrucciones de la fase. Si la ejecución o el socket están bloqueados, explica la limitación y pide a la persona que compruebe Ctrl+G en Trama. No amplíes permisos, no busques otro enlace ni uses Conexiones.

Consulta el contexto y el catálogo. Lee los esquemas y usa la ruta completa del proyecto para distinguir homónimos. Sustituye t1, la entrada y el documento por identificadores enumerados. Envía un objeto JSON por la entrada estándar.

```bash
"$TRAMA_CLI" agent context
"$TRAMA_CLI" agent actions
echo '{}' | "$TRAMA_CLI" agent run targets.list
echo '{"tab":"t1"}' | "$TRAMA_CLI" agent run documents.list
echo '{"tab":"t1","entry":"changes/reservar-butacas","document":"design.md"}' | "$TRAMA_CLI" agent run document.open
"$TRAMA_CLI" agent status ID
```

La salida cero indica admisión. Solo `succeeded` acredita el efecto. Comprueba `pending` con status y espera la decisión humana en `awaiting_user`. No confirmes por la persona. Informa de `failed` o `cancelled`. Iniciar desarrollo no completa las tareas de OpenSpec.

Programa una acción puntual con una clave nueva y una fecha futura con zona explícita. Las 17:00 con +02:00 son las 15:00 UTC. El alta confirma la programación. Usa el identificador de data.id y consulta data.status y data.result. Repite la misma clave solo con los mismos datos. La instancia debe permanecer abierta. F10 o la revocación cancelan lo pendiente. Tras una caída, no repitas automáticamente un resultado `unknown`.

```bash
echo '{"key":"progreso-17","at":"2030-05-04T17:00:00+02:00","action":"section.open","args":{"tab":"t1","section":"progress","entry":"changes/reservar-butacas"}}' | "$TRAMA_CLI" agent schedule create
"$TRAMA_CLI" agent schedule list
"$TRAMA_CLI" agent schedule show ID
"$TRAMA_CLI" agent schedule cancel ID
```

En una sesión libre vinculada, si aparece en el catálogo, puedes solicitar una parada con `services.request_stop`. Usa un único campo `service` con la escucha exacta (por ejemplo `127.0.0.1:3000 TCP`) o `docker:` seguido del identificador completo del contenedor. Consulta el estado con el mismo ID. Solo la persona puede decidir localmente. La solicitud no se puede programar.
