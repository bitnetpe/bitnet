# Bitnet Soporte · cliente web

Controla desde el navegador un equipo con Bitnet Soporte, a través del servidor de Bitnet
(hbbs/hbbr por WebSocket). Lo abre la consola de Bitnet desde la ficha de cada equipo.

- Protocolo: los mismos `.proto` del programa (`libs/base/protos/message.proto`,
  `libs/hbb_common/protos/rendezvous.proto`), leídos al compilar.
- Siempre por el relay; canal cifrado (identidad firmada por el servidor y el equipo, clave
  secretbox), vídeo con WebCodecs (VP9/H.264), ratón y teclado.
- Estructura de conexión inspirada en el antiguo cliente web v1 de RustDesk (AGPL-3.0).

Licencia: GNU AGPL-3.0, como el resto del repositorio.

```bash
npm ci
npm run dev      # http://localhost:5199 (VITE_DEV_RS, VITE_DEV_RELAY, VITE_DEV_KEY en .env.local)
npm run build    # dist/: lo sirve la consola en /web/
```
