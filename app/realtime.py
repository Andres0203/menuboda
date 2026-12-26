"""WebSocket: cada mensaje de estado es completo, así que solo importa el último."""
import asyncio
import json

from fastapi import WebSocket, WebSocketDisconnect


def state_message(snapshot: dict) -> str:
    return json.dumps({"type": "state", "state": snapshot}, ensure_ascii=False)


class _Client:
    def __init__(self):
        self.state = None
        self.pong = False
        self.wake = asyncio.Event()


class Hub:
    def __init__(self):
        self.clients = set()

    def publish(self, snapshot: dict) -> None:
        """No bloquea: un iPad lento o dormido nunca retrasa la respuesta de un pedido."""
        message = state_message(snapshot)
        for client in self.clients:
            client.state = message
            client.wake.set()

    async def serve(self, socket: WebSocket, snapshot) -> None:
        await socket.accept()
        client = _Client()
        self.clients.add(client)
        client.state = state_message(snapshot())
        client.wake.set()
        tasks = [
            asyncio.create_task(self._send(socket, client)),
            asyncio.create_task(self._receive(socket, client)),
        ]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            self.clients.discard(client)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    @staticmethod
    async def _send(socket: WebSocket, client: _Client) -> None:
        while True:
            await client.wake.wait()
            client.wake.clear()
            if client.state is not None:
                message, client.state = client.state, None
                await socket.send_text(message)
            if client.pong:
                client.pong = False
                await socket.send_text('{"type": "pong"}')

    @staticmethod
    async def _receive(socket: WebSocket, client: _Client) -> None:
        try:
            while True:
                if await socket.receive_text() == "ping":
                    client.pong = True
                    client.wake.set()
        except (WebSocketDisconnect, KeyError):
            return
