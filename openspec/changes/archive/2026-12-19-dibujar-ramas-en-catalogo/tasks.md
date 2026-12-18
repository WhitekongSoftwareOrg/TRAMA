# Tareas

## 1. Asociaciones y estado de integración

- [x] 1.1 Vincular cada entrada del catálogo a su rama opcional por proyecto y clave en el refresco de escritorio. Probar con datos temporales una especificación recién creada sin rama, una externa homónima de una archivada y la asociación posterior sin duplicados.
- [x] 1.2 Resolver en segundo plano la integración respecto a la base elegida. Probar en un repositorio temporal con main y develop una rama integrada solo en main, una respuesta tardía, una fusión confirmada con cambio de hash, trabajo posterior e historial incompleto. Verificar que los indicadores de publicación permanecen intactos.

## 2. Trazado en el orden de la página

- [x] 2.1 Derivar un tramo por posición visible y omitir commits y ramas ajenas. Comparar las claves de entrada y salida para B, D, G, A, C, E, F, una página vacía y una lista sin Git.
- [x] 2.2 Enlazar orígenes comprobados entre filas y señalar continuaciones. Probar B derivada de A en la secuencia B, C, A, con A oculta y con A en otra página. Verificar que C queda independiente.

## 3. Lista GPUI

- [x] 3.1 Dibujar el margen en la fila existente de `gpui_view.rs`. Comprobar que los cuatro estados se distinguen sin color, que el lector de pantalla recibe su descripción en español e inglés y que el trazo sigue alineado al estrechar el panel.
- [x] 3.2 Conservar la activación de la fila completa. Probar clic en el dibujo y en el título, recorrido por teclado y refresco con un documento abierto. Verificar la misma selección y correspondencia con el mapa.
- [x] 3.3 Ejecutar `cargo test -p trama-core -p trama` y comprobar en GPUI con un proyecto temporal de 101 coincidencias que la búsqueda por nombre precede a la de contenido, las páginas contienen 100 y 1 entradas y las claves coinciden con el catálogo en Todas, Cambios y sus subpestañas, Pendientes y Vigentes.
