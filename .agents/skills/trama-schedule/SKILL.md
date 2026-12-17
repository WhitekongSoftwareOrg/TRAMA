---
name: trama-schedule
description: Programar una tarea local única o periódica en Trama. Schedule a local one-off or recurring Trama job.
---

Espera el encargo. No lo ejecutes. Pregunta solo por los datos que falten, incluidos el destino absoluto, la primera fecha futura, la zona y, si se repite, el intervalo. Resuelve con la persona cualquier hora ambigua. Deriva un nombre breve del encargo.

Envía una sola vez un objeto JSON a la herramienta MCP schedule_job o por stdin a trama jobs create. Usa el lanzador indicado en la conversación, el del clon o ~/.local/bin/trama. No combines las vías ni reintentes si desconoces el resultado.

- name e instructions contienen el nombre y el encargo literal. directory es la ruta absoluta de la carpeta.
- start es ISO 8601 con desplazamiento explícito o Z. mode es once o periodic. Solo para periodic añade interval_seconds como entero positivo.
- Si se ha elegido ejecutor indica agent (codex, claude, pi u opencode). Omítelo para usar F9.

Comunica en el idioma de la persona los valores reales de id, mode y next_run. Ante error explica qué dato corregir sin afirmar que se creó la tarea.
