export type WSEventCallback = (data: unknown) => void;

/** High-level WebSocket lifecycle for UI (no payload / token logging). */
export type WSConnectionState =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnected"
  | "failed";

interface Subscription {
  callback: WSEventCallback;
  id: string;
}

export class WebSocketManager {
  private ws: WebSocket | null = null;
  private url: string;
  private subscriptions: Map<string, Subscription[]> = new Map();
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 8;
  private reconnectDelayMs = 1000;
  private messageQueue: string[] = [];
  private isIntentionallyClosed = false;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private onStateChange?: (state: WSConnectionState) => void;

  constructor(url: string, onStateChange?: (state: WSConnectionState) => void) {
    this.url = url;
    this.onStateChange = onStateChange;
  }

  private setState(state: WSConnectionState) {
    try {
      this.onStateChange?.(state);
    } catch {
      /* ignore UI listener errors */
    }
  }

  connect(): Promise<void> {
    if (this.isIntentionallyClosed) {
      return Promise.resolve();
    }

    this.setState("connecting");

    return new Promise((resolve, reject) => {
      try {
        if (this.ws) {
          try {
            this.ws.close();
          } catch {
            /* ignore */
          }
          this.ws = null;
        }

        this.ws = new WebSocket(this.url);

        this.ws.onopen = () => {
          this.reconnectAttempts = 0;
          this.reconnectDelayMs = 1000;

          while (this.messageQueue.length > 0) {
            const message = this.messageQueue.shift();
            if (message && this.ws?.readyState === WebSocket.OPEN) {
              this.ws.send(message);
            }
          }

          this.emit("connected", { status: "connected" });
          this.setState("connected");
          resolve();
        };

        this.ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data) as {
              type?: string;
              payload?: unknown;
            };
            const t = data.type || "message";
            const payload = data.payload !== undefined ? data.payload : data;
            this.emit(t, payload);
          } catch {
            /* malformed server message — ignore */
          }
        };

        this.ws.onerror = () => {
          this.emit("error", { error: "WebSocket error" });
        };

        this.ws.onclose = () => {
          this.ws = null;
          this.setState("disconnected");

          if (!this.isIntentionallyClosed) {
            this.scheduleReconnect();
          }
        };
      } catch (err) {
        this.setState("failed");
        reject(err);
      }
    });
  }

  private scheduleReconnect(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }

    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      this.setState("failed");
      this.emit("error", { error: "max reconnects" });
      return;
    }

    this.reconnectAttempts++;
    const delay =
      this.reconnectDelayMs * Math.pow(2, this.reconnectAttempts - 1);
    this.setState("reconnecting");

    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect().catch(() => {
        /* onclose will schedule again until max */
      });
    }, delay);
  }

  disconnect(): void {
    this.isIntentionallyClosed = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      const socket = this.ws;
      this.ws = null;
      // Avoid "closed before connection is established" when React Strict Mode
      // unmounts while the socket is still in CONNECTING state.
      if (socket.readyState === WebSocket.CONNECTING) {
        socket.onopen = () => socket.close();
      } else {
        socket.close();
      }
    }
    this.subscriptions.clear();
  }

  subscribe(event: string, callback: WSEventCallback): string {
    const id = `${event}_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;

    if (!this.subscriptions.has(event)) {
      this.subscriptions.set(event, []);
    }

    this.subscriptions.get(event)!.push({ callback, id });
    return id;
  }

  unsubscribe(event: string, subscriptionId: string): void {
    const subs = this.subscriptions.get(event);
    if (subs) {
      const index = subs.findIndex((s) => s.id === subscriptionId);
      if (index > -1) {
        subs.splice(index, 1);
      }
    }
  }

  send(data: unknown): void {
    const message = JSON.stringify(data);

    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(message);
    } else {
      this.messageQueue.push(message);
    }
  }

  private emit(event: string, data: unknown): void {
    const subscribers = this.subscriptions.get(event) || [];
    subscribers.forEach((sub) => {
      try {
        sub.callback(data);
      } catch {
        /* subscriber error — isolated */
      }
    });
  }

  isSocketOpen(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}
