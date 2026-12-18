# Tareas de actualización de Trama

Las 14 comprobaciones marcadas en el plan anterior correspondían al prototipo. Las siguientes tareas requieren evidencia sobre la aplicación actual. Usar cuentas de prueba, HOME y rutas XDG temporales, releases simuladas y un servidor tmux aislado.

## 1. Distribución e instalación manual

- [ ] 1.1 Adaptar el empaquetado a la versión prevista `0.3.0`. Comparar el inventario del archivo con el instalador, incluidos los recursos web, escenas, skills en ambos idiomas, skill de programación y dependencias bloqueadas. Comprobar la suma con `sha256sum -c trama-0.3.0.tar.gz.sha256`.
- [ ] 1.2 Preparar versiones separadas y una entrada estable. Instalar desde la extracción sin clon en una cuenta limpia y verificar comando, escritorio, `trama --version`, vista local, instrucciones de agentes, CLI de OpenSpec y registro de una tarea de ejemplo.
- [ ] 1.3 Migrar una instalación de prueba de `0.2.6` con marcador. Comparar accesos, archivos ajenos, preferencias, historial, adjuntos, borradores y tareas antes y después. Forzar un fallo de preparación y comprobar que la copia anterior arranca.
- [ ] 1.4 Documentar en el README el empaquetado, la comprobación de integridad y la instalación manual inicial desde paquete o clon. Repetir ambos procedimientos en cuentas temporales siguiendo solo esas instrucciones.

## 2. Consulta y selección

- [ ] 2.1 Adaptar la comparación a la terna completa. En `tests/test_updates.py` simular páginas desordenadas y comprobar que desde `0.3.0` se ofrece `0.3.10` frente a `0.3.2`, y detectar por separado saltos menores y mayores. Excluir iguales, inferiores, borradores, preliminares, etiquetas inválidas y paquetes sin suma válida.
- [ ] 2.2 Vincular la consulta a la interfaz instalada. Con reloj simulado contar cero consultas a los 4,9 segundos y una a los 5, incluso al cambiar de pestaña. Verificar cero desde clon, worktree, `--version`, `agent`, `jobs` y `mcp`, sin alterar la salida de cada comando.
- [ ] 2.3 Simular desconexión, límite de peticiones, respuesta ilegible, paginación incompleta, demora y cierre anticipado. Verificar entrada y salida sin bloqueo, ausencia de ofertas tardías y peticiones sin datos locales. Actualizar los ejemplos del README con la espera y los parches.

## 3. Instalación y recuperación

- [ ] 3.1 Verificar descarga bajo petición, suma, versión, extracción y dependencias. Simular interrupción, suma incorrecta, versión distinta, ruta externa, enlace, archivo especial y fallo de instalación. Comprobar que la copia activa sigue disponible y permite reintentar.
- [ ] 3.2 Serializar la activación y volver a comprobar la versión bajo bloqueo. Simular dos instancias con ofertas iguales y obsoletas y verificar una sola activación, sin retroceso ni reinicio de la otra instancia.
- [ ] 3.3 Adaptar el supervisor al lanzador actual. Simular confirmación, fallo y vencimiento del plazo. Comprobar una sola interfaz final, recuperación con aviso localizado en ambos fallos y ausencia de bucles o ventanas duplicadas. Documentar la recuperación manual.
- [ ] 3.4 Restaurar pestañas, selección, borradores guardados, sesión libre, agente y shell inferior. Comparar identidades de tmux, directorios y permisos tras éxito y recuperación. Verificar cierre de canales anteriores, rechazo del código pendiente y apertura web de la instancia resultante.
- [ ] 3.5 Mantener el planificador activo. Hacer vencer una tarea única durante el reinicio y durante la recuperación en ensayos separados. Verificar una ejecución por vencimiento, conservación del nuevo resultado y de los anteriores y próxima fecha de una tarea periódica. Probar que una migración irreversible impide activar la entrega.

## 4. Barra superior

- [ ] 4.1 Adaptar el botón y sus traducciones. Probar en español e inglés que aparece solo con oferta, conserva el foco de escritura y admite teclado y ratón desde Inicio, proyecto y sesión libre.
- [ ] 4.2 Ampliar las pruebas de barra con seis proyectos y una rama larga a 160, 110, 80 y 48 columnas. Verificar acceso independiente a navegador, Conexiones, Ajustes, base Git y actualización de Trama, sin solapes, y recuperación del texto al ampliar.
- [ ] 4.3 Probar que ignorar la oferta o salir no descarga nada, la doble activación inicia una sola descarga y el fallo muestra el error localizado y habilita el reintento. Documentar el botón y su forma compacta en el README.

## 5. Verificación integrada

- [ ] 5.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -p 'test_updates.py' -v` y `.venv/bin/python -m unittest discover -s tests -v` en el entorno aislado. Registrar resultados y comprobar que no se modifica la instalación real.
- [ ] 5.2 Ensayar desde comando y escritorio la migración manual de `0.2.6` a `0.3.0` y el salto automático simulado a `0.3.1`. Repetir con fallo y sin confirmación. Comparar datos, procesos, trabajos, pestañas, repositorio y worktree desechables. Verificar que tras el éxito no se vuelve a ofrecer la misma versión.

## 6. Entrega futura

- [ ] 6.1 En la fase de distribución, publicar la entrega estable prevista `v0.3.0` en `WhitekongSoftwareOrg/TRAMA` con el paquete probado y su SHA-256. Verificar sin credenciales que la etiqueta, la suma descargada y la versión ejecutable coinciden con la entrega ensayada.
