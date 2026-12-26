// WebSocket con reconexión automática y detección de conexiones "zombi"
// (Safari puede dejar un socket abierto que ya no recibe nada).
export class RealtimeClient {
  constructor({ url, onState, onStatus = () => {}, WebSocketImpl = globalThis.WebSocket,
                pingMs = 5000, staleMs = 12000, maxDelayMs = 5000 }) {
    Object.assign(this, { url, onState, onStatus, WebSocketImpl, pingMs, staleMs, maxDelayMs });
    this.socket = null;
    this.attempts = 0;
  }

  start() {
    this.stopped = false;
    this.connect();
    this.heartbeat = setInterval(() => this.check(), this.pingMs);
  }

  stop() {
    this.stopped = true;
    clearInterval(this.heartbeat);
    clearTimeout(this.retry);
    this.drop();
  }

  connect() {
    clearTimeout(this.retry);
    this.drop();
    const socket = new this.WebSocketImpl(this.url);
    this.socket = socket;
    this.lastSeen = Date.now();
    socket.onmessage = (event) => {
      this.lastSeen = Date.now();
      const message = JSON.parse(event.data);
      if (message.type !== "state") return;
      this.attempts = 0;
      this.onStatus(true);
      this.onState(message.state);
    };
    socket.onclose = () => this.scheduleReconnect();
    socket.onerror = () => {};
  }

  check() {
    if (!this.socket) return;
    if (Date.now() - this.lastSeen > this.staleMs) this.scheduleReconnect();
    else if (this.socket.readyState === 1) this.socket.send("ping");
  }

  drop() {
    if (!this.socket) return;
    const socket = this.socket;
    this.socket = null;
    socket.onmessage = socket.onclose = socket.onerror = null;
    socket.close();
  }

  scheduleReconnect() {
    this.drop();
    this.onStatus(false);
    if (this.stopped) return;
    const delay = Math.min(500 * 2 ** this.attempts++, this.maxDelayMs);
    clearTimeout(this.retry);
    this.retry = setTimeout(() => this.connect(), delay);
  }
}
