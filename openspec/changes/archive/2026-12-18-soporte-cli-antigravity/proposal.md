# Soporte para Google Antigravity CLI

## Why

Trama no reconoce Google Antigravity CLI (`agy`). Quien ya lo usa debe salir del panel para conversar con él y pierde el acceso directo a los flujos de Trama y a su historial unificado.

## What Changes

- Ofrecer Google Antigravity como cliente opcional en los cuatro selectores de F9 y en el selector de sesiones libres. No desplazar ninguna elección válida ni cambiar la prioridad de los clientes existentes.
- Abrir su interfaz interactiva en tmux: sin encargo para una sesión libre normal, y con el mensaje y el directorio correspondientes para planificación, desarrollo, conflictos, incidencias y la conversación de «Programar tarea».
- Aplicar la política existente de permisos interactivos y ofrecer la guía y la CLI local de Trama sin ampliar el alcance autorizado de la sesión.
- Identificar las sesiones como Google Antigravity en Inicio y F3 y recuperar la terminal viva o la conversación guardada por su identificador nativo exacto.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `agentes`: ampliar detección, selección, lanzamiento interactivo, permisos y acceso a la guía local al cliente `agy`.
- `historial`: incorporar el historial local compatible de Antigravity y definir qué hacer cuando no se pueda verificar la conversación o su contexto.

## Impact

Afecta al catálogo de clientes, las preferencias, el lanzamiento en tmux, el historial y sus etiquetas, las traducciones, las pruebas y la documentación de uso. `agy` seguirá siendo una instalación opcional y la autenticación quedará a cargo de su CLI. No se incorpora la aplicación gráfica de Antigravity, Gemini CLI ni sus servicios remotos. La revisión inicial con R sigue usando Codex y la shell no cambia. «Programar tarea» puede abrir una conversación con Antigravity, pero este cambio no lo añade como ejecutor desatendido de Jobs.
