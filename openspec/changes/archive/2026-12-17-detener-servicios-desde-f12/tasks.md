# Tasks

## 1. Identificar los recursos de Servicios

- [x] 1.1 Ampliar la lectura de `ss` en `panel/services.py` para conservar dirección, protocolo, puerto y propietarios. Probar en `tests/test_sessions.py` con salidas simuladas para 3000 TCP y UDP, IPv6, dos PID del mismo nombre y una escucha sin PID.
- [x] 1.2 Conservar el ID completo de Docker y resolver las publicaciones locales. Simular «web» con 8080 y 8443 TCP, «worker» sin publicaciones y una coincidencia solo numérica. Verificar que únicamente las asociaciones inequívocas apuntan a «web» y que los filtros conservan ambos contenedores.

## 2. Ejecutar y comprobar una parada individual

- [x] 2.1 Vincular la confirmación al proceso inicial y revalidar sus escuchas. Simular los descriptores y las señales en `tests/test_sessions.py` y comprobar una sola solicitud de terminación ordenada para el destino válido y ninguna ante PID reutilizado, proceso propio, identidad dudosa o cambio de puertos. Verificar el cierre de los descriptores en todas las salidas.
- [x] 2.2 Implementar la parada por ID de Docker desde ambos listados. Simular el cliente y comprobar una única orden de parada para el ID elegido, ninguna si cambia el motor o se reutiliza el nombre, y ninguna orden de borrado ni señal al intermediario.
- [x] 2.3 Ejecutar en segundo plano con límite de espera, exclusión de duplicados por destino y recarga de las dos fuentes. Probar con lecturas simuladas fuera de orden, permisos denegados, proceso que ignora la señal, puerto reocupado y Docker sin respuesta. Comprobar que solo se anuncia el resultado verificado y que la otra fuente sigue disponible.

## 3. Integrar las acciones en F12

- [x] 3.1 Incorporar filas enfocables, acciones y motivos de indisponibilidad en Servicios. Adaptar estilos y traducciones. Verificar con el piloto de Textual en español e inglés, a 80 y 170 columnas, que teclado y clic permiten actuar y que × solo oculta el panel.
- [x] 3.2 Añadir la confirmación con el destino y todos sus puertos conocidos. Simular un proceso que escucha en 3000 y 62000 con Desarrollo activo y un contenedor con eliminación automática. Comprobar las advertencias y que Cancelar y Esc restauran el foco sin emitir órdenes.
- [x] 3.3 Mostrar el estado pendiente y el resultado en el panel. Probar en un proyecto temporal con datos simulados que dos activaciones desde «web» y 8080 producen una sola parada, que el filtro Todos se mantiene y que las filas ajenas permanecen visibles.
- [x] 3.4 Actualizar la sección de Servicios y los requisitos del README. Contrastar con la interfaz los pasos para liberar un puerto, detener un contenedor y cancelar, incluidos los efectos sobre otros puertos y las limitaciones de permisos.

## 4. Comprobar la integración

- [x] 4.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -p 'test_sessions.py' -v` y `.venv/bin/python -m unittest discover -s tests -p 'test_trama.py' -v`. Verificar que las nuevas pruebas se ejecutan sin Docker ni servicios reales y que siguen pasando las de F12, filtros, recarga y navegación.
