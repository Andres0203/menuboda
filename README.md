# Entre Viches

Comandas para la celebración de Aleja y Juanse. Un Mac hace de servidor y el iPad usa Safari
por la red Wi-Fi local. No necesita Internet (salvo la primera instalación).

## Instalación (una vez, con Internet)

1. Instala Python 3.11 o superior (<https://www.python.org/downloads/>).
2. Descarga este repositorio en el Mac (idealmente con `git clone`).
3. Doble clic en `start.command`. La primera vez instala las dependencias en `.venv/`.

Si macOS bloquea el archivo: clic derecho → **Abrir**. Si pregunta por conexiones entrantes: **Permitir**.

## Arranque

Doble clic en `start.command`. La ventana muestra las direcciones:

- iPad (invitados): `http://<ip-del-mac>:8000/menu` o `http://<nombre-del-mac>.local:8000/menu`
- Barra: `http://localhost:8000/barra` en el Mac

Deja la ventana abierta. Se detiene con `Ctrl+C`. Otro puerto: `./start.command --port 8080`.

## Antes del evento

- [ ] Ensayar con el Wi-Fi real y **sin Internet**. El router no debe aislar a los clientes (las redes de "invitados" suelen hacerlo).
- [ ] Mac enchufado y con la tapa abierta.
- [ ] iPad: Bloqueo automático en "Nunca" y, si se quiere fijar la app, Acceso Guiado.
- [ ] En `/barra`, tocar **Activar sonido** (hay que repetirlo tras cada recarga) y subir el volumen.
- [ ] Revisar cantidades y frase provisional en `catalog/cocktails.json` (reiniciar el servidor después).
- [ ] Borrar los pedidos de ensayo: con el servidor detenido, eliminar `data/entre-viches.db*`.

Los pedidos quedan en `data/entre-viches.db` y sobreviven a reinicios. No borres ese archivo durante el evento.

## Pruebas

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
node --test tests/js/*.test.mjs   # opcional, requiere Node 22+
```
