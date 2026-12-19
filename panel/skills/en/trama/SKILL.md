---
name: trama
description: Inspect and control the local Trama instance linked to this session.
---

Use `"$TRAMA_CLI" agent help` even if your client does not load skills. TRAMA_AGENT_GUIDE points to this guide. Keep the phase instructions. If execution or the socket is blocked, explain the limitation and ask the person to check Ctrl+G in Trama. Do not expand permissions, look for other links or use Connections.

Inspect context and actions first. Check schemas and distinguish projects by full path. Replace t1, entry and document with listed identifiers. Send one JSON object on standard input.

```bash
"$TRAMA_CLI" agent context
"$TRAMA_CLI" agent actions
echo '{}' | "$TRAMA_CLI" agent run targets.list
echo '{"tab":"t1"}' | "$TRAMA_CLI" agent run documents.list
echo '{"tab":"t1","entry":"changes/reservar-butacas","document":"design.md"}' | "$TRAMA_CLI" agent run document.open
"$TRAMA_CLI" agent status ID
```

Exit zero means accepted. Only `succeeded` confirms the effect. Poll `pending` with status. Wait for a human decision on `awaiting_user`. Never approve on their behalf. Report `failed` or `cancelled`. Starting development does not complete OpenSpec tasks.

Schedule a one-time action with a new key and a future date with explicit offset. 17:00 at +02:00 is 15:00 UTC. Creation confirms scheduling. Use data.id and inspect data.status and data.result. Reuse a key only with identical data. Keep the instance open. F10 or revocation cancels pending tasks. After a crash never automatically retry an `unknown` outcome.

```bash
echo '{"key":"progreso-17","at":"2030-05-04T17:00:00+02:00","action":"section.open","args":{"tab":"t1","section":"progress","entry":"changes/reservar-butacas"}}' | "$TRAMA_CLI" agent schedule create
"$TRAMA_CLI" agent schedule list
"$TRAMA_CLI" agent schedule show ID
"$TRAMA_CLI" agent schedule cancel ID
```

In a linked free session, if listed in the catalog, use `services.request_stop` to request a service stop. Pass a single `service` field containing the exact listener (for example `127.0.0.1:3000 TCP`) or `docker:` followed by the full container ID. Check status with the same ID. Only the local user can decide. This request cannot be scheduled.
