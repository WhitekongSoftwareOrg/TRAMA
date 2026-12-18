# Proposal

## Why

En el escritorio, Inicio separa los recientes del selector y oculta los recientes al estrechar la ventana. Un panel central permite abrir un proyecto o retomar una conversación desde el mismo lugar, con la banda de Möbius como fondo continuo.

## What Changes

- Reunir en un panel flotante centrado los proyectos recientes, el selector de carpetas y la acción Clonar. Mantener la navegación por directorios y excluir archivos.
- Situar debajo las sesiones recientes y un buscador independiente que consulte el historial local sin salir del panel. Conservar F3.
- Sustituir en Inicio de GPUI la franja de paisajes rotatorios por una banda de Möbius azul hielo generada localmente y animada en bucle a toda ventana. Mantener el panel ligeramente translúcido y el texto legible.
- Conservar el acceso por teclado y ratón en ventanas estrechas y en ambos idiomas.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `proyectos` agrupa las acciones de Inicio en un panel adaptable de escritorio.
- `historial` incorpora la búsqueda y reanudación dentro del panel.
- `fondos` limita la rotación vigente a la terminal y define la animación y el contraste de escritorio.

## Impact

Afecta a Inicio en Rust y GPUI Kit, su presentación, sus pruebas y el manual. Reutiliza el selector, la clonación y el historial locales. Quedan fuera la terminal, el explorador F7, los formatos persistidos, las API y las dependencias externas.

La rotación de escritorio entra en conflicto con `fondos` y la comprobación 3.4 de `migrar-trama-a-escritorio-rust`. El delta distingue las interfaces y conserva las acciones comunes. La barra global queda disponible para Conexiones y Actualizar y reiniciar, previstos en otros cambios activos.
