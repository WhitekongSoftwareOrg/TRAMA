## ADDED Requirements

### Requirement: Reunir los accesos de Inicio en escritorio

Trama debe (SHALL) mostrar en Inicio de escritorio un único panel flotante centrado, con los proyectos recientes, la búsqueda de carpetas y Clonar en la parte superior y las sesiones recientes con su buscador debajo. Los controles deben seguir accesibles con teclado y ratón en ambos idiomas.

#### Scenario: Retomar un proyecto conocido
- **WHEN** se abre Inicio con dos proyectos guardados y se activa el segundo por su fila
- **THEN** se abre el proyecto de la ruta elegida sin solicitar de nuevo la carpeta.

#### Scenario: Buscar solo directorios
- **WHEN** en un directorio con la carpeta Lumbre y el archivo Lumbre.txt se escribe «lumbre» en el selector
- **THEN** solo aparece la carpeta entre las coincidencias y se puede entrar en ella, subir al directorio padre o confirmarla como proyecto
- **AND** confirmar la carpeta abre el proyecto y lo deja disponible en F1.

#### Scenario: Primer uso y clonación
- **WHEN** se abre Inicio sin proyectos ni sesiones guardadas
- **THEN** se indican ambas listas vacías y siguen disponibles el selector y Clonar
- **AND** Clonar abre el formulario habitual, cancelar devuelve el foco al panel sin registrar un proyecto y una clonación correcta abre la copia.

#### Scenario: Panel compacto
- **WHEN** se reduce la ventana de 1280 × 800 a 640 × 480 mientras se filtran carpetas
- **THEN** el panel permanece centrado y conserva consulta y selección
- **AND** se puede llegar a los proyectos, Clonar y las sesiones mediante desplazamiento y teclado sin cubrir la barra global.
