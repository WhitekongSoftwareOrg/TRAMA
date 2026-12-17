# Conexiones de Trama · protocolo T1

Un cliente Android o web recibe un solo texto. Este ejemplo es ficticio.

```text
T1/equipo.ejemplo.ts.net/8443/AAAQEAYEAUDAOCAJBIFQYDIOB4
```

1. Separa por `/` y exige cuatro campos. Comprueba la versión literal `T1`, el nombre DNS completo de un nodo de la tailnet (`equipo.red.ts.net`), el puerto decimal de 1 a 65535 y un secreto de 16 bytes en Base32 (26 caracteres A–Z y 2–7, sin relleno). Rechaza componentes de URL, direcciones IP y versiones desconocidas.
2. Abre únicamente `wss://equipo.ejemplo.ts.net:8443/trama/v1` con el nombre y el puerto del código. Valida el certificado y rechaza redirecciones. En navegador usa una página HTTPS. El cliente nativo puede omitir Origin. No incluyas el secreto en la URL, cabeceras, registros ni almacenamiento persistente.
3. En los primeros cinco segundos envía un único mensaje de texto JSON de hasta 1024 bytes. Sustituye `android` por `web` para el navegador. El tipo de cliente es una etiqueta declarada.

   ```json
   {"type":"pair","client":"android","secret":"AAAQEAYEAUDAOCAJBIFQYDIOB4"}
   ```
4. Descarta el secreto. Compara los identificadores de la respuesta con los del panel de Trama.

   ```json
   {"type":"connected","instance":"89abcdef01234567","connection":"e3f1cd1a49ad"}
   ```

El servidor consume la invitación una sola vez. Caduca a los 300 segundos de emitirse o cuando se genera otra. Un rechazo cierra el canal sin identificar la instancia. Los intentos fallidos por dispositivo están limitados.

Mantén el WebSocket abierto y responde a los ping con pong del protocolo. El navegador lo hace automáticamente. Cierra el WebSocket para desconectar. Cualquier otro mensaje de aplicación provoca el cierre. Para volver a conectar, pide un código nuevo.
